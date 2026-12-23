#!/usr/bin/env python3
"""Robot 3D tipo bloque, gratis y sin GPU.

Renderiza escenas 3D sencillas (pueblo, personajes articulados de cajas,
cámara en movimiento) con un motor de software en Python + Pillow.
No necesita Blender, ni tarjeta gráfica, ni pagar clips de IA:
corre igual en una laptop modesta y en GitHub Actions.

La idea: el guion se convierte en una lista de escenas con acciones
(caminar, saludar, señalar, brincar, alcanzar...) y este módulo las anima.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 720, 1280
FPS = 30
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LIGHT = np.array([-0.45, 0.85, 0.35], float)
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return np.array(a, float) + (np.array(b, float) - np.array(a, float)) * t


def shade(color, normal):
    k = 0.58 + 0.42 * max(0.0, float(np.dot(normal, LIGHT)))
    return tuple(int(min(255, c * k)) for c in color)


@dataclass
class Scene:
    faces: list = field(default_factory=list)   # (puntos, color, flat, bias)
    lines: list = field(default_factory=list)   # (p1, p2, color, ancho)

    def add_face(self, pts, color, flat=False, bias=0.0):
        # bias: ajuste a la profundidad media al ordenar (pintor).
        # Negativo = se dibuja DESPUÉS (encima): rasgos de la cara,
        # ventanas, delantales y demás "calcomanías" sobre una cara
        # grande, cuya profundidad media le ganaría a la del detalle
        # cuando el objeto está de lado (así desaparecían ojos/bocas).
        # Positivo = se dibuja ANTES (debajo): capas del piso y nubes.
        self.faces.append((np.array(pts, float), color, flat, bias))

    def box(self, center, size, color, axes=None, flat=False, bias=0.0):
        c = np.array(center, float)
        sx, sy, sz = [s / 2 for s in size]
        if axes is None:
            axes = np.eye(3)
        corners = {}
        for i, dx in enumerate((-sx, sx)):
            for j, dy in enumerate((-sy, sy)):
                for k, dz in enumerate((-sz, sz)):
                    corners[(i, j, k)] = c + axes @ np.array([dx, dy, dz])
        # Orden de vértices (winding) con la normal hacia AFUERA de la caja:
        # render() descarta caras traseras y sombrea con esa normal, así que
        # si el winding va al revés se descarta la cara visible (p. ej. la
        # de arriba del pasto/calle) y se dibuja la de atrás.
        quads = [
            [(0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0)],  # atrás (-z)
            [(1, 1, 1), (0, 1, 1), (0, 0, 1), (1, 0, 1)],  # frente (+z)
            [(0, 1, 1), (0, 1, 0), (0, 0, 0), (0, 0, 1)],  # izquierda (-x)
            [(1, 1, 0), (1, 1, 1), (1, 0, 1), (1, 0, 0)],  # derecha (+x)
            [(0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)],  # arriba (+y)
            [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],  # abajo (-y)
        ]
        for q in quads:
            self.add_face([corners[p] for p in q], color, flat, bias)

    def roof(self, center, size, color):
        """Techo a dos aguas, cumbrera a lo largo de z."""
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2, size[1], size[2] / 2
        a = (cx - sx, cy, cz - sz); b = (cx + sx, cy, cz - sz)
        c = (cx + sx, cy, cz + sz); d = (cx - sx, cy, cz + sz)
        e = (cx, cy + sy, cz - sz); f = (cx, cy + sy, cz + sz)
        # winding con normales hacia afuera (ver nota en box)
        self.add_face([d, f, e, a], color)
        self.add_face([e, f, c, b], color)
        self.add_face([e, b, a], color)
        self.add_face([f, d, c], color)

    def cylinder(self, center, radius, height, color, seg=10):
        cx, cy, cz = center
        ring_b, ring_t = [], []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring_b.append((cx + radius * math.cos(a), cy - height / 2,
                           cz + radius * math.sin(a)))
            ring_t.append((cx + radius * math.cos(a), cy + height / 2,
                           cz + radius * math.sin(a)))
        for i in range(seg):
            j = (i + 1) % seg
            # winding con normal hacia afuera (ver nota en box)
            self.add_face([ring_b[i], ring_t[i], ring_t[j], ring_b[j]], color)
        self.add_face(ring_t[::-1], color)  # tapa con normal hacia arriba

    def sphere(self, center, radii, color, seg=12, rings=8):
        c = np.array(center, float)
        r = np.array(radii, float)
        pts = []
        for i in range(rings + 1):
            phi = math.pi * i / rings
            row = []
            for j in range(seg):
                th = 2 * math.pi * j / seg
                row.append(c + r * np.array([
                    math.sin(phi) * math.cos(th), math.cos(phi),
                    math.sin(phi) * math.sin(th)]))
            pts.append(row)
        for i in range(rings):
            for j in range(seg):
                k = (j + 1) % seg
                self.add_face([pts[i][j], pts[i][k], pts[i + 1][k],
                               pts[i + 1][j]], color)


class Camera:
    def __init__(self, pos, target, fov=58):
        self.pos = np.array(pos, float)
        self.target = np.array(target, float)
        fwd = np.array(target, float) - self.pos
        self.fwd = fwd / np.linalg.norm(fwd)
        right = np.cross(self.fwd, [0, 1, 0])
        self.right = right / np.linalg.norm(right)
        self.up = np.cross(self.right, self.fwd)
        self.focal = H / (2 * math.tan(math.radians(fov) / 2))

    def to_cam(self, pts):
        rel = np.array(pts, float) - self.pos
        return np.stack([rel @ self.right, rel @ self.up,
                         rel @ self.fwd], axis=-1)

    def project(self, cam_pts):
        z = cam_pts[:, 2]
        x = W / 2 + self.focal * cam_pts[:, 0] / z
        y = H / 2 - self.focal * cam_pts[:, 1] / z
        return np.stack([x, y], axis=-1)


def clip_near(cam_pts, near=0.25):
    """Recorta un polígono contra el plano cercano (z >= near)."""
    out = []
    n = len(cam_pts)
    for i in range(n):
        cur, nxt = cam_pts[i], cam_pts[(i + 1) % n]
        if cur[2] >= near:
            out.append(cur)
        if (cur[2] >= near) != (nxt[2] >= near):
            t = (near - cur[2]) / (nxt[2] - cur[2])
            out.append(cur + (nxt - cur) * t)
    return np.array(out) if len(out) >= 3 else None


def clip_screen(poly, margin=60):
    """Recorta un polígono proyectado a la pantalla (con un margen).

    Una cara grande que cruza el plano cercano (el pasto, la calle) se
    proyecta con coordenadas de decenas de miles de píxeles; sin este
    recorte, el relleno de Pillow produce cuñas gigantes que tapan la
    escena. Recortar antes de dibujar lo evita.
    """
    pts = [tuple(p) for p in poly]
    bounds = [(-margin, 0, 1), (W + margin, 0, -1),
              (-margin, 1, 1), (H + margin, 1, -1)]  # (límite, eje, signo)
    for limit, axis, sign in bounds:
        if not pts:
            break
        out = []
        for i in range(len(pts)):
            cur, nxt = pts[i], pts[(i + 1) % len(pts)]
            cur_in = sign * (cur[axis] - limit) >= 0
            nxt_in = sign * (nxt[axis] - limit) >= 0
            if cur_in:
                out.append(cur)
            if cur_in != nxt_in:
                t = (limit - cur[axis]) / (nxt[axis] - cur[axis])
                out.append((cur[0] + (nxt[0] - cur[0]) * t,
                            cur[1] + (nxt[1] - cur[1]) * t))
        pts = out
    return pts


_sky_cache = {}
# mood: (cielo arriba, cielo abajo, color del sol, y del sol)
SKY_MOODS = {
    "day": ((86, 170, 235), (205, 238, 252), (255, 224, 92), 60),
    "dusk": ((70, 80, 140), (250, 170, 110), (255, 150, 80), 300),
    "storm": ((52, 62, 92), (120, 130, 150), (200, 200, 210), 60),
    "sunset": ((96, 90, 170), (255, 190, 130), (255, 170, 90), 380),
}


def sky(mood="day"):
    if mood not in _sky_cache:
        top_c, bot_c, _, _ = SKY_MOODS[mood]
        top = np.array(top_c, float)
        bot = np.array(bot_c, float)
        grad = np.linspace(0, 1, H)[:, None, None]
        img = (top * (1 - grad) + bot * grad).astype(np.uint8)
        img = np.repeat(img, W, axis=1)
        _sky_cache[mood] = Image.fromarray(img)
    return _sky_cache[mood].copy()


def render(scene: Scene, cam: Camera, mood="day") -> Image.Image:
    img = sky(mood)
    d = ImageDraw.Draw(img)
    # sol (bajo y naranja al atardecer, pálido en tormenta)
    _, _, sun, sun_y = SKY_MOODS[mood]
    d.ellipse([W - 150, sun_y, W - 60, sun_y + 90], fill=sun)
    draw_list = []
    for pts, color, flat, bias in scene.faces:
        cam_pts = cam.to_cam(pts)
        clipped = clip_near(cam_pts)
        if clipped is None:
            continue
        # normal en mundo para sombrear
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        norm = np.linalg.norm(n)
        if norm == 0:
            continue
        n = n / norm
        # descartar caras traseras cuando el polígono es convexo y cerrado
        center = pts.mean(axis=0)
        if np.dot(n, cam.pos - center) < -0.02 and len(pts) == 4:
            continue
        depth = float(clipped[:, 2].mean()) + bias
        draw_list.append((depth, cam.project(clipped), color if flat else shade(color, n)))
    draw_list.sort(key=lambda item: -item[0])
    for _, poly, color in draw_list:
        clipped = clip_screen(poly)
        if len(clipped) >= 3:
            d.polygon(clipped, fill=color)
    for p1, p2, color, width in scene.lines:
        c1, c2 = cam.to_cam([p1, p2])
        if c1[2] < 0.25 or c2[2] < 0.25:
            continue
        a, b = cam.project(np.array([c1, c2]))
        d.line([tuple(a), tuple(b)], fill=color, width=width)
    return img


# ------------------------------------------------------------------ pueblo
HOUSE_COLORS = [(245, 214, 160), (240, 178, 150), (190, 220, 240),
                (205, 235, 190), (245, 200, 215), (250, 230, 180)]
ROOF_COLORS = [(176, 84, 62), (140, 90, 70), (96, 120, 150), (150, 70, 60)]


def build_town(scene: Scene, t: float):
    # pasto, calle y banquetas en teselas cortas a lo largo de z:
    # una sola cara enorme (60x60) tiene profundidad media inútil
    # para el orden del pintor y tapaba las demás capas por tramos
    # (el "piso que desaparece"). El bias fija el orden de capas:
    # pasto debajo, luego calle, banqueta y rayas encima.
    for z0 in range(-20, 40, 4):
        zc = z0 + 2
        scene.box((-16.9, -0.06, zc), (26.2, 0.1, 4.02), (116, 196, 110),
                  bias=0.35)
        scene.box((16.9, -0.06, zc), (26.2, 0.1, 4.02), (116, 196, 110),
                  bias=0.35)
        # (sin pasto bajo la calle/banqueta: en proyección tapaba
        # la calle en franjas según la tesela que tocara)
    for z0 in range(-12, 32, 3):
        zc = z0 + 1.5
        scene.box((0, 0.0, zc), (4.8, 0.06, 3.02), (88, 92, 102), bias=0.22)
        scene.box((-3.1, 0.01, zc), (1.4, 0.08, 3.02), (205, 208, 210),
                  bias=0.12)
        scene.box((3.1, 0.01, zc), (1.4, 0.08, 3.02), (205, 208, 210),
                  bias=0.12)
    for z in range(-8, 30, 3):
        scene.box((0, 0.045, z), (0.22, 0.02, 1.3), (250, 214, 90),
                  bias=-0.05)
    # casas
    rng = [(-6.4, -3, 3.4), (-6.6, 2.5, 4.2), (-6.4, 8, 3.6),
           (-6.8, 13.5, 4.6), (-6.5, 19, 3.8),
           (6.6, -2, 3.8), (6.5, 3.5, 3.3), (6.9, 14, 4.4),
           (6.5, 19.5, 3.6)]
    for i, (x, z, h) in enumerate(rng):
        color = HOUSE_COLORS[i % len(HOUSE_COLORS)]
        scene.box((x, h / 2, z), (4.4, h, 4.6), color)
        scene.roof((x, h, z), (5.0, 1.5, 5.2), ROOF_COLORS[i % len(ROOF_COLORS)])
        side = -1 if x > 0 else 1
        wx = x + side * 2.22
        for wy in (h * 0.62,):
            for wz in (z - 1.2, z + 1.2):
                scene.box((wx, wy, wz), (0.06, 0.85, 0.8), (170, 220, 245),
                          bias=-0.25)
        scene.box((wx, 0.85, z), (0.08, 1.7, 0.95), (120, 82, 58),
                  bias=-0.25)
    # tienda a la derecha, con toldo de rayas
    scene.box((6.7, 2.0, 8.6), (4.8, 4.0, 5.2), (252, 240, 214))
    scene.roof((6.7, 4.0, 8.6), (5.4, 1.6, 5.8), (190, 70, 58))
    scene.box((4.26, 1.15, 8.6), (0.08, 2.3, 2.6), (150, 205, 230),
              bias=-0.25)
    scene.box((4.26, 3.35, 8.6), (0.1, 0.85, 3.6), (232, 92, 80),
              bias=-0.25)
    for i in range(6):
        c = (245, 245, 245) if i % 2 else (232, 92, 80)
        scene.box((3.95, 2.72, 6.95 + i * 0.55), (0.75, 0.09, 0.55), c,
                      bias=-0.1)
    # árboles y farolas (ojo: ninguno pegado a la trayectoria de la
    # cámara; el de la derecha iba en z=0.5 y la cámara de la escena de
    # la estatua pasaba dentro de su copa, tapando la calle con una
    # cuña verde gigante: el "piso que desaparece")
    for x, z in [(-3.9, -1), (-3.9, 5.5), (-3.9, 12), (3.9, 2.8),
                 (3.9, 13), (-3.9, 18.5), (3.9, 18)]:
        scene.cylinder((x, 0.75, z), 0.16, 1.5, (120, 84, 56))
        scene.sphere((x, 2.15, z), (0.95, 1.05, 0.95), (74, 168, 84))
        scene.sphere((x + 0.45, 1.75, z + 0.3), (0.6, 0.65, 0.6), (92, 186, 96))
    for x, z in [(-2.85, 1.5), (2.85, 6), (-2.85, 10.5), (2.85, 15)]:
        scene.cylinder((x, 1.7, z), 0.07, 3.4, (70, 76, 86), seg=8)
        scene.sphere((x, 3.5, z), (0.22, 0.22, 0.22), (255, 240, 180), seg=8, rings=6)
    # nubes de bloques que derivan
    for i, (x, y, z) in enumerate([(-9, 10.5, 16), (6, 12, 22), (-4, 11, 28),
                                   (11, 10, 10)]):
        cx = x + ((t * 0.35 + i * 7) % 26) - 13
        for dx, dy, s in [(0, 0, 2.6), (1.7, -0.25, 1.9), (-1.7, -0.3, 1.8),
                          (0.5, 0.55, 1.7)]:
            scene.box((cx + dx, y + dy, z), (s, s * 0.42, s * 0.7),
                      (255, 255, 255), flat=True, bias=6.0)


# --------------------------------------------------------------- personajes
@dataclass
class Character:
    pos: tuple = (0, 0, 0)
    yaw: float = math.pi          # pi = mirando hacia la cámara (-z)
    height: float = 3.4
    skin: tuple = (246, 196, 150)
    shirt: tuple = (64, 160, 110)
    pants: tuple = (70, 92, 150)
    shoes: tuple = (240, 240, 240)
    hair: tuple = (74, 48, 32)
    cap: tuple | None = (232, 92, 80)
    walk: float = 0.0             # fase de caminata; 0 = quieto
    bounce: float = 0.0
    arm_l: float = 0.0            # radianes: 0 colgando, pi arriba
    arm_r: float = 0.0
    arm_l_side: float = 0.12
    arm_r_side: float = 0.12
    lean: float = 0.0
    head_tilt: float = 0.0
    smile: float = 1.0            # 1 sonrisa, 0 serio, -1 triste
    stretch: float = 0.0          # 0..1 estirarse de puntitas
    fall: float = 0.0             # 0 de pie, 1 acostado en el suelo
    fall_back: bool = True        # True cae de espaldas, False de frente
    eyes_closed: bool = False
    talk: float = 0.0             # 0 boca cerrada, 1 boca bien abierta
    hat: str = "cap"              # cap | wide | bun | hair | none
    beard: tuple | None = None
    skirt: tuple | None = None    # falda/vestido sobre las piernas
    apron: tuple | None = None


def _limb(scene, pivot, right, fwd, length, width, color, swing, side, side_sign,
          up=None):
    if up is None:
        up = np.array([0, 1, 0], float)
    direction = (fwd * math.sin(swing) - up * math.cos(swing)
                 + right * side_sign * math.sin(side))
    direction = direction / np.linalg.norm(direction)
    center = pivot + direction * (length / 2)
    y_axis = -direction
    x_axis = right - y_axis * np.dot(right, y_axis)
    x_axis = x_axis / np.linalg.norm(x_axis)
    z_axis = np.cross(x_axis, y_axis)
    axes = np.stack([x_axis, y_axis, z_axis], axis=1)
    scene.box(center, (width, length, width), color, axes)
    return pivot + direction * length


def draw_character(scene: Scene, ch: Character):
    h = ch.height * (1 + 0.10 * ch.stretch)
    leg = h * 0.40
    torso_h = h * 0.30
    head = h * 0.20
    width = h * 0.26
    bob = abs(math.sin(ch.walk)) * h * 0.022 + ch.bounce
    base = np.array(ch.pos, float) + np.array([0, bob, 0])
    fwd = np.array([math.sin(ch.yaw), 0, math.cos(ch.yaw)])
    right = np.array([math.cos(ch.yaw), 0, -math.sin(ch.yaw)])
    world_up = np.array([0, 1, 0], float)
    # caída: todo el cuerpo gira alrededor de los pies hasta quedar acostado
    fall_ang = ch.fall * math.radians(86)
    sign = -1 if ch.fall_back else 1
    up = world_up * math.cos(fall_ang) + fwd * sign * math.sin(fall_ang)
    body_fwd = fwd * math.cos(fall_ang) - world_up * sign * math.sin(fall_ang)
    if ch.fall > 0:
        base = base + world_up * (width * 0.30 * ch.fall)
    # inclinación del torso
    torso_up = up * math.cos(ch.lean) + body_fwd * math.sin(ch.lean)
    torso_fwd = body_fwd * math.cos(ch.lean) - up * math.sin(ch.lean)
    axes = np.stack([right, torso_up, torso_fwd], axis=1)

    # sombra (se alarga cuando el personaje está acostado)
    sh_len = width * 1.35 + ch.fall * h * 0.85
    sh_c = np.array(ch.pos, float) + fwd * (sign * ch.fall * h * 0.42)
    scene.box((sh_c[0], 0.055, sh_c[2]), (width * 1.35, 0.02, sh_len),
              (82, 116, 84),
              np.stack([right, world_up, fwd], axis=1), bias=-0.04)
    hip_y = leg
    swing = math.sin(ch.walk) * 0.62
    for sign, sw in ((-1, swing), (1, -swing)):
        pivot = base + right * sign * width * 0.24 + up * hip_y
        foot = _limb(scene, pivot, right, body_fwd, leg, width * 0.34,
                     ch.pants, sw, 0.03, sign, up=up)
        shoe_axes = np.stack([right, up, body_fwd], axis=1)
        scene.box(foot + body_fwd * width * 0.14 + up * h * 0.025,
                  (width * 0.4, h * 0.05, width * 0.72), ch.shoes, shoe_axes)
    if ch.skirt:
        skirt_c = base + up * (hip_y * 0.82)
        scene.box(skirt_c, (width * 1.25, leg * 0.62, width * 0.95),
                  ch.skirt, np.stack([right, up, body_fwd], axis=1),
                  bias=-0.15)
    # torso
    torso_c = base + up * (hip_y + torso_h / 2) + torso_fwd * 0.0
    torso_c = base + torso_up * (hip_y + torso_h / 2 - hip_y) + up * hip_y \
        if False else base + up * hip_y + torso_up * (torso_h / 2)
    scene.box(torso_c, (width, torso_h, width * 0.62), ch.shirt, axes)
    if ch.apron:
        apron_c = torso_c + torso_fwd * width * 0.34 - torso_up * torso_h * 0.08
        scene.box(apron_c, (width * 0.78, torso_h * 0.95, 0.05),
                  ch.apron, axes, bias=-0.3)
    # brazos
    shoulder_y = hip_y + torso_h * 0.92
    arm_len = h * 0.34 * (1 + 0.16 * ch.stretch)
    arm_swing = math.sin(ch.walk) * 0.5
    hands = {}
    for sign, ang, side, sw in ((-1, ch.arm_l, ch.arm_l_side, -arm_swing),
                                (1, ch.arm_r, ch.arm_r_side, arm_swing)):
        pivot = (base + up * hip_y + torso_up * (torso_h * 0.92)
                 + right * sign * width * 0.62)
        total = ang + (sw if ang < 0.4 else 0)
        hands[sign] = _limb(scene, pivot, right, torso_fwd, arm_len,
                            width * 0.30, ch.shirt, total, side, sign,
                            up=torso_up)
        scene.box(hands[sign], (width * 0.34,) * 3, ch.skin,
                  np.stack([right, torso_up, torso_fwd], axis=1))
    # cabeza
    head_c = base + up * hip_y + torso_up * (torso_h + head / 2)
    head_c = head_c + right * math.sin(ch.head_tilt) * head * 0.25
    scene.box(head_c, (head * 0.92, head, head * 0.88), ch.skin, axes)
    face_z = head * 0.50
    for sign in (-1, 1):
        eye = (head_c + right * sign * head * 0.20 + torso_up * head * 0.10
               + torso_fwd * face_z)
        eye_h = head * 0.035 if ch.eyes_closed else head * 0.16
        scene.box(eye, (head * 0.14, eye_h, 0.07), (38, 34, 40), axes,
                  bias=-0.45)
        cheek = (head_c + right * sign * head * 0.33 - torso_up * head * 0.14
                 + torso_fwd * face_z)
        scene.box(cheek, (head * 0.16, head * 0.10, 0.07),
                  (248, 160, 150), axes, bias=-0.45)
    mouth_w = head * (0.16 + 0.22 * abs(ch.smile)) * (1 - 0.25 * ch.talk)
    mouth_h = head * (0.07 + 0.16 * ch.talk)
    # con barba, la boca va SIEMPRE sobre la barba (antes solo al
    # hablar; callado, la barba se la comía)
    mouth_z = face_z + (head * 0.16 if ch.beard else 0)
    mouth = head_c - torso_up * head * (0.24 + 0.04 * ch.talk) \
        + torso_fwd * mouth_z
    scene.box(mouth, (mouth_w, mouth_h, 0.07),
              (120, 45, 45) if ch.talk > 0.05 else (150, 70, 60), axes,
              bias=-0.55)
    if ch.smile < 0:  # comisuras hacia abajo
        for sign in (-1, 1):
            corner = (mouth + right * sign * mouth_w * 0.55
                      - torso_up * head * 0.06)
            scene.box(corner, (head * 0.07, head * 0.12, 0.07),
                      (150, 70, 60), axes, bias=-0.55)
    if ch.beard:
        beard_c = (head_c - torso_up * head * 0.38
                   + torso_fwd * head * 0.30)
        scene.box(beard_c, (head * 0.85, head * 0.55, head * 0.45),
                  ch.beard, axes, bias=-0.2)
    hat = ch.hat if ch.hat else ("cap" if ch.cap else "hair")
    if hat == "wide":
        brim_c = head_c + torso_up * head * 0.50
        scene.box(brim_c, (head * 1.65, head * 0.09, head * 1.55),
                  ch.cap or (210, 180, 110), axes)
        top_c = head_c + torso_up * head * 0.72
        scene.box(top_c, (head * 0.95, head * 0.42, head * 0.9),
                  ch.cap or (210, 180, 110), axes)
    elif hat == "bun":
        hair_c = head_c + torso_up * head * 0.52 - torso_fwd * head * 0.06
        scene.box(hair_c, (head * 1.0, head * 0.34, head * 0.96), ch.hair, axes)
        bun_c = head_c + torso_up * head * 0.78 - torso_fwd * head * 0.25
        scene.sphere(tuple(bun_c), (head * 0.30,) * 3, ch.hair, seg=10, rings=7)
        back = head_c - torso_fwd * head * 0.48 + torso_up * head * 0.05
        scene.box(back, (head * 0.95, head * 0.8, head * 0.22), ch.hair, axes)
    elif hat == "cap" and ch.cap:
        cap_c = head_c + torso_up * head * 0.56
        scene.box(cap_c, (head * 1.0, head * 0.30, head * 0.96), ch.cap, axes)
        brim = head_c + torso_up * head * 0.44 + torso_fwd * head * 0.62
        scene.box(brim, (head * 0.9, head * 0.07, head * 0.42), ch.cap, axes)
    elif hat != "none":
        hair_c = head_c + torso_up * head * 0.52 - torso_fwd * head * 0.06
        scene.box(hair_c, (head * 1.0, head * 0.34, head * 0.96), ch.hair, axes)
        back = head_c - torso_fwd * head * 0.48 + torso_up * head * 0.05
        scene.box(back, (head * 0.95, head * 0.95, head * 0.22), ch.hair, axes)
        pony = head_c - torso_fwd * head * 0.62 + torso_up * head * 0.30
        scene.box(pony, (head * 0.34, head * 0.85, head * 0.34), ch.hair, axes)
    return hands


# ------------------------------------------------------------------ monstruo
@dataclass
class Monster:
    pos: tuple = (0, 0, 20)
    yaw: float = math.pi
    height: float = 5.6
    body: tuple = (84, 74, 110)
    belly: tuple = (140, 128, 165)
    walk: float = 0.0
    roar: float = 0.0        # 0..1 boca abierta y brazos arriba
    fall: float = 0.0        # 0 de pie, 1 acostado
    lean: float = 0.0
    arm_l: float = 0.5
    arm_r: float = 0.5


def draw_monster(scene: Scene, m: Monster):
    h = m.height
    fwd = np.array([math.sin(m.yaw), 0, math.cos(m.yaw)])
    right = np.array([math.cos(m.yaw), 0, -math.sin(m.yaw)])
    world_up = np.array([0, 1, 0], float)
    fall_ang = m.fall * math.radians(84)
    up = world_up * math.cos(fall_ang) - fwd * math.sin(fall_ang)
    body_fwd = fwd * math.cos(fall_ang) + world_up * math.sin(fall_ang)
    bob = abs(math.sin(m.walk)) * h * 0.02
    base = np.array(m.pos, float) + world_up * (bob + m.fall * h * 0.16)
    torso_up = up * math.cos(m.lean) + body_fwd * math.sin(m.lean)
    torso_fwd = body_fwd * math.cos(m.lean) - up * math.sin(m.lean)
    axes = np.stack([right, torso_up, torso_fwd], axis=1)
    width = h * 0.42
    leg = h * 0.30
    torso_h = h * 0.38
    head = h * 0.26
    # sombra
    sh_c = np.array(m.pos, float) - fwd * (m.fall * h * 0.4)
    scene.box((sh_c[0], 0.05, sh_c[2]),
              (width * 1.5, 0.02, width * 1.5 + m.fall * h * 0.8),
              (70, 100, 74), np.stack([right, world_up, fwd], axis=1),
              bias=-0.04)
    swing = math.sin(m.walk) * 0.5
    for sgn, sw in ((-1, swing), (1, -swing)):
        pivot = base + right * sgn * width * 0.28 + up * leg
        foot = _limb(scene, pivot, right, body_fwd, leg, width * 0.36,
                     m.body, sw, 0.05, sgn, up=up)
        scene.box(foot + body_fwd * width * 0.16,
                  (width * 0.46, h * 0.06, width * 0.8), (60, 52, 84),
                  np.stack([right, up, body_fwd], axis=1))
        for toe in (-0.14, 0.0, 0.14):  # garras del pie
            claw = foot + body_fwd * width * 0.62 + right * width * toe
            scene.box(claw, (width * 0.10, h * 0.05, width * 0.30),
                      (240, 238, 225), np.stack([right, up, body_fwd], axis=1))
    torso_c = base + up * leg + torso_up * (torso_h / 2)
    scene.box(torso_c, (width, torso_h, width * 0.72), m.body, axes)
    belly_c = torso_c + torso_fwd * width * 0.38
    scene.box(belly_c, (width * 0.72, torso_h * 0.8, 0.06), m.belly,
              axes, bias=-0.3)
    # púas en la espalda
    for i in range(3):
        spike = (base + up * leg + torso_up * torso_h * (0.25 + 0.3 * i)
                 - torso_fwd * width * 0.45)
        scene.box(spike, (width * 0.16, h * 0.14, width * 0.16),
                  (60, 52, 84), axes)
    arm_len = h * 0.42
    for sgn, ang in ((-1, m.arm_l), (1, m.arm_r)):
        pivot = (base + up * leg + torso_up * (torso_h * 0.92)
                 + right * sgn * width * 0.62)
        hand = _limb(scene, pivot, right, torso_fwd, arm_len, width * 0.34,
                     m.body, ang + m.roar * 1.6, 0.35 + m.roar * 0.5, sgn,
                     up=torso_up)
        scene.box(hand, (width * 0.4,) * 3, m.body, axes)
        for toe in (-0.16, 0.0, 0.16):  # garras de la mano
            claw = hand + torso_fwd * width * 0.3 + right * width * toe
            scene.box(claw, (width * 0.10, width * 0.10, width * 0.34),
                      (240, 238, 225), axes)
    head_c = base + up * leg + torso_up * (torso_h + head / 2)
    scene.box(head_c, (head * 1.05, head, head * 0.95), m.body, axes)
    face_z = head * 0.54
    for sgn in (-1, 1):
        eye = (head_c + right * sgn * head * 0.24 + torso_up * head * 0.14
               + torso_fwd * face_z)
        scene.box(eye, (head * 0.17, head * 0.17, 0.08), (255, 210, 60),
                  axes, bias=-0.45)
        pupil = eye + torso_fwd * 0.05
        scene.box(pupil, (head * 0.07, head * 0.12, 0.08), (30, 26, 34),
                  axes, bias=-0.55)
        brow = (head_c + right * sgn * head * 0.24 + torso_up * head * 0.34
                + torso_fwd * face_z)
        scene.box(brow, (head * 0.30, head * 0.09, 0.08), (50, 42, 72),
                  axes, bias=-0.45)
        # cuerno
        horn = (head_c + right * sgn * head * 0.55 + torso_up * head * 0.55)
        scene.box(horn, (head * 0.16, head * 0.55, head * 0.16),
                  (235, 228, 205), axes)
    # boca con colmillos; se abre al rugir
    mouth_h = head * (0.10 + 0.30 * m.roar)
    mouth = head_c - torso_up * head * 0.28 + torso_fwd * face_z
    scene.box(mouth, (head * 0.62, mouth_h, 0.08), (70, 30, 40), axes,
              bias=-0.45)
    for i, dx in enumerate((-0.22, -0.08, 0.08, 0.22)):
        fang = (mouth + right * head * dx
                + torso_up * (mouth_h / 2 - head * 0.07))
        scene.box(fang, (head * 0.09, head * 0.16, 0.08),
                  (245, 242, 230), axes, bias=-0.55)


def build_forest(scene: Scene, z=26.0):
    """Borde del bosque oscuro al fondo del pueblo."""
    scene.box((0, 1.2, z + 3.5), (46, 2.4, 3), (44, 92, 58))
    for i, x in enumerate(range(-20, 22, 3)):
        zz = z + (i % 3) * 1.4
        h = 4.6 + (i % 4) * 0.8
        scene.cylinder((x, 1.0, zz), 0.22, 2.0, (96, 66, 44), seg=8)
        scene.sphere((x, 1.0 + h * 0.55, zz), (1.5, h * 0.55, 1.5),
                     (46, 110, 62) if i % 2 else (58, 128, 70), seg=10, rings=7)


def draw_flowers(scene: Scene, center, n=14, spread=1.6, seed=3):
    colors = [(245, 110, 140), (250, 210, 80), (255, 255, 255),
              (190, 140, 245), (245, 140, 90)]
    for i in range(n):
        a = seed * 1.7 + i * 2.399
        r = spread * (0.35 + 0.65 * ((i * 37 % 10) / 10))
        x = center[0] + math.cos(a) * r
        z = center[2] + math.sin(a) * r * 0.7
        scene.cylinder((x, 0.16, z), 0.035, 0.32, (70, 150, 80), seg=6)
        scene.sphere((x, 0.38, z), (0.13, 0.11, 0.13),
                     colors[i % len(colors)], seg=8, rings=6)


def draw_statue(scene: Scene, pos, yaw=math.pi):
    """Estatua de piedra de Mateo sobre un pedestal, con flores."""
    scene.box((pos[0], 0.45, pos[2]), (1.9, 0.9, 1.9), (168, 170, 178))
    scene.box((pos[0], 1.0, pos[2]), (1.5, 0.25, 1.5), (150, 152, 162))
    stone = (178, 180, 190)
    hero = Character(pos=(pos[0], 1.12, pos[2]), yaw=yaw, height=3.55,
                     skin=stone, shirt=stone, pants=stone, shoes=stone,
                     hair=stone, cap=stone, hat="cap", smile=0.6,
                     arm_r=2.9, arm_r_side=0.5)
    draw_character(scene, hero)
    draw_flowers(scene, (pos[0], 0, pos[2] + 1.5), n=18, spread=1.7, seed=7)


# ---------------------------------------------------------------- subtítulos
def draw_caption(img: Image.Image, text: str, progress: float):
    words = text.split()
    if not words:
        return img
    current = min(len(words) - 1, int(progress * len(words)))
    font = ImageFont.truetype(FONT_PATH, 47)
    d = ImageDraw.Draw(img)
    # partir en líneas de máximo ~20 caracteres
    lines, line = [], []
    for i, w in enumerate(words):
        cur = " ".join(x for _, x in line)
        if line and d.textlength(cur + " " + w, font=font) > W - 70:
            lines.append(line)
            line = []
        line.append((i, w))
    if line:
        lines.append(line)
    line_h = 62
    y = H - 300 - line_h * len(lines)
    for ln in lines:
        widths = [d.textlength(w, font=font) for _, w in ln]
        total = sum(widths) + 20 * (len(ln) - 1)
        x = (W - total) / 2
        for (i, w), ww in zip(ln, widths):
            color = (255, 214, 64) if i == current else (255, 255, 255)
            d.text((x, y), w, font=font, fill=color, stroke_width=7,
                   stroke_fill=(20, 20, 26))
            x += ww + 20
        y += line_h
    return img
