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
    # v12: luz ambiental más suave, menos contraste duro entre caras.
    diffuse = max(0.0, float(np.dot(normal, LIGHT)))
    k = 0.72 + 0.34 * (diffuse ** 0.72)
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
    "sepia": ((196, 160, 110), (238, 214, 170), (255, 220, 160), 120),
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


_vignette_cache = None


def _apply_vignette(img):
    """Viñeta y luz cálida suaves, como acabado de juguete (v12)."""
    global _vignette_cache
    if _vignette_cache is None:
        yy, xx = np.mgrid[0:H, 0:W]
        dx = (xx - W / 2) / (W * 0.72)
        dy = (yy - H / 2) / (H * 0.72)
        dist = np.sqrt(dx * dx + dy * dy)
        alpha = np.clip((dist - 0.62) * 105, 0, 58).astype(np.uint8)
        overlay = np.zeros((H, W, 4), dtype=np.uint8)
        overlay[..., 0] = 24
        overlay[..., 1] = 18
        overlay[..., 2] = 34
        overlay[..., 3] = alpha
        _vignette_cache = Image.fromarray(overlay, "RGBA")
    return Image.alpha_composite(img.convert("RGBA"),
                                 _vignette_cache).convert("RGB")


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
    return _apply_vignette(img)


# ------------------------------------------------------------------ pueblo
HOUSE_COLORS = [(245, 214, 160), (240, 178, 150), (190, 220, 240),
                (205, 235, 190), (245, 200, 215), (250, 230, 180)]
ROOF_COLORS = [(176, 84, 62), (140, 90, 70), (96, 120, 150), (150, 70, 60)]


def build_town(scene: Scene, t: float, snow: bool = False):
    # pasto, calle y banquetas en teselas cortas a lo largo de z:
    # una sola cara enorme (60x60) tiene profundidad media inútil
    # para el orden del pintor y tapaba las demás capas por tramos
    # (el "piso que desaparece"). El bias fija el orden de capas:
    # pasto debajo, luego calle, banqueta y rayas encima.
    for z0 in range(-20, 40, 4):
        zc = z0 + 2
        scene.box((-16.9, -0.06, zc), (26.2, 0.1, 4.02),
                  (240, 246, 252) if snow else (116, 196, 110),
                  bias=0.35)
        scene.box((16.9, -0.06, zc), (26.2, 0.1, 4.02),
                  (240, 246, 252) if snow else (116, 196, 110),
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
        # v12: marcos, luz cálida, macetas y chimenea
        for wz in (z - 1.2, z + 1.2):
            scene.box((wx + side * 0.035, h * 0.62, wz),
                      (0.05, 0.98, 0.94), (255, 250, 238), bias=-0.28)
            scene.box((wx + side * 0.07, h * 0.62, wz),
                      (0.05, 0.72, 0.66),
                      (255, 226, 145) if i % 2 else (175, 225, 250),
                      bias=-0.34)
            scene.box((wx + side * 0.12, h * 0.62 - 0.58, wz),
                      (0.28, 0.24, 0.9), (190, 95, 70), bias=-0.3)
            for fz in (-0.28, 0.0, 0.28):
                scene.sphere((wx + side * 0.18, h * 0.62 - 0.38, wz + fz),
                             (0.13, 0.13, 0.13),
                             [(245, 100, 140), (255, 205, 70),
                              (170, 130, 250)][i % 3], seg=8, rings=6)
        scene.box((x - side * 1.25, h + 1.05, z - 1.1),
                  (0.62, 1.25, 0.62), (165, 105, 88))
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
    for x, z in [(-4.45, -1), (-4.45, 5.5), (-4.45, 12), (4.45, 2.8),
                 (4.45, 13), (-4.45, 18.5), (4.45, 18)]:
        scene.cylinder((x, 0.75, z), 0.16, 1.5, (120, 84, 56))
        scene.sphere((x, 2.15, z), (0.95, 1.05, 0.95), (92, 190, 96))
        scene.sphere((x + 0.45, 1.75, z + 0.3), (0.6, 0.65, 0.6), (118, 208, 110))
    for x, z in [(-3.55, 1.5), (3.55, 6), (-3.55, 10.5), (3.55, 15)]:
        scene.cylinder((x, 1.7, z), 0.07, 3.4, (70, 76, 86), seg=8)
        scene.sphere((x, 3.5, z), (0.22, 0.22, 0.22), (255, 240, 180), seg=8, rings=6)
    # adoquín de la calle: teselas claras alternadas
    for z in range(-10, 30, 2):
        for x in (-1.6, 0.0, 1.6):
            if (z // 2 + int(x * 10)) % 2 == 0:
                scene.box((x, 0.045, z + 0.5), (1.35, 0.02, 1.7),
                          (235, 240, 248) if snow else (108, 112, 124),
                          bias=0.05)
    # cercas blancas junto a las banquetas
    for x in (-4.15, 4.15):
        for z in range(-6, 26, 2):
            scene.box((x, 0.42, z), (0.09, 0.85, 0.14), (250, 250, 250))
        scene.box((x, 0.68, 10), (0.07, 0.10, 32), (250, 250, 250))
        scene.box((x, 0.34, 10), (0.07, 0.10, 32), (250, 250, 250))
    # fuente de la plaza (izquierda, fuera de la trayectoria)
    scene.cylinder((-5.2, 0.35, 10.5), 1.35, 0.7, (190, 200, 215), seg=14)
    scene.cylinder((-5.2, 0.72, 10.5), 1.15, 0.12, (110, 200, 245), seg=14)
    scene.cylinder((-5.2, 1.15, 10.5), 0.22, 1.1, (190, 200, 215), seg=10)
    scene.sphere((-5.2, 1.95, 10.5), (0.42, 0.5, 0.42), (150, 220, 250),
                 seg=10, rings=7)
    # torre del reloj al fondo derecho
    scene.box((9.2, 4.5, 17.5), (3.0, 9.0, 3.0), (248, 222, 185))
    scene.roof((9.2, 9.0, 17.5), (3.7, 2.2, 3.7), (120, 90, 180))
    scene.box((7.65, 7.6, 17.5), (0.10, 1.7, 1.7), (255, 252, 240),
              bias=-0.25)
    scene.box((7.58, 7.6, 17.5), (0.08, 0.14, 1.1), (50, 45, 60),
              bias=-0.35)
    scene.box((7.58, 7.95, 17.5), (0.08, 0.75, 0.14), (50, 45, 60),
              bias=-0.35)
    # puesto de mercado con toldo a rayas (izquierda)
    scene.box((-4.45, 0.75, 3.2), (2.6, 1.5, 1.6), (170, 120, 80))
    for i in range(5):
        c = (255, 255, 255) if i % 2 else (60, 190, 160)
        scene.box((-4.45, 2.05, 2.35 + i * 0.42), (3.0, 0.09, 0.42), c,
                  bias=-0.1)
    for i, c in enumerate([(245, 90, 80), (250, 190, 60), (120, 220, 110),
                           (250, 140, 200)]):
        scene.sphere((-5.15 + i * 0.48, 1.68, 3.2), (0.24, 0.24, 0.24), c,
                     seg=8, rings=6)
    # v12: segundo puesto, piedras, arbustos, letreros y props.
    # Puesto derecho con toldo rosa/blanco y cajas de fruta.
    scene.box((4.45, 0.72, 12.2), (2.5, 1.45, 1.7), (150, 105, 72))
    for dx, dz in ((-1.05, -0.65), (1.05, -0.65), (-1.05, 0.65),
                   (1.05, 0.65)):
        scene.cylinder((4.45 + dx, 1.25, 12.2 + dz), 0.07, 2.5,
                       (105, 72, 48), seg=8)
    for i in range(6):
        c = (255, 255, 255) if i % 2 else (245, 95, 145)
        scene.box((4.45, 2.58, 11.25 + i * 0.38), (3.0, 0.10, 0.38), c,
                  bias=-0.1)
    scene.box((3.12, 2.12, 12.2), (0.08, 0.55, 1.55), (255, 214, 80),
              bias=-0.3)
    for i, c in enumerate([(250, 80, 70), (255, 165, 45),
                           (145, 220, 80), (190, 110, 245)]):
        scene.box((3.95 + (i % 2) * 1.0, 1.58, 11.75 + (i // 2) * 0.85),
                  (0.82, 0.28, 0.68), (185, 130, 82))
        for j in range(3):
            scene.sphere((3.72 + (i % 2) * 1.0 + j * 0.24, 1.84,
                          11.75 + (i // 2) * 0.85),
                         (0.15, 0.15, 0.15), c, seg=8, rings=6)
    # letrero del primer puesto y globos de fiesta en farolas
    scene.box((-3.02, 1.72, 3.2), (0.08, 0.5, 1.35), (80, 220, 230),
              bias=-0.3)
    for x, z, c in [(-3.55, 1.5, (245, 90, 120)), (3.55, 6, (80, 190, 250)),
                    (-3.55, 10.5, (255, 205, 70)), (3.55, 15, (170, 120, 250))]:
        scene.sphere((x + (0.42 if x < 0 else -0.42), 3.82, z),
                     (0.34, 0.42, 0.34), c, seg=10, rings=7)
        scene.cylinder((x + (0.42 if x < 0 else -0.42), 3.28, z),
                       0.025, 0.65, (80, 70, 80), seg=6)
    # piedras grises y arbustos redondos junto a banquetas/casas
    for i, (x, z, r) in enumerate([
            (-4.55, -2.8, .42), (4.55, .6, .34), (-4.6, 7.2, .5),
            (4.6, 9.8, .4), (-4.5, 15.8, .36), (4.55, 17.2, .48)]):
        scene.sphere((x, r * 0.55, z), (r, r * 0.68, r * 0.85),
                     (154, 160, 170) if i % 2 else (132, 140, 152),
                     seg=9, rings=6)
    for x, z in [(-4.65, 1.2), (4.65, 4.6), (-4.65, 10.2),
                 (4.65, 14.8), (-4.65, 20.2)]:
        for dx, dy, r, c in [(0, .48, .55, (58, 160, 82)),
                             (.38, .36, .4, (82, 184, 92)),
                             (-.36, .34, .38, (70, 172, 88))]:
            scene.sphere((x + dx, dy, z), (r, r * .82, r), c,
                         seg=9, rings=6)
    if snow:  # copos de nieve cayendo
        for i in range(36):
            x = -7 + (i * 37 % 140) / 10
            y = 6.5 - ((t * 0.9 + i * 0.7) % 6.5)
            z = 2 + (i * 53 % 160) / 10
            scene.box((x, y, z), (0.09, 0.09, 0.09), (255, 255, 255),
                      flat=True, bias=-0.4)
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
    # neutral|feliz|enojado|triste|sorprendido|preguntando|riendo|miedo
    # None = se deduce de smile/eyes_closed (compatibilidad con demos)
    expression: str | None = None
    accent: tuple | None = None   # franja de color en el pecho
    hat: str = "cap"              # cap | wide | bun | hair | none | spiky | mohawk
    beard: tuple | None = None
    skirt: tuple | None = None    # falda/vestido sobre las piernas
    apron: tuple | None = None
    # v10: accesorios vistosos estilo avatar de bloques (diseño propio)
    accessory: str | None = None  # wings|backpack|cape|crown|glasses|headphones|scarf
    accessory_color: tuple = (250, 90, 180)
    flap: float = 0.0             # fase de aleteo de alas/capa
    tie: tuple | None = None      # corbata
    sash: tuple | None = None     # banda diagonal tipo alcalde
    vest: tuple | None = None     # chaleco abierto
    mustache: bool = False        # bigote grande
    pattern: str | None = None    # v12: stripes | checks
    pattern_color: tuple | None = None
    freckles: bool = False
    earrings: bool = False
    eyelashes: bool = False
    scarf_color: tuple | None = None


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


EXPRESSIONS = ("neutral", "feliz", "enojado", "triste", "sorprendido",
               "preguntando", "riendo", "miedo")


def _resolve_expression(ch: Character) -> str:
    """Expresión explícita o deducida de smile/eyes_closed (demos viejas)."""
    if ch.eyes_closed:
        return "cerrado"
    if ch.expression:
        e = str(ch.expression).strip().lower()
        e = {"determinado": "enojado", "serio": "neutral",
             "confundido": "preguntando", "asustado": "miedo",
             "alegre": "feliz"}.get(e, e)
        if e in EXPRESSIONS:
            return e
    if ch.smile >= 0.75:
        return "feliz"
    if ch.smile <= -0.4:
        return "triste"
    return "neutral"


def _rot_axes(right, up, fwd, angle):
    """Ejes girados alrededor del eje frontal (para cejas/boca en ángulo)."""
    r = right * math.cos(angle) + up * math.sin(angle)
    u = up * math.cos(angle) - right * math.sin(angle)
    return np.stack([r, u, fwd], axis=1)


def _draw_face(scene, ch, head_c, right, up, fwd, axes, head):
    """Cara plana tipo avatar de bloques, con expresión (v9).

    Todo con bias negativo fuerte: cejas/ojos/boca se dibujan encima
    de la cabeza aunque el personaje esté de lado (así no desaparecen,
    que era el bug de la v2.1). La boca va sobre la barba si hay.
    """
    expr = _resolve_expression(ch)
    face_z = head * 0.54
    dark = (36, 32, 38)
    brow_c = ch.hair if ch.hair != (225, 225, 225) else (150, 150, 150)

    def at(x, y, z=face_z):
        return head_c + right * head * x + up * head * y + fwd * head * z

    # --- cejas: el ángulo cuenta la emoción
    brow_y = {"sorprendido": 0.34, "miedo": 0.36, "riendo": 0.32,
              "feliz": 0.30}.get(expr, 0.27)
    for sign in (-1, 1):
        if expr == "enojado":
            ang = sign * 0.55          # extremo interno hacia abajo
        elif expr in ("triste", "miedo"):
            ang = -sign * 0.50         # extremo interno hacia arriba
        elif expr == "preguntando":
            ang = 0.12 if sign > 0 else -0.05
        else:
            ang = -sign * 0.06
        y = brow_y + (0.07 if expr == "preguntando" and sign > 0 else 0)
        scene.box(at(sign * 0.21, y), (head * 0.33, head * 0.085, 0.08),
                  brow_c, _rot_axes(right, up, fwd, ang), bias=-0.55)

    # --- ojos
    for sign in (-1, 1):
        eye = at(sign * 0.21, 0.08)
        if expr in ("riendo", "cerrado"):
            # ojos cerrados en arco (riendo) o línea (dormido/muerto)
            for dx, dy, ang in ((-0.07, -0.02, -sign * 0.5),
                                (0.0, 0.035, 0.0),
                                (0.07, -0.02, sign * 0.5)):
                if expr == "cerrado":
                    dy, ang = 0.0, 0.0
                scene.box(eye + right * head * dx + up * head * dy,
                          (head * 0.10, head * 0.045, 0.08), dark,
                          _rot_axes(right, up, fwd, ang), bias=-0.55)
        elif expr in ("sorprendido", "miedo", "preguntando"):
            scene.box(eye, (head * 0.26, head * 0.32, 0.07),
                      (255, 255, 255), axes, bias=-0.50)
            pupil = eye + fwd * 0.05 + up * head * (
                0.03 if expr == "preguntando" else 0.0)
            scene.box(pupil, (head * 0.10, head * 0.14, 0.08), dark,
                      axes, bias=-0.60)
        elif expr == "enojado":
            scene.box(eye, (head * 0.17, head * 0.10, 0.08), dark,
                      _rot_axes(right, up, fwd, sign * 0.35), bias=-0.55)
        elif expr == "triste":
            scene.box(eye - up * head * 0.03, (head * 0.15, head * 0.13, 0.08),
                      dark, axes, bias=-0.55)
            # lágrima
            scene.box(at(sign * 0.30, -0.10), (head * 0.07, head * 0.13, 0.07),
                      (110, 190, 250), axes, bias=-0.55)
        else:  # neutral / feliz: ojo vertical tipo avatar
            scene.box(eye, (head * 0.18, head * 0.27, 0.08), dark,
                      axes, bias=-0.55)
            scene.box(eye + right * head * 0.03 + up * head * 0.05
                      + fwd * 0.05, (head * 0.05, head * 0.07, 0.08),
                      (255, 255, 255), axes, bias=-0.60)
        if expr in ("feliz", "riendo", "preguntando", "neutral"):
            scene.box(at(sign * 0.36, -0.13), (head * 0.16, head * 0.10, 0.07),
                      (248, 160, 150), axes, bias=-0.50)
    if expr == "miedo":  # gota de sudor
        scene.box(at(0.46, 0.30), (head * 0.09, head * 0.16, 0.07),
                  (130, 205, 255), axes, bias=-0.55)

    # --- boca (sobre la barba siempre)
    mz = face_z + (0.17 if ch.beard else 0.0)
    mouth_c = at(0, -0.25, mz)
    lip = (150, 70, 60)
    if ch.talk > 0.05:
        mw = head * (0.42 if expr == "riendo" else 0.34)
        mh = head * (0.10 + 0.20 * ch.talk)
        scene.box(mouth_c, (mw, mh, 0.08), (122, 42, 42), axes, bias=-0.60)
        scene.box(mouth_c + up * mh * 0.32 + fwd * 0.03,
                  (mw * 0.85, mh * 0.30, 0.08), (255, 255, 255), axes,
                  bias=-0.65)
    elif expr == "riendo":
        scene.box(mouth_c, (head * 0.46, head * 0.30, 0.08),
                  (122, 42, 42), axes, bias=-0.60)
        scene.box(mouth_c + up * head * 0.075 + fwd * 0.03,
                  (head * 0.32, head * 0.07, 0.08), (255, 255, 255),
                  axes, bias=-0.65)
        scene.box(mouth_c - up * head * 0.065 + fwd * 0.03,
                  (head * 0.22, head * 0.08, 0.08), (245, 130, 150),
                  axes, bias=-0.65)
    elif expr in ("sorprendido", "preguntando", "miedo"):
        scene.box(mouth_c, (head * 0.22, head * 0.28, 0.08),
                  (110, 40, 40), axes, bias=-0.60)
        scene.box(mouth_c - up * head * 0.04 + fwd * 0.03,
                  (head * 0.09, head * 0.10, 0.08), (245, 130, 150),
                  axes, bias=-0.65)
    elif expr == "enojado":
        scene.box(mouth_c, (head * 0.30, head * 0.055, 0.08), lip,
                  axes, bias=-0.60)
    else:
        # arco de segmentos: sonrisa (feliz/neutral) o mueca (triste)
        depth = {"feliz": 0.11, "neutral": 0.06, "triste": -0.10,
                 "cerrado": 0.02}.get(expr, 0.06)
        for i in range(5):
            u = (i - 2) / 2            # -1..1
            # sonrisa: centro abajo, comisuras arriba; triste al revés
            y = -0.25 - depth * (1 - u * u)
            ang = math.atan2(2 * depth * u, 0.36)
            scene.box(at(u * 0.17, y, mz), (head * 0.11, head * 0.05, 0.08),
                      lip, _rot_axes(right, up, fwd, ang), bias=-0.60)

    # v12: pecas, pestañas y aretes legibles en primer plano
    if ch.freckles:
        for sign in (-1, 1):
            for dx, dy in ((0.25, -0.08), (0.34, -0.12), (0.43, -0.07)):
                scene.box(at(sign * dx, dy), (head * .035, head * .035, .07),
                          (178, 105, 72), axes, bias=-0.62)
    if ch.eyelashes:
        for sign in (-1, 1):
            for dx, ang in ((0.10, sign*.55), (0.20, sign*.25),
                            (0.30, -sign*.1)):
                scene.box(at(sign*dx, .235), (head*.11, head*.035, .07),
                          dark, _rot_axes(right, up, fwd, ang), bias=-0.62)
    if ch.earrings:
        for sign in (-1, 1):
            scene.box(at(sign*.55, -.08, .18),
                      (head*.09, head*.16, head*.09),
                      (255, 205, 55), axes, flat=True, bias=-0.62)
    # --- símbolo flotante: ? preguntando, ! sorprendido/miedo
    symbol = {"preguntando": ("?", (255, 205, 40)),
              "sorprendido": ("!", (255, 120, 60)),
              "miedo": ("!", (255, 90, 80))}.get(expr)
    if symbol:
        glyph, color = symbol
        rows = ([".##.", "#..#", "..#.", ".#..", "....", ".#.."]
                if glyph == "?" else ["#", "#", "#", ".", "#"])
        px = head * 0.085
        origin = head_c + right * head * 0.72 + up * head * 1.05 \
            + fwd * head * 0.30
        for r, row in enumerate(rows):
            for cidx, cell in enumerate(row):
                if cell == "#":
                    scene.box(origin + right * px * cidx - up * px * r,
                              (px * 0.92, px * 0.92, px * 0.5), color,
                              axes, flat=True, bias=-0.60)


def draw_character(scene: Scene, ch: Character):
    # proporciones clásicas de avatar de bloques (v10): cabeza bloque
    # grande con cara plana, torso bloque ancho, brazos/piernas gruesos
    h = ch.height * (1 + 0.10 * ch.stretch)
    leg = h * 0.35
    torso_h = h * 0.32
    head = h * 0.285
    width = h * 0.34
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
        pivot = base + right * sign * width * 0.26 + up * hip_y
        foot = _limb(scene, pivot, right, body_fwd, leg, width * 0.44,
                     ch.pants, sw, 0.03, sign, up=up)
        shoe_axes = np.stack([right, up, body_fwd], axis=1)
        scene.box(foot + body_fwd * width * 0.14 + up * h * 0.025,
                  (width * 0.48, h * 0.06, width * 0.80), ch.shoes, shoe_axes)
        scene.box(foot + body_fwd * width * 0.15 - up * h * 0.012,
                  (width * 0.52, h * 0.028, width * 0.86),
                  (52, 48, 58), shoe_axes, bias=-0.15)
        scene.box(foot + body_fwd * width * 0.43 + up * h * 0.045,
                  (width * 0.46, h * 0.045, width * 0.14),
                  ch.accent or (255, 255, 255), shoe_axes, bias=-0.2)
    if ch.skirt:
        skirt_c = base + up * (hip_y * 0.82)
        scene.box(skirt_c, (width * 1.25, leg * 0.62, width * 0.95),
                  ch.skirt, np.stack([right, up, body_fwd], axis=1),
                  bias=-0.15)
    # torso
    torso_c = base + up * (hip_y + torso_h / 2) + torso_fwd * 0.0
    torso_c = base + torso_up * (hip_y + torso_h / 2 - hip_y) + up * hip_y \
        if False else base + up * hip_y + torso_up * (torso_h / 2)
    scene.box(torso_c, (width, torso_h, width * 0.68), ch.shirt, axes)
    if ch.accent:  # franja + emblema en el pecho, playera de avatar
        stripe_c = torso_c + torso_fwd * width * 0.36 + torso_up * torso_h * 0.22
        scene.box(stripe_c, (width * 0.84, torso_h * 0.20, 0.05),
                  ch.accent, axes, bias=-0.3)
        emblem_c = torso_c + torso_fwd * width * 0.38 - torso_up * torso_h * 0.10
        scene.box(emblem_c, (width * 0.30, width * 0.30, 0.05),
                  ch.accent, _rot_axes(right, torso_up, torso_fwd, math.pi / 4),
                  bias=-0.35)
        # studs de juguete en los hombros
        for sgn in (-1, 1):
            stud = (torso_c + right * sgn * width * 0.34
                    + torso_up * torso_h * 0.52)
            scene.box(stud, (width * 0.20, h * 0.035, width * 0.20),
                      ch.accent, axes, bias=-0.2)
    belt_c = torso_c + torso_fwd * width * 0.36 - torso_up * torso_h * 0.44
    scene.box(belt_c, (width * 0.9, torso_h * 0.12, 0.05),
              (52, 48, 56), axes, bias=-0.3)
    if ch.apron:
        apron_c = torso_c + torso_fwd * width * 0.34 - torso_up * torso_h * 0.08
        scene.box(apron_c, (width * 0.78, torso_h * 0.95, 0.05),
                  ch.apron, axes, bias=-0.3)
        # cuadros del delantal
        for i in range(3):
            line_c = (apron_c + torso_fwd * 0.04
                      - torso_up * torso_h * (0.28 - i * 0.28))
            scene.box(line_c, (width * 0.78, torso_h * 0.05, 0.05),
                      ch.shirt, axes, bias=-0.35)
    if ch.vest:  # chaleco abierto: dos paneles + bolsillo
        for sgn in (-1, 1):
            panel = (torso_c + right * sgn * width * 0.30
                     + torso_fwd * width * 0.35)
            scene.box(panel, (width * 0.38, torso_h * 0.96, 0.05),
                      ch.vest, axes, bias=-0.3)
        pocket = (torso_c - right * width * 0.30 + torso_fwd * width * 0.39
                  + torso_up * torso_h * 0.22)
        scene.box(pocket, (width * 0.20, torso_h * 0.16, 0.05),
                  (255, 255, 255), axes, bias=-0.4)
    if ch.tie:  # corbata con nudo
        knot = torso_c + torso_fwd * width * 0.38 + torso_up * torso_h * 0.40
        scene.box(knot, (width * 0.18, torso_h * 0.16, 0.06),
                  ch.tie, axes, bias=-0.4)
        blade = torso_c + torso_fwd * width * 0.38 + torso_up * torso_h * 0.05
        scene.box(blade, (width * 0.22, torso_h * 0.58, 0.06),
                  ch.tie, axes, bias=-0.4)
        tip = torso_c + torso_fwd * width * 0.38 - torso_up * torso_h * 0.30
        scene.box(tip, (width * 0.20, width * 0.20, 0.06), ch.tie,
                  _rot_axes(right, torso_up, torso_fwd, math.pi / 4),
                  bias=-0.4)
    if ch.sash:  # banda diagonal grande, legible de lejos
        sash_c = torso_c + torso_fwd * width * 0.37
        scene.box(sash_c, (width * 1.25, torso_h * 0.30, 0.06),
                  ch.sash, _rot_axes(right, torso_up, torso_fwd, 0.62),
                  bias=-0.42)
        medal = (torso_c - right * width * 0.28 + torso_fwd * width * 0.40
                 - torso_up * torso_h * 0.30)
        scene.box(medal, (width * 0.22, width * 0.22, 0.06),
                  (255, 215, 70),
                  _rot_axes(right, torso_up, torso_fwd, math.pi / 4),
                  flat=True, bias=-0.5)
    # v12: textura de ropa por franjas/cuadros y bufanda independiente
    if ch.pattern:
        pc = ch.pattern_color or ch.accent or (255, 255, 255)
        if ch.pattern == "stripes":
            for yy in (-0.32, -0.05, 0.22):
                scene.box(torso_c + torso_fwd * width * .36
                          + torso_up * torso_h * yy,
                          (width*.92, torso_h*.11, .05), pc, axes,
                          bias=-0.32)
        elif ch.pattern == "checks":
            for xx in (-0.28, 0.0, 0.28):
                scene.box(torso_c + right * width * xx
                          + torso_fwd * width * .36,
                          (width*.10, torso_h*.92, .05), pc, axes,
                          bias=-0.32)
            for yy in (-0.28, 0.08):
                scene.box(torso_c + torso_fwd * width * .37
                          + torso_up * torso_h * yy,
                          (width*.92, torso_h*.09, .05), pc, axes,
                          bias=-0.34)
    if ch.apron:
        pocket = (torso_c + right * width * .20
                  + torso_fwd * width * .40 - torso_up * torso_h * .28)
        scene.box(pocket, (width*.30, torso_h*.24, .05),
                  (255, 255, 255), axes, bias=-0.42)
    if ch.scarf_color:
        scene.box(torso_c + torso_up * torso_h * .52,
                  (width*.76, torso_h*.20, width*.66),
                  ch.scarf_color, axes, bias=-0.28)
        for i in range(3):
            scene.box(torso_c + right * width * .28
                      + torso_fwd * width * .42
                      - torso_up * torso_h * (.08 + i*.22),
                      (width*.27, torso_h*.16, .06),
                      (255,255,255) if i % 2 else ch.scarf_color,
                      axes, bias=-0.36)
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
                            width * 0.44, ch.shirt, total, side, sign,
                            up=torso_up)
        # mano bloque tipo garra: bloque + dos dedos cortos
        scene.box(hands[sign], (width * 0.46,) * 3, ch.skin,
                  np.stack([right, torso_up, torso_fwd], axis=1))
        for dx in (-0.13, 0.13):
            finger = (hands[sign] + right * width * dx
                      + torso_fwd * width * 0.20 - torso_up * width * 0.10)
            scene.box(finger, (width * 0.16, width * 0.30, width * 0.16),
                      ch.skin, np.stack([right, torso_up, torso_fwd], axis=1),
                      bias=-0.2)
    # accesorios traseros (v10): alas, mochila, capa
    acc = ch.accessory
    if acc == "wings":
        flap = math.sin(ch.flap) * 0.45
        for sgn in (-1, 1):
            for i, (dy, ln) in enumerate(((0.30, 1.05), (0.05, 0.85),
                                          (-0.18, 0.62))):
                wing_c = (torso_c + right * sgn * width * (0.55 + ln * 0.32)
                          + torso_up * torso_h * dy
                          - torso_fwd * width * 0.42)
                ang = sgn * (0.55 + flap) - i * 0.12 * sgn
                scene.box(wing_c, (width * ln, torso_h * 0.20, 0.06),
                          ch.accessory_color,
                          _rot_axes(right, torso_up, torso_fwd, ang),
                          bias=0.05)
    elif acc == "backpack":
        pack_c = torso_c - torso_fwd * width * 0.55 + torso_up * torso_h * 0.05
        scene.box(pack_c, (width * 0.78, torso_h * 0.85, width * 0.42),
                  ch.accessory_color, axes)
        flap_c = pack_c + torso_up * torso_h * 0.30 - torso_fwd * width * 0.24
        scene.box(flap_c, (width * 0.60, torso_h * 0.34, 0.06),
                  ch.accent or (255, 255, 255), axes, bias=-0.25)
    elif acc == "cape":
        sway = math.sin(ch.flap) * 0.10
        for i in range(3):
            cape_c = (torso_c - torso_fwd * width * (0.42 + i * 0.10)
                      - torso_up * torso_h * (0.05 + i * 0.34)
                      + right * sway * i)
            scene.box(cape_c, (width * (0.95 + i * 0.14), torso_h * 0.42,
                               0.06), ch.accessory_color, axes, bias=0.05)
    elif acc == "scarf":
        scarf_c = torso_c + torso_up * torso_h * 0.52
        scene.box(scarf_c, (width * 0.72, torso_h * 0.20, width * 0.62),
                  ch.accessory_color, axes, bias=-0.25)
        tail = (torso_c + right * width * 0.30
                + torso_fwd * width * 0.40 - torso_up * torso_h * 0.10)
        scene.box(tail, (width * 0.26, torso_h * 0.55, 0.06),
                  ch.accessory_color, axes, bias=-0.3)
    # cabeza
    head_c = base + up * hip_y + torso_up * (torso_h + head / 2)
    head_c = head_c + right * math.sin(ch.head_tilt) * head * 0.25
    scene.box(head_c, (head * 1.04, head * 0.98, head * 0.96), ch.skin, axes)
    if ch.beard:
        beard_c = (head_c - torso_up * head * 0.40
                   + torso_fwd * head * 0.32)
        scene.box(beard_c, (head * 0.92, head * 0.52, head * 0.48),
                  ch.beard, axes, bias=-0.2)
    _draw_face(scene, ch, head_c, right, torso_up, torso_fwd, axes, head)
    if ch.mustache:  # bigote grande sobre la boca
        for sgn in (-1, 1):
            mo = (head_c + right * sgn * head * 0.16
                  - torso_up * head * 0.17 + torso_fwd * head * 0.58)
            scene.box(mo, (head * 0.34, head * 0.11, 0.07),
                      ch.beard or (70, 52, 40),
                      _rot_axes(right, torso_up, torso_fwd, -sgn * 0.35),
                      bias=-0.62)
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
    elif hat == "fedora":
        brim_c = head_c + torso_up * head * 0.48
        scene.box(brim_c, (head * 1.55, head * 0.08, head * 1.45),
                  ch.cap or (200, 60, 70), axes)
        top_c = head_c + torso_up * head * 0.78
        scene.box(top_c, (head * 0.92, head * 0.55, head * 0.88),
                  ch.cap or (200, 60, 70), axes)
        band_c = head_c + torso_up * head * 0.58
        scene.box(band_c, (head * 0.98, head * 0.16, head * 0.94),
                  (45, 40, 55), axes, bias=-0.2)
    elif hat == "tophat":  # sombrero de copa altísimo, cómico
        brim_c = head_c + torso_up * head * 0.48
        scene.box(brim_c, (head * 1.45, head * 0.08, head * 1.35),
                  ch.cap or (55, 50, 70), axes)
        top_c = head_c + torso_up * head * 1.15
        scene.box(top_c, (head * 0.85, head * 1.30, head * 0.82),
                  ch.cap or (55, 50, 70), axes)
        band_c = head_c + torso_up * head * 0.62
        scene.box(band_c, (head * 0.92, head * 0.22, head * 0.89),
                  ch.accessory_color, axes, bias=-0.2)
    elif hat == "animal":  # v12: gorro con carita y orejas
        cap_c = head_c + torso_up * head * .56
        scene.box(cap_c, (head*1.08, head*.34, head*1.0),
                  ch.cap or (245, 95, 130), axes)
        for sgn in (-1, 1):
            ear = head_c + right*sgn*head*.42 + torso_up*head*.88
            scene.box(ear, (head*.28, head*.42, head*.18),
                      ch.cap or (245, 95, 130),
                      _rot_axes(right, torso_up, torso_fwd, -sgn*.25))
            inner = ear + torso_fwd*head*.12
            scene.box(inner, (head*.15, head*.26, .06),
                      (255, 190, 215), axes, bias=-0.35)
            eye = head_c + right*sgn*head*.22 + torso_up*head*.58 \
                + torso_fwd*head*.54
            scene.box(eye, (head*.09, head*.12, .06), (35,30,38),
                      axes, bias=-0.45)
        nose = head_c + torso_up*head*.43 + torso_fwd*head*.55
        scene.box(nose, (head*.16, head*.09, .06), (255,255,255),
                  axes, bias=-0.45)
    elif hat == "spiky":  # pelo de picos de colores, estilo avatar
        for i, dx in enumerate((-0.36, -0.18, 0.0, 0.18, 0.36)):
            spike_h = head * (0.42 if i % 2 else 0.58)
            spike_c = (head_c + right * head * dx
                       + torso_up * (head * 0.50 + spike_h / 2)
                       - torso_fwd * head * 0.05)
            scene.box(spike_c, (head * 0.20, spike_h, head * 0.55),
                      ch.hair,
                      _rot_axes(right, torso_up, torso_fwd, -dx * 0.9))
        fringe = head_c + torso_up * head * 0.46 + torso_fwd * head * 0.40
        scene.box(fringe, (head * 1.02, head * 0.22, head * 0.20),
                  ch.hair, axes, bias=-0.3)
    elif hat == "mohawk":
        for i in range(5):
            dz = -0.36 + i * 0.18
            spike_c = (head_c + torso_up * head * 0.78
                       + torso_fwd * head * dz)
            scene.box(spike_c, (head * 0.16, head * 0.55, head * 0.20),
                      ch.hair, axes)
        sides = head_c + torso_up * head * 0.50 - torso_fwd * head * 0.06
        scene.box(sides, (head * 1.0, head * 0.20, head * 0.96),
                  (52, 44, 48), axes)
    elif hat != "none":
        hair_c = head_c + torso_up * head * 0.52 - torso_fwd * head * 0.06
        scene.box(hair_c, (head * 1.0, head * 0.34, head * 0.96), ch.hair, axes)
        back = head_c - torso_fwd * head * 0.48 + torso_up * head * 0.05
        scene.box(back, (head * 0.95, head * 0.95, head * 0.22), ch.hair, axes)
        pony = head_c - torso_fwd * head * 0.62 + torso_up * head * 0.30
        scene.box(pony, (head * 0.34, head * 0.85, head * 0.34), ch.hair, axes)
    # accesorios de cabeza/cara (v10)
    if acc == "crown":
        crown_c = head_c + torso_up * head * 0.72
        scene.box(crown_c, (head * 0.78, head * 0.22, head * 0.72),
                  (255, 205, 50), axes)
        for dx in (-0.30, 0.0, 0.30):
            tip = crown_c + right * head * dx + torso_up * head * 0.28
            scene.box(tip, (head * 0.16, head * 0.34, head * 0.16),
                      (255, 205, 50), axes)
            gem = tip + torso_fwd * head * 0.10
            scene.box(gem, (head * 0.10, head * 0.10, 0.06),
                      ch.accessory_color, axes, flat=True, bias=-0.4)
    elif acc == "glasses":
        for sgn in (-1, 1):
            lens = (head_c + right * sgn * head * 0.21
                    + torso_up * head * 0.08 + torso_fwd * head * 0.60)
            scene.box(lens, (head * 0.34, head * 0.30, 0.05),
                      ch.accessory_color, axes, bias=-0.7)
            shine = lens + right * head * 0.07 + torso_up * head * 0.06 \
                + torso_fwd * 0.04
            scene.box(shine, (head * 0.10, head * 0.16, 0.05),
                      (255, 255, 255), axes, flat=True, bias=-0.75)
        bridge = head_c + torso_up * head * 0.14 + torso_fwd * head * 0.60
        scene.box(bridge, (head * 0.20, head * 0.07, 0.05),
                  (40, 36, 44), axes, bias=-0.7)
    elif acc == "headphones":
        band = head_c + torso_up * head * 0.62
        scene.box(band, (head * 1.12, head * 0.14, head * 0.30),
                  ch.accessory_color, axes)
        for sgn in (-1, 1):
            cup = head_c + right * sgn * head * 0.58 + torso_up * head * 0.05
            scene.box(cup, (head * 0.20, head * 0.46, head * 0.46),
                      ch.accessory_color, axes)
            pad = cup + right * sgn * head * 0.12
            scene.box(pad, (head * 0.08, head * 0.30, head * 0.30),
                      (255, 255, 255), axes, bias=-0.3)
    return hands


# ------------------------------------------------------------------ perro héroe
@dataclass
class Dog:
    """Perro cuadrúpedo de bloques con capa y poderes (v10)."""
    pos: tuple = (0, 0, 6)
    yaw: float = math.pi
    height: float = 1.5          # alto a la cabeza, parado
    body: tuple = (245, 180, 90)
    belly: tuple = (255, 240, 210)
    ear: tuple = (150, 95, 55)
    cape: tuple = (235, 60, 80)
    walk: float = 0.0            # fase de trote
    fly: float = 0.0             # 0 en el suelo, 1 volando alto
    power: float = 0.0           # 0..1 brillo/estrellas de poder
    bark: float = 0.0            # 0 hocico cerrado, 1 ladrando
    wag: float = 0.0             # fase de la cola
    bounce: float = 0.0
    smile: float = 1.0
    expression: str | None = "feliz"
    talk: float = 0.0


def draw_sparkles(scene: Scene, center, radius=1.2, n=10, phase=0.0,
                  color=(255, 220, 80)):
    """Estrellitas mágicas flotando (poderes, magia)."""
    c = np.array(center, float)
    for i in range(n):
        a = phase + i * 2.399
        r = radius * (0.55 + 0.45 * ((i * 37 % 10) / 10))
        p = c + np.array([math.cos(a) * r,
                          math.sin(phase * 2 + i * 1.7) * radius * 0.45,
                          math.sin(a) * r * 0.6])
        s = 0.055 + 0.035 * ((i * 13 % 5) / 5)
        scene.box(tuple(p), (s * 2.4, s * 0.55, s * 0.55), color,
                  flat=True, bias=-0.5)
        scene.box(tuple(p), (s * 0.55, s * 2.4, s * 0.55), color,
                  flat=True, bias=-0.5)


def draw_dog(scene: Scene, dog: Dog):
    h = dog.height
    fwd = np.array([math.sin(dog.yaw), 0, math.cos(dog.yaw)])
    right = np.array([math.cos(dog.yaw), 0, -math.sin(dog.yaw)])
    up = np.array([0, 1, 0], float)
    axes = np.stack([right, up, fwd], axis=1)
    lift = dog.fly * h * 1.15 + dog.bounce
    base = np.array(dog.pos, float) + up * lift
    # sombra (se encoge cuando vuela)
    sh = 1.0 - dog.fly * 0.45
    scene.box((dog.pos[0], 0.055, dog.pos[2]),
              (h * 0.85 * sh, 0.02, h * 1.5 * sh), (82, 116, 84),
              axes, bias=-0.04)
    body_len, body_h, body_w = h * 0.95, h * 0.42, h * 0.46
    leg = h * 0.38
    body_c = base + up * (leg + body_h / 2)
    # capa detrás, ondeando (antes del cuerpo para que quede atrás)
    sway = math.sin(dog.wag * 1.3) * 0.08
    for i in range(3):
        cape_c = (body_c - fwd * (body_len * (0.55 + i * 0.22))
                  + up * body_h * (0.28 - i * 0.30) + right * sway * i)
        scene.box(cape_c, (body_w * (1.05 + i * 0.18), body_h * 0.55, 0.05),
                  dog.cape, axes, bias=0.06)
    # patas trotando (diagonales juntas) o recogidas al volar
    trot = math.sin(dog.walk) * (0.55 if dog.fly < 0.5 else 0.15)
    for sx, sz, ph in ((-1, 1, trot), (1, 1, -trot),
                       (-1, -1, -trot), (1, -1, trot)):
        pivot = (base + right * sx * body_w * 0.34
                 + fwd * sz * body_len * 0.36 + up * leg)
        foot = _limb(scene, pivot, right, fwd, leg, h * 0.15,
                     dog.body, ph, 0.02, sx, up=up)
        scene.box(foot + fwd * h * 0.07, (h * 0.17, h * 0.09, h * 0.30),
                  dog.belly, axes)
    # cuerpo + panza + mancha
    scene.box(body_c, (body_w, body_h, body_len), dog.body, axes)
    belly_c = body_c - up * body_h * 0.30 + fwd * body_len * 0.05
    scene.box(belly_c, (body_w * 0.8, body_h * 0.45, body_len * 0.8),
              dog.belly, axes, bias=-0.15)
    spot_c = body_c + right * body_w * 0.52 + up * body_h * 0.12
    scene.box(spot_c, (0.05, body_h * 0.5, body_len * 0.4), dog.ear,
              axes, bias=-0.2)
    # cola que se mueve feliz
    wag_a = math.sin(dog.wag) * 0.6
    tail_base = body_c - fwd * body_len * 0.52 + up * body_h * 0.30
    for i in range(2):
        tail_c = (tail_base - fwd * h * (0.16 + i * 0.20)
                  + up * h * (0.14 + i * 0.18)
                  + right * math.sin(dog.wag + i * 0.7) * h * 0.14)
        scene.box(tail_c, (h * 0.13, h * 0.30, h * 0.13), dog.body,
                  _rot_axes(right, up, fwd, wag_a * 0.4))
    # cabeza bloque grande con hocico
    head = h * 0.52
    head_c = (body_c + fwd * (body_len * 0.52 + head * 0.32)
              + up * body_h * 0.42)
    scene.box(head_c, (head * 0.95, head * 0.92, head * 0.90), dog.body, axes)
    snout_c = head_c + fwd * head * 0.55 - up * head * 0.14
    scene.box(snout_c, (head * 0.55, head * 0.42, head * 0.45),
              dog.belly, axes, bias=-0.2)
    nose_c = snout_c + fwd * head * 0.26 + up * head * 0.08
    scene.box(nose_c, (head * 0.30, head * 0.22, head * 0.16),
              (45, 38, 48), axes, bias=-0.45)
    # boca: lengua fuera si ladra/feliz, cerrada si no
    bark = max(dog.bark, dog.talk)
    if bark > 0.08:
        mouth_c = snout_c + fwd * head * 0.20 - up * head * 0.30
        scene.box(mouth_c, (head * 0.40, head * (0.10 + 0.22 * bark), 0.07),
                  (120, 45, 50), axes, bias=-0.5)
        tongue_c = mouth_c + fwd * head * 0.10 - up * head * 0.16
        scene.box(tongue_c, (head * 0.24, head * 0.26, 0.06),
                  (248, 130, 160), axes, bias=-0.55)
    # ojos grandes con brillo + cejas de héroe
    for sgn in (-1, 1):
        eye = (head_c + right * sgn * head * 0.24 + up * head * 0.14
               + fwd * head * 0.48)
        scene.box(eye, (head * 0.20, head * 0.26, 0.07),
                  (255, 255, 255), axes, bias=-0.5)
        pupil = eye + fwd * 0.05
        scene.box(pupil, (head * 0.11, head * 0.16, 0.07),
                  (36, 32, 38), axes, bias=-0.6)
        brow = eye + up * head * 0.24
        scene.box(brow, (head * 0.26, head * 0.07, 0.07), dog.ear,
                  _rot_axes(right, up, fwd, sgn * 0.35), bias=-0.55)
        # oreja caída
        ear_c = (head_c + right * sgn * head * 0.55 + up * head * 0.28
                 - fwd * head * 0.05)
        scene.box(ear_c, (head * 0.22, head * 0.62, head * 0.40),
                  dog.ear, _rot_axes(right, up, fwd, sgn * 0.18))
        cheek = (head_c + right * sgn * head * 0.36 - up * head * 0.10
                 + fwd * head * 0.48)
        scene.box(cheek, (head * 0.18, head * 0.12, 0.06),
                  (248, 160, 150), axes, bias=-0.5)
    # collar con emblema de estrella
    collar_c = body_c + fwd * body_len * 0.50 + up * body_h * 0.30
    scene.box(collar_c, (body_w * 0.95, h * 0.14, h * 0.22),
              (60, 110, 235), axes, bias=-0.25)
    emblem_c = collar_c + fwd * h * 0.14 - up * h * 0.10
    scene.box(emblem_c, (h * 0.20, h * 0.20, 0.05), (255, 220, 80),
              _rot_axes(right, up, fwd, math.pi / 4), flat=True, bias=-0.5)
    # poderes: estrellitas + rayos de luz
    if dog.power > 0.05:
        draw_sparkles(scene, tuple(body_c + up * h * 0.25),
                      radius=h * (0.75 + 0.35 * dog.power),
                      n=int(6 + 8 * dog.power), phase=dog.wag * 1.6)
        for i in range(4):
            a = dog.wag * 2.0 + i * math.pi / 2
            p1 = body_c + np.array([math.cos(a) * h * 0.55, h * 0.1,
                                    math.sin(a) * h * 0.55])
            p2 = body_c + np.array([math.cos(a) * h * 1.05, h * 0.35,
                                    math.sin(a) * h * 1.05])
            scene.lines.append((tuple(p1), tuple(p2), (255, 225, 110), 5))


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
    font = ImageFont.truetype(FONT_PATH, 45)
    d = ImageDraw.Draw(img)
    # partir en líneas de máximo ~20 caracteres
    lines, line = [], []
    for i, w in enumerate(words):
        cur = " ".join(x.upper() for _, x in line)
        if line and d.textlength(cur + " " + w.upper(), font=font) > W - 70:
            lines.append(line)
            line = []
        line.append((i, w))
    if line:
        lines.append(line)
    line_h = 62
    y = H - 330 - line_h * len(lines)
    for ln in lines:
        widths = [d.textlength(w.upper(), font=font) for _, w in ln]
        total = sum(widths) + 20 * (len(ln) - 1)
        x = (W - total) / 2
        for (i, w), ww in zip(ln, widths):
            clean = ''.join(c for c in w.lower() if c.isalnum())
            keyword_colors = {
                'nene': (80, 225, 255), 'malo': (255, 214, 64),
                'huss': (255, 130, 220), 'pueblo': (80, 225, 255),
                'libro': (255, 130, 220), 'perro': (120, 255, 170),
                'perros': (120, 255, 170), 'poderes': (255, 170, 70),
                'casa': (255, 214, 64), 'promesa': (255, 130, 220),
                'amor': (255, 130, 170), 'nadie': (255, 170, 70),
                'canción': (255, 130, 220), 'cancion': (255, 130, 220),
                'escuela': (80, 225, 255), 'autobús': (255, 214, 64),
                'autobus': (255, 214, 64), 'mercado': (120, 255, 170),
                'sombra': (170, 140, 255), 'sombras': (170, 140, 255),
                'gravedad': (80, 225, 255), 'jueves': (255, 170, 70),
                'verdad': (120, 255, 170), 'huellas': (80, 225, 255),
                'brillan': (255, 214, 64), 'ayer': (255, 130, 220),
                'puerta': (255, 170, 70), 'campana': (255, 214, 64),
                'todos': (80, 225, 255), 'excepto': (255, 170, 70),
            }
            color = ((255, 255, 255) if i == current else
                     keyword_colors.get(clean, (255, 232, 90)))
            d.text((x, y), w.upper(), font=font, fill=color,
                   stroke_width=8, stroke_fill=(18, 18, 28))
            x += ww + 20
        y += line_h
    return img


def build_interior(scene: Scene, t: float):
    """Interior simple: sala/cocina con ventana, sofá, mesa y lámpara.

    Los personajes se paran en z~5-7 como en la calle; la pared del
    fondo va en z=10.5 para que la cámara de siempre funcione.
    """
    # piso de madera en teselas
    for z0 in range(-4, 14, 2):
        for x0 in range(-8, 8, 2):
            c = (196, 150, 105) if (x0 // 2 + z0 // 2) % 2 else (178, 132, 92)
            scene.box((x0 + 1, -0.05, z0 + 1), (2.02, 0.1, 2.02), c,
                      bias=0.3)
    # alfombra
    scene.box((0, 0.03, 6.2), (5.6, 0.05, 4.2), (205, 80, 95), bias=0.1)
    scene.box((0, 0.05, 6.2), (4.6, 0.05, 3.3), (245, 200, 120), bias=0.05)
    # pared del fondo y laterales
    scene.box((0, 4.5, 10.8), (17, 9.0, 0.4), (250, 228, 195), flat=True)
    scene.box((-8.2, 4.5, 4), (0.4, 9.0, 14), (242, 210, 175), flat=True)
    scene.box((8.2, 4.5, 4), (0.4, 9.0, 14), (242, 210, 175), flat=True)
    # ventana con cortinas y luz de luna/día
    scene.box((-2.35, 3.3, 10.55), (2.6, 2.6, 0.12), (165, 215, 250),
              bias=-0.25)
    scene.box((-2.35, 3.3, 10.48), (0.14, 2.6, 0.10), (255, 255, 255),
              bias=-0.3)
    scene.box((-2.35, 3.3, 10.48), (2.6, 0.14, 0.10), (255, 255, 255),
              bias=-0.3)
    for dx in (-1.55, 1.55):
        scene.box((-2.35 + dx, 3.3, 10.45), (0.55, 2.9, 0.14),
                  (235, 110, 140), bias=-0.3)
    # cuadro enmarcado (foto familiar de bloques)
    scene.box((2.35, 3.5, 10.55), (2.2, 1.7, 0.12), (140, 95, 60), bias=-0.25)
    scene.box((2.35, 3.5, 10.48), (1.9, 1.4, 0.10), (190, 225, 245),
              bias=-0.3)
    for i, c in enumerate([(245, 90, 80), (70, 170, 240), (250, 200, 70)]):
        scene.box((1.80 + i * 0.55, 3.35, 10.42), (0.42, 0.75, 0.08), c,
                  bias=-0.35)
        scene.box((1.80 + i * 0.55, 3.95, 10.42), (0.36, 0.36, 0.08),
                  (246, 196, 150), bias=-0.35)
    # sofá
    scene.box((-3.35, 0.65, 8.6), (3.4, 0.9, 1.5), (95, 140, 220))
    scene.box((-3.35, 1.45, 9.25), (3.4, 1.1, 0.45), (80, 125, 205))
    for dx in (-1.85, 1.85):
        scene.box((-3.35 + dx, 1.0, 8.6), (0.5, 1.3, 1.5), (80, 125, 205))
    scene.box((-4.05, 1.25, 8.7), (0.8, 0.8, 0.25), (250, 200, 70))
    scene.box((-2.65, 1.25, 8.7), (0.8, 0.8, 0.25), (245, 130, 170))
    # mesa con frasco y pelota (props que cuentan historia)
    scene.box((3.25, 0.95, 8.4), (2.6, 0.16, 1.5), (150, 105, 70))
    for dx, dz in ((-1.1, -0.6), (1.1, -0.6), (-1.1, 0.6), (1.1, 0.6)):
        scene.box((3.25 + dx, 0.45, 8.4 + dz), (0.16, 0.9, 0.16),
                  (120, 82, 55))
    scene.cylinder((2.8, 1.35, 8.3), 0.34, 0.65, (200, 235, 250), seg=12)
    scene.cylinder((2.8, 1.22, 8.3), 0.30, 0.35, (255, 210, 80), seg=12)
    scene.sphere((3.85, 1.35, 8.5), (0.34, 0.34, 0.34), (245, 90, 80),
                 seg=12, rings=8)
    # lámpara de pie encendida
    scene.cylinder((4.65, 1.5, 9.6), 0.07, 3.0, (90, 80, 70), seg=8)
    scene.cylinder((4.65, 3.25, 9.6), 0.55, 0.75, (255, 225, 150), seg=12)
    # caja vieja con tapa entreabierta
    scene.box((-6.3, 0.5, 5.6), (1.5, 1.0, 1.2), (185, 145, 100))
    scene.box((-6.3, 1.12, 5.15), (1.5, 0.12, 1.0), (165, 125, 85))


    # v12: cocina/props de historia: repisa, tazas, frutero, diploma,
    # celular y micrófono sobre la mesa.
    scene.box((3.7, 3.15, 10.45), (3.2, .16, .55), (150, 105, 70),
              bias=-0.25)
    for i, c in enumerate([(245,90,80),(80,190,250),(255,205,70),
                           (120,220,140)]):
        x = 2.55 + i*.72
        scene.cylinder((x, 3.48, 10.35), .20, .48, c, seg=10)
        scene.box((x+.25, 3.48, 10.35), (.08,.28,.08), c, bias=-0.3)
    scene.cylinder((3.2, 1.18, 8.05), .48, .22, (240,240,245), seg=14)
    for i,c in enumerate([(245,80,65),(255,165,45),(150,220,90)]):
        scene.sphere((2.93+i*.28, 1.42, 8.05), (.17,.17,.17), c,
                     seg=9, rings=7)
    scene.box((-4.55, 3.65, 10.5), (1.65, 1.2, .1), (95,70,55), bias=-0.25)
    scene.box((-4.55, 3.65, 10.42), (1.4, .95, .08), (255,250,230),
              bias=-0.32)
    scene.cylinder((-4.1, 3.32, 10.34), .16, .08, (235,70,70), seg=12)
    scene.box((3.85, 1.22, 8.75), (.42,.08,.72), (35,38,48), bias=-0.3)
    scene.box((3.85, 1.28, 8.75), (.34,.04,.60), (105,220,250), bias=-0.36)
    scene.cylinder((2.45, 1.35, 8.75), .07, .75, (45,45,55), seg=8)
    scene.sphere((2.45, 1.82, 8.75), (.22,.26,.22), (65,65,78),
                 seg=10, rings=7)


def draw_book_page(img: Image.Image, title: str, text: str,
                   progress: float = 0.5):
    """Libro grande abierto con la explicación legible (v11).

    Es un prop en pantalla: dos páginas crema, lomo, título y el
    texto del origen en letra grande. La página derecha se pasa
    con una hoja que gira según `progress`, para que se sienta
    que el protagonista está leyendo de verdad.
    """
    import textwrap
    d = ImageDraw.Draw(img, "RGBA")
    # sombra y cubierta
    x0, y0, x1, y1 = 158, 452, W - 30, 918
    d.rounded_rectangle([x0 + 10, y0 + 16, x1 + 10, y1 + 16], radius=26,
                        fill=(30, 22, 18, 120))
    d.rounded_rectangle([x0, y0, x1, y1], radius=26,
                        fill=(146, 52, 48), outline=(92, 30, 30), width=6)
    # páginas
    mid = (x0 + x1) // 2
    d.rounded_rectangle([x0 + 18, y0 + 18, mid - 4, y1 - 18], radius=16,
                        fill=(255, 248, 226), outline=(214, 196, 160),
                        width=3)
    d.rounded_rectangle([mid + 4, y0 + 18, x1 - 18, y1 - 18], radius=16,
                        fill=(255, 252, 238), outline=(214, 196, 160),
                        width=3)
    d.line([mid, y0 + 22, mid, y1 - 22], fill=(196, 172, 132), width=5)
    # hoja pasando (gira desde el lomo hacia la izquierda)
    flip = clamp((progress - 0.78) / 0.2) if progress > 0.78 else 0.0
    if 0.0 < flip < 1.0:
        w_page = (x1 - 18) - (mid + 4)
        edge_x = mid + 4 + w_page * math.cos(flip * math.pi)
        lift = math.sin(flip * math.pi) * 46
        d.polygon([(mid + 4, y0 + 24), (edge_x, y0 + 24 - lift),
                   (edge_x, y1 - 24 - lift), (mid + 4, y1 - 24)],
                  fill=(255, 255, 246, 235), outline=(205, 185, 148))
    # título en la página izquierda
    title_font = ImageFont.truetype(FONT_PATH, 30)
    ty = y0 + 52
    for line in textwrap.wrap(title or "El libro del pueblo", 11):
        tw = d.textlength(line, font=title_font)
        d.text(((x0 + 18 + mid - 4 - tw) / 2, ty), line,
               font=title_font, fill=(120, 52, 44))
        ty += 44
    # dibujito: estrella y líneas decorativas
    cx, cy = (x0 + mid) // 2, ty + 66
    for ang in range(0, 360, 72):
        a = math.radians(ang - 90)
        d.line([cx, cy, cx + 44 * math.cos(a), cy + 44 * math.sin(a)],
               fill=(232, 170, 60), width=9)
    d.ellipse([cx - 17, cy - 17, cx + 17, cy + 17],
              fill=(255, 214, 64), outline=(200, 140, 40), width=4)
    for i in range(4):
        ly = cy + 96 + i * 34
        d.line([x0 + 52, ly, mid - 44 - (i % 2) * 34, ly],
               fill=(222, 206, 172), width=7)
    # texto de la explicación en la página derecha, grande y legible
    body_font = ImageFont.truetype(FONT_PATH, 28)
    lines = []
    for para in (text or "").split("\n"):
        lines += textwrap.wrap(para, 13) or [""]
    ly = y0 + 54
    for line in lines[:12]:
        d.text((mid + 30, ly), line, font=body_font, fill=(62, 48, 38))
        ly += 39
    # numerito de página
    page_font = ImageFont.truetype(FONT_PATH, 24)
    d.text((x1 - 66, y1 - 58), "7", font=page_font, fill=(160, 138, 104))
    return img


# ------------------------------------------------------------- sets v13
# Escenarios pedidos por guion (campo "set"): escuela, salón,
# autobús, mercado, calle de casas de colores y cocina/comedor.
# Todos dejan el centro (z 4.5-7.5) libre para los personajes y
# ponen el detalle al fondo/lados, como en las referencias: el
# escenario cuenta dónde estamos sin tapar la actuación.

def _floor_tiles(scene, colors, zmax=14):
    for z0 in range(-4, zmax, 2):
        for x0 in range(-8, 8, 2):
            c = colors[(x0 // 2 + z0 // 2) % len(colors)]
            scene.box((x0 + 1, -0.05, z0 + 1), (2.02, 0.1, 2.02), c,
                      bias=0.3)


def _back_wall(scene, color, z=10.8):
    # solo pared del fondo: las laterales, con el algoritmo del
    # pintor, tapan todo el set (su profundidad media gana)
    scene.box((0, 4.5, z), (17, 9.0, 0.4), color, flat=True, bias=0.6)


def _sign(scene, x, y, z, w, color):
    scene.box((x, y, z), (w, 0.62, 0.12), color, bias=-0.3)
    scene.box((x, y, z - 0.08), (w * 0.82, 0.16, 0.08),
              (255, 255, 255), bias=-0.38)


def build_school_hall(scene: Scene, t: float):
    """Pasillo de escuela: casilleros de colores, reloj, puerta."""
    _floor_tiles(scene, [(235, 238, 245), (120, 170, 225)])
    _back_wall(scene, (250, 236, 205))
    locker_colors = [(245, 90, 80), (250, 190, 60), (80, 190, 160),
                     (90, 140, 250), (190, 110, 245), (250, 130, 180)]
    for i in range(6):
        x = -3.9 + i * 1.3
        if i == 3:
            continue  # hueco: puerta del salón
        scene.box((x, 1.85, 10.35), (1.35, 3.7, 0.55),
                  locker_colors[i])
        scene.box((x, 2.75, 10.02), (0.85, 0.12, 0.08),
                  (60, 60, 75), bias=-0.35)
        scene.box((x + 0.42, 1.85, 10.02), (0.12, 0.5, 0.08),
                  (240, 240, 245), bias=-0.35)
        scene.box((x, 3.25, 10.02), (0.55, 0.4, 0.08),
                  (255, 255, 255), bias=-0.35)
    # puerta abierta con luz del salón
    scene.box((0.0, 2.0, 10.45), (1.5, 4.0, 0.18), (255, 226, 150),
              bias=-0.2)
    scene.box((0.72, 2.0, 10.1), (0.12, 4.0, 0.7), (150, 105, 70))
    # reloj y letrero de la escuela
    scene.cylinder((3.3, 4.9, 10.45), 0.62, 0.16, (255, 255, 255),
                   seg=16)
    scene.box((3.3, 4.9, 10.32), (0.1, 0.1, 0.08), (50, 50, 60),
              bias=-0.4)
    scene.box((3.52, 5.12, 10.32), (0.55, 0.09, 0.08), (50, 50, 60),
              bias=-0.4)
    _sign(scene, 0.6, 6.1, 10.5, 4.6, (80, 170, 240))
    # mochilas en el piso y planta
    for x, c in [(-3.6, (245, 90, 120)), (3.7, (80, 200, 170))]:
        scene.box((x, 0.55, 8.9), (0.95, 1.1, 0.55), c)
        scene.box((x, 0.95, 8.58), (0.65, 0.5, 0.1),
                  (255, 255, 255), bias=-0.3)
    scene.cylinder((-4.2, 0.45, 8.6), 0.45, 0.9, (190, 95, 70), seg=10)
    scene.sphere((-4.2, 1.45, 8.6), (0.65, 0.75, 0.65), (80, 185, 95),
                 seg=10, rings=7)


def build_classroom(scene: Scene, t: float):
    """Salón: pizarrón, pupitres, banderines, ventana, escritorio."""
    _floor_tiles(scene, [(210, 180, 140), (196, 165, 125)])
    _back_wall(scene, (245, 240, 220))
    # pizarrón verde con "tiza"
    scene.box((-0.9, 3.6, 10.5), (5.2, 3.1, 0.16), (70, 140, 105),
              bias=-0.2)
    scene.box((-0.9, 5.28, 10.42), (5.5, 0.22, 0.2), (150, 105, 70),
              bias=-0.3)
    for i, (x, y, w) in enumerate([(-3.6, 4.35, 2.2), (-3.2, 3.8, 3.0),
                                   (-3.8, 3.25, 1.8), (0.2, 4.3, 1.4)]):
        scene.box((x, y, 10.38), (w, 0.13, 0.08), (245, 250, 245),
                  bias=-0.38)
    scene.sphere((0.9, 3.35, 10.38), (0.42, 0.42, 0.1),
                 (255, 214, 90), seg=12, rings=8)
    # ventana con cortinas a la derecha
    scene.box((3.15, 3.7, 10.5), (1.9, 3.0, 0.14), (170, 220, 250),
              bias=-0.2)
    scene.box((3.15, 3.7, 10.4), (0.14, 3.0, 0.1), (255, 255, 255),
              bias=-0.32)
    for dx in (-1.55, 1.55):
        scene.box((3.15 + dx * 0.72, 3.7, 10.38), (0.5, 3.3, 0.14),
                  (250, 170, 70), bias=-0.32)
    # banderines de colores cruzando el techo
    cols = [(245, 90, 80), (250, 190, 60), (80, 200, 160),
            (90, 150, 250), (210, 120, 245)]
    for i in range(9):
        x = -4.0 + i * 1.0
        y = 6.35 - 0.35 * math.sin(i / 8 * math.pi)
        scene.add_face([(x - 0.42, y, 9.6), (x + 0.42, y, 9.6),
                        (x, y - 0.85, 9.6)], cols[i % len(cols)],
                       flat=True, bias=-0.3)
    # pupitres a los lados (centro libre para actuar)
    for x, z in [(-3.5, 7.6), (-3.5, 9.4), (3.5, 7.6), (3.5, 9.4),
                 (-2.2, 9.6), (2.2, 9.6)]:
        scene.box((x, 0.95, z), (1.5, 0.14, 1.0), (240, 205, 150))
        scene.box((x, 0.45, z), (1.3, 0.85, 0.8), (120, 160, 220))
        scene.box((x, 1.1, z - 0.15), (0.7, 0.1, 0.5),
                  (255, 255, 255), bias=-0.25)
        scene.sphere((x + 0.5, 1.18, z + 0.25), (0.16, 0.16, 0.16),
                     (245, 80, 70), seg=8, rings=6)
    # escritorio de la maestra con manzana y campanita
    scene.box((3.55, 0.8, 5.2), (2.2, 1.5, 1.2), (160, 110, 72))
    scene.sphere((3.15, 1.75, 5.1), (0.22, 0.22, 0.22), (245, 70, 70),
                 seg=10, rings=7)
    scene.cylinder((4.0, 1.68, 5.3), 0.24, 0.28, (255, 214, 90),
                   seg=12)


def build_bus_exterior(scene: Scene, t: float):
    """Autobús amarillo cruzando al fondo, parada y banca."""
    build_town(scene, t)
    bx, bz = 0.7, 12.3
    scene.box((bx, 2.0, bz), (7.8, 3.0, 2.7), (250, 190, 45))
    scene.box((bx, 3.65, bz), (8.0, 0.35, 2.9), (255, 220, 110))
    scene.box((bx, 0.62, bz), (7.9, 0.55, 2.8), (70, 70, 85))
    for i in range(4):  # ventanas con pasajeros asomados
        x = bx - 2.85 + i * 1.75
        scene.box((x, 2.75, bz - 1.38), (1.35, 1.15, 0.08),
                  (165, 220, 250), bias=-0.3)
        scene.box((x, 2.5, bz - 1.46), (0.62, 0.62, 0.06),
                  [(245, 120, 170), (110, 200, 250), (150, 230, 140),
                   (255, 205, 90)][i], bias=-0.38)
        scene.box((x, 3.05, bz - 1.48), (0.46, 0.46, 0.06),
                  (246, 196, 150), bias=-0.4)
    scene.box((bx + 3.15, 1.7, bz - 1.38), (1.0, 2.4, 0.08),
              (200, 235, 250), bias=-0.3)  # puerta
    scene.box((bx, 3.95, bz - 1.42), (3.6, 0.55, 0.08),
              (70, 140, 230), bias=-0.3)   # letrero de ruta
    for x in (bx - 2.7, bx + 2.7):  # ruedas
        scene.sphere((x, 0.62, bz - 1.25), (0.62, 0.62, 0.3),
                     (45, 45, 55), seg=14, rings=9)
        scene.sphere((x, 0.62, bz - 1.5), (0.3, 0.3, 0.12),
                     (220, 225, 235), seg=12, rings=8)
    # parada: poste con letrero y banca a la izquierda
    scene.cylinder((-3.1, 1.9, 7.8), 0.08, 3.8, (90, 95, 110), seg=8)
    scene.box((-3.1, 3.95, 7.8), (1.15, 0.85, 0.12), (70, 170, 240),
              bias=-0.25)
    scene.box((-3.1, 3.95, 7.7), (0.85, 0.5, 0.08), (255, 255, 255),
              bias=-0.35)
    scene.box((-3.2, 0.75, 9.3), (2.6, 0.16, 0.8), (160, 110, 72))
    scene.box((-3.2, 1.25, 9.65), (2.6, 0.7, 0.14), (160, 110, 72))


def build_bus_interior(scene: Scene, t: float):
    """Interior del autobús: asientos, tubos, ventanas, volante."""
    _floor_tiles(scene, [(105, 110, 125), (92, 98, 115)])
    _back_wall(scene, (250, 205, 90), z=11.4)
    # parabrisas y espejo
    scene.box((-1.8, 3.9, 11.05), (4.6, 2.6, 0.14), (175, 225, 250),
              bias=-0.2)
    scene.box((2.6, 3.9, 11.05), (3.2, 2.6, 0.14), (175, 225, 250),
              bias=-0.2)
    scene.box((0.3, 5.6, 10.9), (1.7, 0.55, 0.12), (70, 75, 90),
              bias=-0.3)
    # volante y tablero a la izquierda
    scene.cylinder((-3.6, 2.1, 10.2), 0.72, 0.16, (55, 58, 70), seg=16)
    scene.cylinder((-3.6, 2.1, 10.05), 0.5, 0.12, (250, 205, 90),
                   seg=16)
    scene.box((-3.6, 1.15, 10.45), (2.6, 1.1, 0.7), (95, 100, 115))
    # filas de asientos a los lados con pasajeros de bloque
    seat_cols = [(80, 160, 240), (245, 120, 150), (110, 210, 160),
                 (250, 190, 80)]
    for i, (x, z) in enumerate([(-3.55, 6.4), (-3.55, 8.6), (3.55, 6.4),
                                (3.55, 8.6), (3.55, 10.2), (-3.55, 10.2)]):
        c = seat_cols[i % len(seat_cols)]
        scene.box((x, 0.75, z), (1.7, 0.35, 1.25), c)
        scene.box((x, 1.65, z + 0.55), (1.7, 1.65, 0.32), c)
        if i % 2 == 0:  # pasajero asomado
            scene.box((x, 2.15, z + 0.15), (0.85, 0.95, 0.7),
                      seat_cols[(i + 1) % len(seat_cols)])
            scene.box((x, 2.95, z + 0.15), (0.68, 0.68, 0.62),
                      (246, 196, 150))
    # tubos amarillos para agarrarse
    for x in (-2.45, 2.45):
        scene.cylinder((x, 2.6, 7.6), 0.07, 5.2, (250, 205, 60), seg=8)
    scene.box((0, 5.15, 7.6), (7.0, 0.14, 0.14), (250, 205, 60))
    for i in range(5):  # agarraderas colgando
        x = -2.8 + i * 1.4
        scene.cylinder((x, 4.75, 7.6), 0.035, 0.7, (90, 90, 100), seg=6)
        scene.cylinder((x, 4.32, 7.6), 0.2, 0.1, (245, 90, 80), seg=10)


def build_market(scene: Scene, t: float):
    """Mercado: puestos con toldo a rayas, banderines, cajas, fruta."""
    build_town(scene, t)
    cols = [(245, 90, 80), (250, 190, 60), (80, 200, 160),
            (90, 150, 250), (245, 130, 200)]
    # banderines cruzando la calle
    for row_z, base_y in ((5.2, 6.1), (10.5, 6.5)):
        for i in range(9):
            x = -4.0 + i * 1.0
            y = base_y - 0.45 * math.sin(i / 8 * math.pi)
            scene.add_face([(x - 0.45, y, row_z), (x + 0.45, y, row_z),
                            (x, y - 0.9, row_z)], cols[i % len(cols)],
                           flat=True, bias=-0.3)
    # puesto grande al fondo con letrero y fruta
    scene.box((-2.7, 0.85, 11.8), (4.2, 1.7, 2.0), (170, 120, 80))
    for dx in (-2.1, 2.1):
        scene.cylinder((-2.7 + dx, 1.9, 11.0), 0.09, 3.8,
                       (105, 72, 48), seg=8)
    for i in range(7):
        c = (255, 255, 255) if i % 2 else (245, 90, 80)
        scene.box((-4.75 + i * 0.68, 3.85, 11.3), (0.7, 0.12, 2.6), c,
                  bias=-0.1)
    _sign(scene, -2.7, 3.15, 10.72, 3.2, (250, 190, 60))
    for i, c in enumerate(cols * 2):
        x = -4.4 + (i % 5) * 0.85
        z = 11.35 + (i // 5) * 0.8
        scene.box((x, 1.85, z), (0.72, 0.3, 0.62), (185, 130, 82))
        for j in range(3):
            scene.sphere((x - 0.2 + j * 0.2, 2.12, z), (0.15, 0.15, 0.15),
                         c, seg=8, rings=6)
    # puesto de pan a la derecha
    scene.box((3.35, 0.85, 10.6), (3.2, 1.7, 1.8), (150, 105, 72))
    for i in range(6):
        c = (255, 255, 255) if i % 2 else (80, 190, 160)
        scene.box((1.95 + i * 0.56, 3.45, 10.2), (0.58, 0.12, 2.3), c,
                  bias=-0.1)
    _sign(scene, 3.35, 2.85, 9.62, 2.6, (245, 130, 200))
    for i in range(6):
        scene.sphere((2.45 + (i % 3) * 0.9, 1.95, 10.25 + (i // 3) * 0.7),
                     (0.36, 0.24, 0.3), (240, 190, 120), seg=10, rings=7)
    # cajas y costales en el piso
    for x, z, c in [(-3.4, 8.8, (185, 130, 82)), (3.6, 8.2, (170, 120, 80)),
                    (-3.2, 8.0, (150, 190, 120))]:
        scene.box((x, 0.42, z), (1.15, 0.85, 0.95), c)


def build_colorful_street(scene: Scene, t: float):
    """Calle de casas de colores con ventanas abiertas y vecinos."""
    build_town(scene, t)
    house_cols = [(250, 150, 160), (140, 210, 250), (255, 220, 130),
                  (170, 235, 180), (215, 180, 250), (255, 190, 140)]
    # fachada corrida al fondo, como la cuadra de la referencia
    for i in range(5):
        x = -5.4 + i * 2.7
        h = 4.6 + (i % 2) * 0.9
        scene.box((x, h / 2, 14.2), (2.65, h, 2.6), house_cols[i])
        scene.roof((x, h, 14.2), (3.0, 1.1, 3.0),
                   ROOF_COLORS[i % len(ROOF_COLORS)])
        # ventana abierta con contraventanas y vecino asomado
        wy = h * 0.62
        scene.box((x, wy, 12.86), (1.15, 1.35, 0.12), (90, 70, 80),
                  bias=-0.25)
        for dx in (-0.85, 0.85):
            scene.box((x + dx, wy, 12.8), (0.5, 1.35, 0.1),
                      (245, 245, 245), bias=-0.3)
        if i % 2 == 0:
            scene.box((x, wy - 0.32, 12.72), (0.72, 0.72, 0.3),
                      cols_body := [(245, 90, 80), (80, 170, 240),
                                    (250, 190, 60)][(i // 2) % 3],
                      bias=-0.35)
            scene.box((x, wy + 0.32, 12.7), (0.58, 0.58, 0.3),
                      (246, 196, 150), bias=-0.38)
        scene.box((x, 0.95, 12.86), (0.95, 1.9, 0.12), (120, 82, 58),
                  bias=-0.25)
        scene.box((x, wy - 0.85, 12.7), (1.3, 0.26, 0.3),
                  (190, 95, 70), bias=-0.3)
        for j, c in enumerate([(245, 100, 140), (255, 205, 70),
                               (170, 130, 250)]):
            scene.sphere((x - 0.4 + j * 0.4, wy - 0.58, 12.65),
                         (0.14, 0.14, 0.14), c, seg=8, rings=6)


def build_kitchen(scene: Scene, t: float):
    """Cocina/comedor: estufa, refri, mesa puesta, ventana, reloj."""
    _floor_tiles(scene, [(245, 240, 232), (245, 170, 170)])
    _back_wall(scene, (235, 248, 240))
    # muebles de cocina al fondo
    scene.box((-2.45, 1.05, 10.2), (4.3, 2.1, 1.1), (110, 190, 200))
    scene.box((-2.45, 2.18, 10.15), (4.5, 0.16, 1.25), (255, 255, 255))
    for i in range(4):
        scene.box((-3.95 + i * 1.02, 1.05, 9.6), (0.9, 1.6, 0.1),
                  (95, 175, 190), bias=-0.3)
        scene.box((-3.95 + i * 1.02, 1.72, 9.52), (0.6, 0.1, 0.08),
                  (240, 240, 245), bias=-0.38)
    # estufa con olla y vapor
    scene.box((0.6, 1.05, 10.2), (1.9, 2.1, 1.1), (235, 238, 245))
    scene.box((0.6, 1.55, 9.6), (1.5, 1.1, 0.1), (60, 62, 75),
              bias=-0.3)
    scene.cylinder((0.25, 2.45, 10.2), 0.42, 0.45, (200, 90, 80),
                   seg=12)
    for i in range(3):
        scene.sphere((0.1 + i * 0.18, 2.95 + 0.22 * math.sin(t * 3 + i),
                      10.2), (0.16, 0.2, 0.16), (255, 255, 255),
                     seg=8, rings=6)
    # refri con imanes de colores
    scene.box((3.1, 2.2, 10.25), (1.9, 4.4, 1.15), (250, 250, 252))
    scene.box((3.1, 3.15, 9.63), (1.7, 0.1, 0.08), (200, 205, 215),
              bias=-0.3)
    for i, c in enumerate([(245, 90, 80), (250, 190, 60), (80, 200, 160),
                           (90, 150, 250), (245, 130, 200)]):
        scene.sphere((2.55 + (i % 3) * 0.5, 3.9 - (i // 3) * 0.6, 9.6),
                     (0.13, 0.13, 0.1), c, seg=8, rings=6)
    # ventana y reloj
    scene.box((3.55, 4.1, 10.5), (1.8, 2.5, 0.14), (170, 220, 250),
              bias=-0.2)
    scene.box((3.55, 4.1, 10.4), (0.13, 2.5, 0.1), (255, 255, 255),
              bias=-0.32)
    scene.cylinder((-3.9, 5.2, 10.5), 0.55, 0.14, (255, 255, 255),
                   seg=16)
    scene.box((-3.9, 5.2, 10.38), (0.09, 0.09, 0.08), (50, 50, 60),
              bias=-0.4)
    # mesa de comedor puesta, a un lado
    scene.box((3.55, 1.0, 6.4), (2.5, 0.16, 1.9), (255, 250, 240))
    scene.box((3.55, 0.82, 6.4), (2.7, 0.2, 2.1), (245, 130, 170))
    for dx, dz in ((-1.3, -0.8), (1.3, -0.8), (-1.3, 0.8), (1.3, 0.8)):
        scene.box((3.55 + dx * 0.8, 0.45, 6.4 + dz), (0.16, 0.9, 0.16),
                  (150, 105, 70))
    for i, (dx, dz) in enumerate([(-0.9, -0.45), (0.9, -0.45),
                                  (-0.9, 0.5), (0.9, 0.5)]):
        scene.cylinder((3.55 + dx * 0.8, 1.16, 6.4 + dz), 0.34, 0.08,
                       (255, 255, 255), seg=12)
        scene.sphere((3.55 + dx * 0.8, 1.28, 6.4 + dz), (0.2, 0.13, 0.2),
                     [(245, 180, 90), (150, 220, 120), (245, 120, 140),
                      (255, 220, 110)][i], seg=9, rings=6)
    # sillas
    for x, z in [(1.95, 6.4), (5.15, 6.4)]:
        scene.box((x, 0.62, z), (0.85, 0.14, 0.85), (160, 110, 72))
        scene.box((x, 1.35, z + (0.42 if x < 4.9 else -0.42)),
                  (0.14, 1.5, 0.85), (160, 110, 72))



def build_plaza_fuente(scene: Scene, t: float, fx: str = ""):
    """v15: plaza de la fuente personaje (prueba de estilo).

    Fuente central con sombrero rojo y lentes grandes que narra,
    pila con peces y monedas, canales de agua hacia la calle,
    torre del reloj, casas de colores, puestos, farolas y árboles.
    fx: moneda | corazon | seca | lluvia | arcoiris | paraguas
    """
    dry = fx == "seca"
    # adoquín de la plaza en teselas
    tile_cols = [(226, 216, 198), (210, 198, 180), (236, 228, 212)]
    for zi, z0 in enumerate(range(-6, 22, 4)):
        for xi, x0 in enumerate(range(-12, 12, 4)):
            scene.box((x0 + 2, -0.05, z0 + 2), (4.02, 0.1, 4.02),
                      tile_cols[(xi + zi) % 3], bias=0.3)
    # canales de agua desde la fuente hacia la cámara/calles
    water = (150, 155, 150) if dry else (86, 190, 240)
    for x in (-2.6, 2.6):
        for z0 in range(-4, 12, 4):
            scene.box((x, 0.02, z0 + 2), (0.85, 0.06, 4.02), water,
                      bias=0.08)
            scene.box((x - 0.55, 0.06, z0 + 2), (0.18, 0.14, 4.02),
                      (190, 200, 215), bias=0.02)
            scene.box((x + 0.55, 0.06, z0 + 2), (0.18, 0.14, 4.02),
                      (190, 200, 215), bias=0.02)
            if not dry:  # brillos que corren por el canal
                yy = 0.07
                zz = z0 + 0.4 + ((t * 1.6 + x) % 1.4)
                scene.box((x, yy, zz), (0.5, 0.03, 0.28),
                          (215, 245, 255), flat=True, bias=-0.1)
    # casas de colores al fondo y lados
    house_cols = [(250, 170, 165), (150, 215, 250), (255, 226, 140),
                  (180, 238, 190), (222, 190, 250), (255, 200, 150)]
    for i, x in enumerate((-7.6, -4.9, 4.9, 7.6)):
        h = 4.4 + (i % 2) * 1.0
        scene.box((x, h / 2, 15.6), (2.6, h, 2.6), house_cols[i])
        scene.roof((x, h, 15.6), (3.0, 1.1, 3.0),
                   ROOF_COLORS[i % len(ROOF_COLORS)])
        for wy in (h * 0.62, h * 0.3):
            scene.box((x, wy, 14.26), (1.0, 1.1, 0.1),
                      (255, 228, 150) if i % 2 else (175, 225, 250),
                      bias=-0.3)
            scene.box((x, wy, 14.2), (0.1, 1.1, 0.08),
                      (255, 255, 255), bias=-0.36)
        scene.box((x, 0.9, 14.26), (0.9, 1.8, 0.1), (120, 82, 58),
                  bias=-0.3)
    # torre del reloj al fondo, a la derecha de la fuente
    scene.box((4.9, 4.6, 16.4), (2.5, 9.2, 2.5), (250, 240, 224))
    scene.roof((4.9, 9.2, 16.4), (3.1, 1.9, 3.1), (90, 130, 190))
    scene.sphere((4.9, 7.7, 15.1), (0.98, 0.98, 0.14),
                 (255, 255, 255), seg=18, rings=12)
    scene.sphere((4.9, 7.7, 15.0), (0.84, 0.84, 0.1),
                 (255, 250, 235), seg=18, rings=12)
    # manecillas: casi las cinco
    scene.box((4.9, 8.05, 14.9), (0.1, 0.72, 0.06), (45, 42, 55),
              bias=-0.4)
    scene.box((5.22, 7.48, 14.9), (0.62, 0.1, 0.06), (45, 42, 55),
              bias=-0.4)
    scene.sphere((4.9, 7.7, 14.88), (0.13, 0.13, 0.08), (245, 190, 60),
                 seg=10, rings=7)
    scene.box((4.9, 1.15, 15.12), (1.1, 2.3, 0.12), (110, 78, 55),
              bias=-0.3)
    scene.box((4.9, 5.6, 15.12), (1.3, 1.5, 0.1), (255, 228, 150),
              bias=-0.3)
    # puestos laterales con toldo a rayas
    for sx, c1 in ((-5.6, (245, 90, 80)), (5.9, (80, 190, 160))):
        scene.box((sx, 0.8, 11.6), (3.0, 1.6, 1.8), (170, 120, 80))
        for dx in (-1.4, 1.4):
            scene.cylinder((sx + dx, 1.8, 10.9), 0.08, 3.6,
                           (105, 72, 48), seg=8)
        for i in range(6):
            c = (255, 255, 255) if i % 2 else c1
            scene.box((sx - 1.5 + i * 0.6, 3.65, 11.25),
                      (0.62, 0.1, 2.4), c, bias=-0.1)
        _sign(scene, sx, 2.95, 10.68, 2.4, (255, 214, 80))
        for i, c in enumerate([(250, 90, 80), (255, 180, 60),
                               (150, 220, 110), (245, 140, 200)]):
            scene.sphere((sx - 1.0 + i * 0.68, 1.82, 11.2),
                         (0.26, 0.26, 0.26), c, seg=9, rings=7)
    # farolas, árboles, bancas, flores
    for x, z in [(-4.3, 4.5), (4.3, 4.5), (-4.3, 9.5), (4.3, 9.5)]:
        scene.cylinder((x, 1.7, z), 0.07, 3.4, (70, 76, 86), seg=8)
        scene.sphere((x, 3.55, z), (0.24, 0.24, 0.24),
                     (255, 240, 180), seg=9, rings=7)
    for x, z in [(-6.2, 7.5), (6.4, 7.0), (-6.4, 12.5), (6.8, 13.0)]:
        scene.cylinder((x, 0.9, z), 0.2, 1.8, (120, 84, 56), seg=8)
        scene.sphere((x, 2.7, z), (1.25, 1.35, 1.25), (92, 190, 96),
                     seg=11, rings=8)
        scene.sphere((x + 0.6, 2.15, z + 0.3), (0.75, 0.8, 0.75),
                     (118, 208, 110), seg=10, rings=7)
    for x in (-3.9, 3.9):
        scene.box((x, 0.62, 7.6), (2.2, 0.16, 0.75), (160, 110, 72))
        scene.box((x, 1.15, 7.95), (2.2, 0.65, 0.14), (160, 110, 72))
    draw_flowers(scene, (-3.6, 0, 5.6), n=12, spread=1.1, seed=15)
    draw_flowers(scene, (3.6, 0, 5.6), n=12, spread=1.1, seed=16)
    # ------- LA FUENTE PERSONAJE (centro, z=11) -------
    fz = 11.0
    stone = (196, 206, 220) if not dry else (168, 164, 156)
    # pila octogonal con borde
    scene.cylinder((0, 0.55, fz), 2.55, 1.1, stone, seg=14)
    scene.cylinder((0, 1.12, fz), 2.72, 0.24, (222, 230, 242), seg=14)
    # agua de la pila (o fondo seco agrietado)
    scene.cylinder((0, 1.06, fz), 2.34, 0.14,
                   (150, 146, 138) if dry else (92, 196, 244), seg=14)
    if dry:
        for i in range(7):  # grietas
            a = i * 0.9
            scene.box((math.cos(a) * 1.2, 1.15, fz + math.sin(a) * 1.2),
                      (1.1, 0.04, 0.09), (110, 104, 96), bias=-0.2)
    else:
        for i in range(6):  # onditas
            a = t * 0.7 + i * 0.63
            scene.sphere((math.cos(a) * 1.75, 1.16,
                          fz + math.sin(a) * 1.75), (0.3, 0.05, 0.18),
                         (190, 235, 255), seg=8, rings=5)
    # peces de colores nadando en círculo
    for i, c in enumerate([(255, 150, 60), (245, 90, 130),
                           (255, 214, 70)]):
        a = t * 0.55 + i * 2.1
        px, pz = math.cos(a) * 1.55, fz + math.sin(a) * 1.55
        scene.sphere((px, 1.18, pz), (0.34, 0.13, 0.16), c,
                     seg=9, rings=6)
        scene.add_face([(px - math.cos(a) * 0.34, 1.18,
                         pz - math.sin(a) * 0.34),
                        (px - math.cos(a) * 0.62, 1.34,
                         pz - math.sin(a) * 0.62),
                        (px - math.cos(a) * 0.62, 1.02,
                         pz - math.sin(a) * 0.62)], c, bias=-0.15)
    # monedas doradas en el fondo
    for i in range(10):
        a = i * 2.4
        r = 0.7 + (i % 4) * 0.42
        scene.cylinder((math.cos(a) * r, 1.16, fz + math.sin(a) * r),
                       0.17, 0.05, (255, 205, 70), seg=10)
    # corazón de monedas brillando (las dos monedas juntas)
    if fx in ("corazon", "lluvia", "arcoiris", "paraguas"):
        heart = [(0, 0), (-0.32, 0.22), (0.32, 0.22), (-0.5, 0.02),
                 (0.5, 0.02), (-0.3, -0.28), (0.3, -0.28), (0, -0.55)]
        pulse = 1 + 0.12 * math.sin(t * 4)
        for hx, hz in heart:
            scene.sphere((hx * pulse, 1.24, fz + 1.15 + hz * pulse),
                         (0.2, 0.09, 0.2), (255, 190, 55),
                         seg=9, rings=6)
        scene.sphere((0, 1.3, fz + 1.15), (0.3, 0.1, 0.3),
                     (255, 110, 140), seg=10, rings=7)
    # moneda cayendo con salpicadura
    if fx == "moneda" and not dry:
        ph = (t * 0.55) % 1.0
        cy = 4.6 - ph * 3.3
        scene.cylinder((0.9, cy, fz + 1.3), 0.3, 0.07,
                       (255, 205, 70), seg=12)
        if ph > 0.82:
            for i in range(6):
                a = i * 1.05
                scene.sphere((0.9 + math.cos(a) * 0.42, 1.32,
                              fz + 1.3 + math.sin(a) * 0.42),
                             (0.09, 0.16, 0.09), (190, 235, 255),
                             seg=7, rings=5)
    # columna y cuerpo de la fuente personaje
    scene.cylinder((0, 1.9, fz), 0.85, 1.7, stone, seg=12)
    scene.cylinder((0, 2.85, fz), 1.25, 0.32, (222, 230, 242), seg=12)
    body = (150, 205, 235) if not dry else (172, 170, 162)
    scene.box((0, 3.95, fz), (1.75, 1.95, 1.25), body)          # torso
    scene.box((0, 3.95, fz - 0.66), (1.15, 1.35, 0.08),
              (235, 248, 255), bias=-0.3)                        # panza
    for sx in (-1.15, 1.15):                                     # brazos
        wave = math.sin(t * 2.4 + sx) * 0.22
        scene.box((sx, 4.15 + wave, fz - 0.15), (0.55, 1.5, 0.55),
                  body)
        scene.sphere((sx, 3.32 + wave, fz - 0.2), (0.34, 0.34, 0.34),
                     (235, 248, 255), seg=9, rings=7)
    # cabeza grande con cara
    scene.box((0, 5.55, fz), (1.7, 1.45, 1.35), (240, 248, 255))
    for dx in (-0.42, 0.42):  # ojos tras lentes grandes
        scene.box((dx, 5.72, fz - 0.71), (0.3, 0.42, 0.07),
                  (35, 32, 42), bias=-0.42)
        scene.box((dx + 0.08, 5.86, fz - 0.75), (0.1, 0.12, 0.05),
                  (255, 255, 255), bias=-0.46)
        # aro del lente: cajitas en círculo sobre la cara
        for k in range(10):
            a = k / 10 * 2 * math.pi
            scene.box((dx + math.cos(a) * 0.37, 5.72 + math.sin(a) * 0.37,
                       fz - 0.74), (0.085, 0.085, 0.06),
                      (40, 90, 110), bias=-0.44)
    scene.box((0, 5.78, fz - 0.74), (0.34, 0.07, 0.06),
              (40, 90, 110), bias=-0.44)  # puente de los lentes
    # boca que se mueve como si hablara (o triste si está seca)
    if dry:
        scene.box((0, 5.02, fz - 0.71), (0.62, 0.1, 0.07),
                  (90, 70, 70), bias=-0.42)
        scene.box((-0.36, 4.92, fz - 0.71), (0.12, 0.24, 0.07),
                  (90, 70, 70), bias=-0.42)
        scene.box((0.36, 4.92, fz - 0.71), (0.12, 0.24, 0.07),
                  (90, 70, 70), bias=-0.42)
    else:
        open_h = 0.16 + 0.15 * abs(math.sin(t * 5.2))
        scene.box((0, 5.08, fz - 0.71), (0.66, open_h, 0.07),
                  (120, 60, 70), bias=-0.42)
        scene.box((0, 5.08 - open_h / 2 + 0.05, fz - 0.73),
                  (0.44, 0.09, 0.05), (250, 130, 150), bias=-0.45)
    for dx in (-0.72, 0.72):  # mejillas
        scene.sphere((dx, 5.25, fz - 0.68), (0.2, 0.14, 0.06),
                     (255, 170, 180), seg=8, rings=6)
    # sombrero rojo con ala y pompón
    scene.cylinder((0, 6.42, fz), 1.25, 0.16, (225, 55, 60), seg=16)
    scene.cylinder((0, 6.95, fz), 0.78, 0.95, (235, 65, 70), seg=14)
    scene.cylinder((0, 6.58, fz), 0.82, 0.2, (255, 255, 255), seg=14)
    scene.sphere((0, 7.55, fz), (0.3, 0.3, 0.3), (255, 255, 255),
                 seg=10, rings=7)
    # chorros de agua en arco desde las manos y la cabeza
    if not dry:
        for sx, sy in ((-1.15, 3.5), (1.15, 3.5), (0, 6.35)):
            for i in range(9):
                u = i / 8
                if sx == 0:
                    px = math.sin(u * 3.4 + t * 2) * 0.5
                    py = sy + math.sin(u * math.pi) * 0.9 - u * 2.2
                    pz = fz - 0.4 - u * 1.5
                else:
                    px = sx + (1 if sx > 0 else -1) * u * 1.5
                    py = sy + math.sin(u * math.pi) * 0.75 - u * 2.1
                    pz = fz - 0.2 - u * 0.9
                scene.sphere((px, py, pz), (0.11, 0.15, 0.11),
                             (170, 228, 255), seg=7, rings=5)
    # lluvia sobre la plaza
    if fx == "lluvia":
        for i in range(55):
            x = -8 + (i * 37 % 160) / 10
            y = 8.5 - ((t * 7 + i * 0.83) % 8.5)
            z = 1 + (i * 53 % 150) / 10
            scene.box((x, y, z), (0.045, 0.55, 0.045),
                      (190, 230, 255), flat=True, bias=-0.45)
    # arcoíris al fondo
    if fx == "arcoiris":
        cols = [(245, 90, 80), (255, 170, 60), (255, 225, 90),
                (110, 220, 130), (90, 170, 250), (180, 130, 250)]
        for k, c in enumerate(cols):
            r = 13.5 - k * 0.7
            for i in range(17):
                a = math.pi * (0.06 + 0.88 * i / 16)
                scene.box((math.cos(a) * r, math.sin(a) * r * 0.78,
                           20.5), (1.7, 0.65, 0.2), c, flat=True,
                          bias=5.0)
    # paraguas compartido sobre los dos niños (centro, z=6.3)
    if fx == "paraguas":
        scene.cylinder((0, 3.1, 6.3), 0.05, 2.6, (90, 70, 60), seg=8)
        for i in range(10):
            a = i / 10 * 2 * math.pi
            c = (245, 90, 110) if i % 2 else (255, 240, 245)
            scene.add_face([(0, 4.55, 6.3),
                            (math.cos(a) * 1.9, 3.95,
                             6.3 + math.sin(a) * 1.9),
                            (math.cos(a + 0.63) * 1.9, 3.95,
                             6.3 + math.sin(a + 0.63) * 1.9)],
                           c, bias=-0.2)
        scene.sphere((0, 4.68, 6.3), (0.14, 0.14, 0.14),
                     (255, 205, 70), seg=8, rings=6)
    # nubes de bloques
    for i, (x, y, z) in enumerate([(-8, 11, 20), (7, 12.5, 24),
                                   (-3, 12, 28)]):
        cx = x + ((t * 0.3 + i * 6) % 22) - 11
        for dx, dy, s in [(0, 0, 2.8), (1.8, -0.3, 2.0),
                          (-1.8, -0.35, 1.9)]:
            scene.box((cx + dx, y + dy, z), (s, s * 0.42, s * 0.7),
                      (255, 255, 255), flat=True, bias=6.0)

SET_BUILDERS = {
    "calle": lambda scene, t, snow=False: build_town(scene, t, snow=snow),
    "plaza": lambda scene, t, snow=False: build_town(scene, t, snow=snow),
    "plaza_fuente": lambda scene, t, snow=False, fx="": build_plaza_fuente(scene, t, fx=fx),
    "escuela": lambda scene, t, snow=False: build_school_hall(scene, t),
    "salon": lambda scene, t, snow=False: build_classroom(scene, t),
    "autobus": lambda scene, t, snow=False: build_bus_exterior(scene, t),
    "bus_interior": lambda scene, t, snow=False: build_bus_interior(scene, t),
    "mercado": lambda scene, t, snow=False: build_market(scene, t),
    "calle_colores": lambda scene, t, snow=False: build_colorful_street(scene, t),
    "cocina": lambda scene, t, snow=False: build_kitchen(scene, t),
    "interior": lambda scene, t, snow=False: build_interior(scene, t),
    "bosque": lambda scene, t, snow=False: (build_town(scene, t, snow=snow),
                                            build_forest(scene, z=18.0)),
}


def build_set(scene: Scene, t: float, name: str = "calle",
              snow: bool = False, fx: str = ""):
    """Construye el escenario que pide el guion (campo set, v13)."""
    builder = SET_BUILDERS.get(name or "calle", SET_BUILDERS["calle"])
    try:
        builder(scene, t, snow=snow, fx=fx)
    except TypeError:
        builder(scene, t, snow=snow)
