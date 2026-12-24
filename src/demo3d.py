#!/usr/bin/env python3
"""Demo del robot 3D tipo bloque: el gigante bueno y el globo."""
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from block3d import (FPS, Camera, Character, Scene, build_town, clamp,
                     draw_caption, draw_character, lerp, smooth, vlerp)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "3d"
OUT.mkdir(parents=True, exist_ok=True)

# (duración, texto) — las voces se pegan después con ffmpeg
SHOTS = [
    (3.9, "En este pueblo, todos le temían al gigante bueno."),
    (3.9, "¡Mateo! ¡Mi globo quedó arriba de la tienda!"),
    (3.8, "Tranquila, Luna. Para eso sirven los brazos largos."),
    (3.4, "Y desde ese día, ya nadie le tuvo miedo."),
    (3.3, "¿Tú le hablarías al gigante de tu pueblo?"),
]
TOTAL = sum(d for d, _ in SHOTS)


def shot_at(t):
    acc = 0.0
    for i, (d, text) in enumerate(SHOTS):
        if t < acc + d:
            return i, (t - acc) / d, text
        acc += d
    return len(SHOTS) - 1, 1.0, SHOTS[-1][1]


def frame(t):
    shot, p, text = shot_at(t)
    scene = Scene()
    build_town(scene, t)

    mateo = Character(height=3.55, shirt=(58, 168, 116), pants=(66, 92, 156),
                      cap=(232, 92, 80))
    luna = Character(height=1.95, shirt=(248, 196, 64), pants=(232, 110, 150),
                     cap=None, hair=(52, 36, 28))
    balloon = None  # posición del globo

    if shot == 0:
        # Mateo camina hacia la cámara por la calle
        z = lerp(10.5, 5.2, smooth(p))
        mateo.pos = (0.3, 0, z)
        mateo.walk = t * 5.2
        mateo.yaw = math.pi + math.sin(t * 0.8) * 0.08
        luna.pos = (-4.5, 0, 3.0)
        cam = Camera(vlerp((1.9, 2.2, -0.8), (1.5, 1.95, 1.2), smooth(p)),
                     (0.2, 1.9, z))
        balloon = (4.1, 4.85, 8.2)
    elif shot == 1:
        # Luna corre hacia Mateo, brincando y señalando la tienda
        mateo.pos = (0.3, 0, 5.2)
        mateo.yaw = math.pi - 0.55 * smooth(p)
        mateo.head_tilt = 0.5 * smooth(p)
        x = lerp(-4.6, -1.35, smooth(min(1, p * 1.6)))
        luna.pos = (x, 0, 4.1)
        luna.yaw = math.pi / 2 + 0.5
        luna.walk = t * 9 if p < 0.62 else 0
        luna.bounce = abs(math.sin(t * 7)) * 0.16 if p >= 0.62 else 0
        luna.arm_r = lerp(0, 2.5, smooth(clamp((p - 0.55) / 0.3)))
        luna.arm_r_side = 0.5
        cam = Camera(vlerp((-3.6, 2.5, -0.6), (-3.0, 2.2, 0.6), smooth(p)),
                     (-0.2, 1.8, 4.8))
        balloon = (4.1, 4.85 + math.sin(t * 2.2) * 0.08, 8.2)
    elif shot == 2:
        # Mateo se estira y alcanza el globo del techo
        mateo.pos = (1.15, 0, 6.4)
        mateo.yaw = math.pi / 2 + 0.35
        reach = smooth(clamp((p - 0.15) / 0.45))
        mateo.arm_r = lerp(0, 3.05, reach)
        mateo.arm_r_side = lerp(0.12, 0.05, reach)
        mateo.stretch = reach * (1 - smooth(clamp((p - 0.8) / 0.2)))
        mateo.lean = -0.10 * reach
        luna.pos = (-0.6, 0, 5.0)
        luna.yaw = math.pi / 2 + 0.4
        luna.bounce = abs(math.sin(t * 6)) * 0.10
        luna.arm_l = luna.arm_r = 2.6
        cam = Camera(vlerp((-3.9, 2.7, 1.4), (-3.4, 3.1, 2.4), smooth(p)),
                     (2.3, 2.8, 7.0))
        grab = smooth(clamp((p - 0.62) / 0.3))
        balloon = tuple(vlerp((4.1, 4.85, 8.2), (2.0, 3.6, 6.9), grab))
    elif shot == 3:
        # Mateo le entrega el globo a Luna y saluda a la cámara
        mateo.pos = (0.55, 0, 5.4)
        mateo.yaw = math.pi + 0.25
        mateo.arm_r = lerp(1.5, 2.9, smooth(clamp(p / 0.4)))
        mateo.arm_r_side = 0.55
        if p > 0.4:
            mateo.arm_r = 2.9 + math.sin(t * 9) * 0.35  # saluda
        luna.pos = (-1.15, 0, 4.7)
        luna.yaw = math.pi - 0.3
        luna.bounce = abs(math.sin(t * 8)) * 0.20
        luna.arm_l = 2.7
        cam = Camera(vlerp((-2.9, 2.1, 0.2), (-2.4, 1.9, 1.0), smooth(p)),
                     (-0.1, 1.8, 5.1))
        balloon = (-1.75, 3.05 + math.sin(t * 2.6) * 0.09, 4.7)
    else:
        # Los dos se van caminando; la cámara se eleva
        z = lerp(5.2, 11.5, smooth(p))
        mateo.pos = (0.55, 0, z)
        mateo.yaw = 0.06
        mateo.walk = t * 5.2
        mateo.arm_l = 2.9 + math.sin(t * 8) * 0.3 if p < 0.35 else 0
        luna.pos = (-1.05, 0, z - 0.4)
        luna.yaw = -0.05
        luna.walk = t * 8.5
        cam = Camera(vlerp((2.9, 2.5, -0.8), (3.6, 5.4, -3.6), smooth(p)),
                     (0, 1.7, z))
        balloon = (-1.65, 3.0 + math.sin(t * 2.6) * 0.09, z - 0.4)

    draw_character(scene, luna)
    draw_character(scene, mateo)
    if balloon:
        scene.sphere(balloon, (0.42, 0.5, 0.42), (238, 64, 74))
        scene.box((balloon[0], balloon[1] - 0.55, balloon[2]),
                  (0.12, 0.14, 0.12), (200, 44, 58))
        scene.lines.append(((balloon[0], balloon[1] - 0.6, balloon[2]),
                            (balloon[0] + 0.25, balloon[1] - 1.7, balloon[2]),
                            (60, 60, 70), 3))
    from block3d import render
    img = render(scene, cam)
    return draw_caption(img, text, p)


def main():
    frames = int(TOTAL * FPS)
    silent = OUT / "demo3d-silent.mp4"
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", "720x1280", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
         "-preset", "medium", str(silent)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)
    for i in range(frames):
        proc.stdin.write(frame(i / FPS).tobytes())
        if i % 90 == 0:
            print(f"frame {i}/{frames}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("silent:", silent)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for name, t in [("a", 2.0), ("b", 6.2), ("c", 10.4), ("d", 13.6),
                        ("e", 16.8)]:
            frame(t).save(OUT / f"still-{name}.png")
        print("stills ok")
    else:
        main()
