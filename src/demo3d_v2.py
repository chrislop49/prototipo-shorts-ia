#!/usr/bin/env python3
"""Demo v2.1 del robot 3D (v2 pulida: piso y fluidez): el chico alto, el monstruo y el héroe del pueblo.

Historia larga pedida por Christian: más personajes, más contexto y un
desenlace donde aparece un monstruo, Mateo lucha con él, muere salvando
al pueblo y todos aprenden que el chico alto no era malo.

Voces: archivos en output/3d-v2/audio/NN.mp3 (una línea por archivo).
Si faltan, el video sale solo con música y subtítulos.
"""
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from block3d import (FPS, Camera, Character, Monster, Scene, build_forest,
                     build_town, clamp, draw_caption, draw_character,
                     draw_flowers, draw_monster, draw_statue, lerp, render,
                     smooth, vlerp)

ROOT = Path(__file__).resolve().parent.parent
# v2.1: mismo video pulido (piso corregido + narración más fluida).
# Sale en su propia carpeta para no sobrescribir la v2 ya entregada;
# las voces se reutilizan tal cual de la v2.
OUT = ROOT / "output" / "3d-v21"
AUDIO = ROOT / "output" / "3d-v2" / "audio"
OUT.mkdir(parents=True, exist_ok=True)

# (texto, pausa extra tras la voz en segundos, ambiente del cielo)
# v2.1: pausas cortas y naturales (~0.3-0.45 s; con el VOICE_LEAD de la
# escena siguiente el silencio entre líneas queda en ~0.55-0.7 s) y un
# poco más de aire solo en los momentos emotivos. Antes sumaban 18.9 s
# de silencios en 71 s y la narración se sentía cortada.
SHOTS = [
    ("En este pueblo vivía Mateo, el chico más alto de todos.", 0.40, "day"),
    ("Pero la gente le tenía miedo, solo por ser diferente.", 0.35, "day"),
    ("¡Cuidado! ¡Ahí viene el gigante!", 0.30, "day"),
    ("Mateo no es malo. Él siempre ayuda a todos.", 0.40, "day"),
    ("Una noche, un rugido terrible salió del bosque.", 0.60, "storm"),
    ("¡Un monstruo! ¡Todos a sus casas!", 0.30, "storm"),
    ("El monstruo bajó al pueblo, buscando a los niños.", 0.35, "storm"),
    ("¡Detrás de mí! Yo los protejo.", 0.30, "storm"),
    ("Mateo luchó con todas sus fuerzas para detenerlo.", 0.40, "storm"),
    ("Empujó y empujó, hasta que el monstruo cayó y huyó al bosque.", 0.50, "dusk"),
    ("¡Mateo! ¡Despierta, por favor!", 0.75, "dusk"),
    ("Mateo había dado su vida para salvar al pueblo.", 0.85, "dusk"),
    ("Nos equivocamos. Mateo nunca fue malo... fue nuestro héroe.", 0.65, "sunset"),
    ("Y desde ese día, su estatua cuida el pueblo para siempre.", 0.75, "sunset"),
    ("¿Tú juzgarías a alguien solo por cómo se ve?", 1.10, "sunset"),
]
VOICE_LEAD = 0.25  # la voz entra un poquito después del corte
# Quién dice cada línea en voz alta (las demás son del narrador): a ese
# personaje se le mueve la boca mientras suena su voz.
SPEAKERS = {2: "pedro", 3: "luna", 5: "rosa", 7: "mateo",
            10: "luna", 12: "pedro"}


def voice_duration(i):
    f = AUDIO / f"{i + 1:02d}.mp3"
    if not f.exists():
        return 3.2
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(f)], capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 3.2


VOICES = [voice_duration(i) for i in range(len(SHOTS))]
DURATIONS = [VOICE_LEAD + v + pad for v, (_, pad, _) in zip(VOICES, SHOTS)]
STARTS = np.cumsum([0] + DURATIONS[:-1]).tolist()
TOTAL = sum(DURATIONS)


def shot_at(t):
    acc = 0.0
    for i, d in enumerate(DURATIONS):
        if t < acc + d:
            return i, (t - acc) / d, t - acc
        acc += d
    return len(DURATIONS) - 1, 1.0, DURATIONS[-1]


# ------------------------------------------------------------------- reparto
def cast():
    return {
        "mateo": Character(height=3.55, shirt=(58, 168, 116),
                           pants=(66, 92, 156), cap=(232, 92, 80)),
        "luna": Character(height=1.95, shirt=(248, 196, 64),
                          pants=(232, 110, 150), cap=None, hat="hair",
                          hair=(52, 36, 28)),
        "pedro": Character(height=2.85, shirt=(150, 105, 70),
                           pants=(95, 80, 70), cap=(215, 185, 120),
                           hat="wide", beard=(225, 225, 225),
                           hair=(225, 225, 225), skin=(232, 178, 138)),
        "rosa": Character(height=2.7, shirt=(150, 90, 180),
                          pants=(120, 70, 150), cap=None, hat="bun",
                          hair=(40, 30, 26), skirt=(150, 90, 180),
                          apron=(245, 242, 235), skin=(240, 186, 145)),
        "tomas": Character(height=1.75, shirt=(70, 130, 235),
                           pants=(80, 80, 95), cap=(50, 90, 200)),
        "sofia": Character(height=1.6, shirt=(245, 130, 170),
                           pants=(245, 130, 170), cap=None, hat="hair",
                           hair=(90, 55, 35), skirt=(245, 130, 170)),
        "luis": Character(height=2.8, shirt=(240, 140, 60),
                          pants=(70, 70, 80), cap=None, hat="none",
                          beard=(45, 35, 30), apron=(90, 130, 90),
                          skin=(222, 165, 125)),
    }


def place(ch, x, z, yaw=math.pi, **kw):
    ch.pos = (x, 0, z)
    ch.yaw = yaw
    for k, v in kw.items():
        setattr(ch, k, v)
    return ch


def crowd_backs(c, z=6.5, sad=False):
    """El pueblo de espaldas a la cámara, mirando hacia el bosque."""
    place(c["pedro"], -2.2, z, yaw=0.1, lean=0.18 if sad else 0)
    place(c["rosa"], 1.9, z + 0.4, yaw=-0.1, lean=0.18 if sad else 0)
    place(c["tomas"], 1.0, z - 0.3, yaw=0.05)
    place(c["sofia"], 2.9, z - 0.2, yaw=-0.05)
    place(c["luis"], -3.4, z + 0.8, yaw=0.15, lean=0.18 if sad else 0)
    place(c["luna"], -0.9, z - 0.5, yaw=0)
    return [c[k] for k in ("pedro", "rosa", "tomas", "sofia", "luis", "luna")]


def frame(t):
    shot, p, local = shot_at(t)
    text, _, mood = SHOTS[shot]
    scene = Scene()
    build_town(scene, t)
    build_forest(scene, z=25.0)
    c = cast()
    people = []
    monster = None
    extra = lambda: None  # noqa: E731 - props que van tras los personajes

    if shot == 0:
        z = lerp(11.5, 6.0, smooth(p))
        place(c["mateo"], 0.2, z, yaw=math.pi, walk=t * 5.0, smile=0.7)
        place(c["pedro"], -2.7, 6.6, yaw=math.pi - 0.7)
        place(c["rosa"], 2.8, 7.2, yaw=math.pi + 0.7)
        place(c["tomas"], 2.6, 5.8, yaw=math.pi + 0.5)
        place(c["luis"], -3.5, 9.2, yaw=math.pi - 0.6)
        place(c["luna"], -2.2, 5.4, yaw=math.pi - 0.4, smile=1)
        people = list(c.values())
        people.remove(c["sofia"])
        cam = Camera(vlerp((2.2, 2.4, -1.2), (1.7, 2.1, 0.6), smooth(p)),
                     (0, 2.0, z))
    elif shot == 1:
        # Mateo pasa y todos se apartan, cuchichean, le dan la espalda
        z = lerp(8.5, 5.6, smooth(p))
        place(c["mateo"], 0, z, yaw=math.pi, walk=t * 4.4, smile=0.15,
              head_tilt=0.25)
        back = smooth(clamp(p * 1.8))
        place(c["pedro"], lerp(-2.2, -3.4, back), 6.8,
              yaw=lerp(math.pi - 0.6, math.pi - 1.9, back),
              arm_r=1.25, arm_r_side=0.25, smile=-0.4)
        place(c["rosa"], lerp(2.3, 3.5, back), 7.2,
              yaw=lerp(math.pi + 0.6, math.pi + 1.8, back),
              arm_l=1.25, arm_l_side=0.25, smile=-0.4)
        place(c["tomas"], lerp(1.7, 2.9, back), 6.2, yaw=math.pi + 1.4,
              smile=-0.6)
        place(c["sofia"], lerp(-1.7, -2.9, back), 6.0, yaw=math.pi - 1.5,
              smile=-0.6)
        place(c["luis"], -3.8, 7.8, yaw=math.pi - 2.2, smile=-0.3)
        place(c["luna"], 2.1, 4.6, yaw=math.pi + 0.35, smile=0.2)
        people = list(c.values())
        cam = Camera(vlerp((-2.5, 3.1, -2.6), (-2.2, 2.8, -1.4), smooth(p)),
                     (0.2, 1.9, 5.8))
    elif shot == 2:
        place(c["pedro"], -1.35, 4.2, yaw=math.pi - 0.35, smile=-0.7,
              arm_r=lerp(0, 1.55, smooth(clamp(p * 2.5))), arm_r_side=0.15)
        place(c["mateo"], 0.7, 8.6, yaw=math.pi, smile=0.1,
              arm_r=2.7 + math.sin(t * 7) * 0.25, arm_r_side=0.55)
        place(c["rosa"], 2.5, 4.4, yaw=math.pi + 0.4, smile=-0.7,
              arm_l=0.9, arm_r=0.9, arm_l_side=0.7, arm_r_side=0.7)
        place(c["tomas"], 2.0, 5.1, yaw=math.pi + 0.3, smile=-0.8,
              bounce=abs(math.sin(t * 10)) * 0.07)
        place(c["sofia"], 3.05, 5.2, yaw=math.pi + 0.5, smile=-0.8,
              bounce=abs(math.sin(t * 11 + 1)) * 0.07)
        place(c["luna"], -3.2, 4.6, yaw=math.pi - 0.5, smile=0)
        people = [c[k] for k in ("mateo", "rosa", "tomas", "sofia",
                                  "luna", "pedro")]
        cam = Camera(vlerp((2.6, 3.2, -2.8), (2.3, 3.0, -1.8), smooth(p)),
                     (-0.3, 1.8, 5.6))
    elif shot == 3:
        place(c["mateo"], 0.6, 6.2, yaw=math.pi + 0.45, smile=1,
              lean=0.16, arm_r=1.15, arm_r_side=0.3)
        x = lerp(-4.4, -1.15, smooth(clamp(p * 1.7)))
        place(c["luna"], x, 5.2, yaw=math.pi / 2 + 0.55, smile=1,
              walk=t * 9 if p < 0.55 else 0,
              bounce=abs(math.sin(t * 7)) * 0.13 if p >= 0.55 else 0,
              arm_r=lerp(0, 1.9, smooth(clamp((p - 0.5) / 0.3))),
              arm_r_side=0.2)
        place(c["pedro"], -3.5, 8.2, yaw=math.pi - 0.7, smile=0.1,
              head_tilt=0.4)
        place(c["rosa"], 3.5, 8.0, yaw=math.pi + 0.7, smile=0.2,
              head_tilt=-0.4)
        place(c["tomas"], 2.8, 7.2, yaw=math.pi + 0.5, smile=0.4)
        place(c["sofia"], -2.8, 7.4, yaw=math.pi - 0.5, smile=0.4)
        people = [c[k] for k in ("pedro", "rosa", "tomas", "sofia",
                                  "mateo", "luna")]
        flower = (-0.15, 2.15 + math.sin(t * 3) * 0.05, 5.55)
        extra = lambda: draw_flowers(scene, flower, n=5, spread=0.28, seed=11)  # noqa: E731
        cam = Camera(vlerp((-2.4, 2.7, -0.6), (-2.0, 2.5, 0.4), smooth(p)),
                     (0.2, 2.0, 6.0))
    elif shot == 4:
        people = crowd_backs(c, z=6.2)
        for ch in people:
            ch.bounce = abs(math.sin(t * 9 + ch.pos[0])) * 0.05 * p
            ch.smile = -0.8
        mz = lerp(24.5, 18.5, smooth(p))
        monster = Monster(pos=(0.4, 0, mz), yaw=math.pi, walk=t * 3.4,
                          roar=smooth(clamp((p - 0.35) / 0.3)))
        cam = Camera(vlerp((0.5, 3.4, -2.2), (0.3, 3.0, -0.6), smooth(p)),
                     (0.2, 2.6, 14))
    elif shot == 5:
        place(c["rosa"], 0.4, 4.6, yaw=math.pi, smile=-1,
              arm_l=2.8 + math.sin(t * 10) * 0.3, arm_r=2.8 - math.sin(t * 10) * 0.3,
              arm_l_side=0.7, arm_r_side=0.7,
              bounce=abs(math.sin(t * 9)) * 0.12)
        run = smooth(p)
        place(c["pedro"], lerp(-2.0, -4.3, run), lerp(6.5, 3.2, run),
              yaw=math.pi - 0.5, walk=t * 9, smile=-0.9)
        place(c["luis"], lerp(3.2, 4.5, run), lerp(7.5, 4.0, run),
              yaw=math.pi + 0.4, walk=t * 9.5, smile=-0.9)
        place(c["tomas"], lerp(1.6, 3.4, run), lerp(6.0, 3.4, run),
              yaw=math.pi + 0.3, walk=t * 11, smile=-1)
        place(c["sofia"], lerp(-1.2, -3.2, run), lerp(6.2, 3.6, run),
              yaw=math.pi - 0.3, walk=t * 11.5, smile=-1)
        place(c["luna"], lerp(-2.8, -4.0, run), lerp(5.6, 4.4, run),
              yaw=math.pi - 0.4, walk=t * 10, smile=-0.9)
        people = [c[k] for k in ("pedro", "luis", "tomas", "sofia",
                                  "luna", "rosa")]
        monster = Monster(pos=(0.2, 0, lerp(17.5, 14.5, smooth(p))),
                          yaw=math.pi, walk=t * 3.8, roar=0.7)
        cam = Camera((0.2, 2.6, -1.4), (0.1, 2.2, 7))
    elif shot == 6:
        monster = Monster(pos=(-0.5, 0, lerp(14.0, 10.6, smooth(p))),
                          yaw=math.pi + 0.12, walk=t * 4.0, roar=0.55,
                          lean=0.14)
        place(c["rosa"], 2.3, 5.6, yaw=math.pi + 0.55, smile=-1,
              arm_l=1.0, arm_r=1.0, arm_l_side=0.95, arm_r_side=0.95)
        place(c["tomas"], 1.75, 4.9, yaw=math.pi + 0.4, smile=-1,
              bounce=abs(math.sin(t * 12)) * 0.06, lean=0.15)
        place(c["sofia"], 2.95, 4.8, yaw=math.pi + 0.65, smile=-1,
              bounce=abs(math.sin(t * 13 + 2)) * 0.06, lean=0.15)
        place(c["pedro"], -3.6, 5.2, yaw=math.pi - 0.8, smile=-0.9,
              fall=0.55 * smooth(clamp(p * 1.6)), fall_back=True)
        place(c["luna"], -2.7, 4.3, yaw=math.pi - 0.5, smile=-0.9,
              arm_l=2.6, arm_r=2.6, arm_l_side=0.6, arm_r_side=0.6)
        people = [c[k] for k in ("pedro", "luna", "rosa", "tomas", "sofia")]
        cam = Camera(vlerp((-4.2, 2.9, 0.4), (-3.7, 2.7, 1.2), smooth(p)),
                     (0.4, 2.4, 8.2))
    elif shot == 7:
        x = lerp(-5.2, 0.1, smooth(clamp(p * 1.9)))
        shield = smooth(clamp((p - 0.45) / 0.3))
        place(c["mateo"], x, 7.4, yaw=lerp(math.pi / 2, 0.05, shield),
              walk=t * 10 if p < 0.5 else 0, smile=-0.3, lean=0.1 * shield,
              arm_l=lerp(0, 1.35, shield), arm_r=lerp(0, 1.35, shield),
              arm_l_side=lerp(0.12, 1.25, shield),
              arm_r_side=lerp(0.12, 1.25, shield))
        monster = Monster(pos=(0.15, 0, lerp(11.2, 10.4, smooth(p))),
                          yaw=math.pi, walk=t * 3.2, roar=0.8, lean=0.12)
        place(c["rosa"], 3.1, 5.6, yaw=0.5, smile=-0.8)
        place(c["tomas"], 2.6, 4.9, yaw=0.4, smile=-0.8)
        place(c["sofia"], 3.6, 4.9, yaw=0.6, smile=-0.8)
        place(c["luna"], -2.9, 5.2, yaw=-0.4, smile=-0.6)
        place(c["pedro"], -3.6, 5.2, yaw=math.pi - 0.8, smile=-0.7, fall=0.55)
        people = [c[k] for k in ("pedro", "luna", "rosa", "tomas",
                                  "sofia", "mateo")]
        cam = Camera(vlerp((2.7, 3.2, -1.8), (2.4, 3.0, -0.8), smooth(p)),
                     (0.0, 2.5, 8.6))
    elif shot == 8:
        # lucha de empujones, vista de lado
        push = math.sin(t * 2.6)
        mx = -0.9 + push * 0.35
        place(c["mateo"], mx, 8.2, yaw=math.pi / 2, smile=-0.6,
              lean=0.34 + push * 0.10, walk=t * 7,
              arm_l=1.55, arm_r=1.55, arm_l_side=0.35, arm_r_side=0.35)
        monster = Monster(pos=(1.35 - push * 0.30, 0, 8.2), yaw=-math.pi / 2,
                          walk=t * 5, roar=0.65, lean=0.22 - push * 0.12,
                          arm_l=1.5, arm_r=1.5)
        place(c["luna"], -3.4, 5.6, yaw=math.pi / 2 + 0.4, smile=-0.8,
              arm_l=2.5, arm_r=2.5, arm_l_side=0.5, arm_r_side=0.5,
              bounce=abs(math.sin(t * 8)) * 0.09)
        place(c["rosa"], 3.6, 5.8, yaw=-math.pi / 2 - 0.3, smile=-0.8)
        place(c["tomas"], 2.9, 5.0, yaw=-math.pi / 2, smile=-0.8)
        place(c["sofia"], 4.2, 5.0, yaw=-math.pi / 2 - 0.4, smile=-0.8)
        people = [c[k] for k in ("luna", "rosa", "tomas", "sofia", "mateo")]

        def stars():
            for i in range(6):
                a = t * 6 + i * 1.05
                scene.box((0.25 + math.cos(a) * 0.55,
                           3.1 + math.sin(a) * 0.55, 8.2),
                          (0.16, 0.16, 0.16), (255, 220, 90))
        extra = stars
        cam = Camera(vlerp((-2.6, 3.5, 0.2), (-2.4, 3.3, 1.0), smooth(p)),
                     (0.4, 2.6, 8.6))
    elif shot == 9:
        fall = smooth(clamp((p - 0.12) / 0.30))
        flee = smooth(clamp((p - 0.55) / 0.45))
        if flee <= 0:
            monster = Monster(pos=(lerp(1.2, 2.1, fall), 0, 8.2),
                              yaw=-math.pi / 2, roar=0.4 * (1 - fall),
                              fall=fall, arm_l=1.2, arm_r=1.2)
        else:
            monster = Monster(pos=(lerp(2.1, 0.6, flee), 0,
                                   lerp(8.2, 21.0, flee)),
                              yaw=0, walk=t * 8, roar=0.15)
        stagger = smooth(clamp((p - 0.45) / 0.4))
        place(c["mateo"], lerp(-1.1, -0.7, fall), 8.2, yaw=math.pi / 2,
              smile=-0.7, lean=lerp(0.4, -0.12, stagger),
              arm_l=lerp(1.55, 0.15, stagger), arm_r=lerp(1.55, 0.15, stagger),
              arm_l_side=0.3, arm_r_side=0.3, head_tilt=0.4 * stagger)
        place(c["luna"], -3.3, 5.8, yaw=math.pi / 2 + 0.4, smile=-0.4,
              arm_l=2.7, arm_r=2.7, arm_l_side=0.5, arm_r_side=0.5,
              bounce=abs(math.sin(t * 8)) * 0.10 * (1 - stagger))
        place(c["rosa"], 3.6, 6.0, yaw=-math.pi / 2 - 0.3, smile=-0.2)
        place(c["tomas"], 2.9, 5.2, yaw=-math.pi / 2, smile=0.1)
        place(c["sofia"], 4.2, 5.2, yaw=-math.pi / 2 - 0.4, smile=0.1)
        people = [c[k] for k in ("luna", "rosa", "tomas", "sofia", "mateo")]
        cam = Camera(vlerp((-2.5, 3.4, 0.8), (-2.2, 3.8, -0.2), smooth(p)),
                     (0.5, 2.5, 9.0))
    elif shot == 10:
        collapse = smooth(clamp((p - 0.08) / 0.45))
        place(c["mateo"], -0.4, 7.6, yaw=math.pi - 0.25, smile=0,
              fall=collapse, fall_back=True, eyes_closed=collapse > 0.7,
              arm_l=0.5, arm_r=0.5, arm_l_side=0.55, arm_r_side=0.55)
        x = lerp(-4.6, -1.9, smooth(clamp(p * 1.8)))
        kneel = smooth(clamp((p - 0.5) / 0.3))
        place(c["luna"], x, 6.3, yaw=math.pi / 2 + 0.5, smile=-1,
              walk=t * 10 if p < 0.5 else 0, bounce=-0.42 * kneel,
              lean=0.35 * kneel, arm_r=lerp(0, 1.3, kneel), arm_r_side=0.2)
        place(c["rosa"], 2.9, 6.4, yaw=math.pi + 0.6, smile=-0.9,
              arm_l=1.1, arm_r=1.1, arm_l_side=0.4, arm_r_side=0.4)
        place(c["tomas"], 2.2, 5.6, yaw=math.pi + 0.4, smile=-0.9)
        place(c["sofia"], 3.6, 5.6, yaw=math.pi + 0.7, smile=-0.9)
        place(c["pedro"], -3.4, 6.8, yaw=math.pi - 0.7, smile=-0.9, lean=0.2)
        people = [c[k] for k in ("pedro", "rosa", "tomas", "sofia",
                                  "mateo", "luna")]
        cam = Camera(vlerp((-3.5, 2.9, 1.8), (-3.0, 2.6, 2.8), smooth(p)),
                     (-0.5, 1.3, 7.2))
    elif shot == 11:
        place(c["mateo"], 0, 7.8, yaw=math.pi - 0.2, smile=0.2, fall=1,
              eyes_closed=True, arm_l=0.5, arm_r=0.5,
              arm_l_side=0.55, arm_r_side=0.55)
        ring = [("luna", -1.8, 6.2, 0.9), ("pedro", -2.7, 7.6, 1.2),
                ("rosa", 2.4, 6.6, -0.9), ("tomas", 1.6, 5.7, -0.7),
                ("sofia", 3.2, 5.8, -1.0), ("luis", -3.5, 6.4, 1.0)]
        for name, x, z, yaw in ring:
            place(c[name], x, z, yaw=math.pi + yaw * 0.55, smile=-0.9,
                  lean=0.30, head_tilt=0.25)
        c["luna"].bounce = -0.42
        c["luna"].lean = 0.4
        people = [c[k] for k in ("luis", "pedro", "rosa", "tomas",
                                  "sofia", "mateo", "luna")]
        extra = lambda: draw_flowers(scene, (0.3, 0, 6.1), n=16, spread=1.5, seed=5)  # noqa: E731
        cam = Camera(vlerp((3.4, 3.8, 0.6), (2.9, 3.5, 1.8), smooth(p)),
                     (0, 1.0, 7.4))
    elif shot == 12:
        place(c["pedro"], -2.1, 5.6, yaw=math.pi - 0.3, smile=-0.8,
              lean=0.14, arm_r=1.05, arm_r_side=0.15, head_tilt=0.2)
        place(c["mateo"], 0.7, 8.2, yaw=math.pi - 0.2, smile=0.2, fall=1,
              eyes_closed=True, arm_l=0.5, arm_r=0.5,
              arm_l_side=0.55, arm_r_side=0.55)
        place(c["luna"], -0.6, 6.6, yaw=math.pi + 0.5, smile=-0.9,
              bounce=-0.42, lean=0.4)
        place(c["rosa"], 2.7, 6.8, yaw=math.pi + 0.7, smile=-0.9, lean=0.28)
        place(c["tomas"], 2.0, 5.9, yaw=math.pi + 0.5, smile=-0.9, lean=0.25)
        place(c["sofia"], 3.4, 6.0, yaw=math.pi + 0.8, smile=-0.9, lean=0.25)
        place(c["luis"], -3.3, 6.6, yaw=math.pi - 0.8, smile=-0.9, lean=0.28)
        people = list(c.values())
        extra = lambda: draw_flowers(scene, (0.9, 0, 6.5), n=18, spread=1.6, seed=9)  # noqa: E731
        cam = Camera(vlerp((-2.3, 3.0, -0.8), (-2.0, 2.8, 0.4), smooth(p)),
                     (0.3, 1.5, 7.0))
    elif shot == 13:
        place(c["luna"], -1.7, 5.4, yaw=math.pi - 0.4, smile=0.5,
              bounce=-0.3, lean=0.3, arm_r=1.2, arm_r_side=0.2)
        place(c["pedro"], -3.1, 6.4, yaw=math.pi - 0.7, smile=0.3, lean=0.15)
        place(c["rosa"], 2.6, 6.2, yaw=math.pi + 0.6, smile=0.4, lean=0.15)
        place(c["tomas"], 1.8, 5.3, yaw=math.pi + 0.4, smile=0.5)
        place(c["sofia"], 3.4, 5.4, yaw=math.pi + 0.7, smile=0.5)
        place(c["luis"], -3.9, 7.6, yaw=math.pi - 0.9, smile=0.3)
        people = [c[k] for k in ("luis", "pedro", "rosa", "tomas",
                                  "sofia", "luna")]
        extra = lambda: draw_statue(scene, (0.2, 0, 8.6))  # noqa: E731
        cam = Camera(vlerp((3.4, 2.6, 0.2), (2.9, 3.4, -0.8), smooth(p)),
                     (0.1, 2.4, 7.6))
    else:
        place(c["luna"], -1.6, 5.2, yaw=math.pi - 0.3, smile=0.9,
              arm_r=2.9 + math.sin(t * 8) * 0.3, arm_r_side=0.55,
              bounce=abs(math.sin(t * 7)) * 0.10)
        place(c["pedro"], -3.0, 6.2, yaw=math.pi - 0.6, smile=0.6)
        place(c["rosa"], 2.5, 6.0, yaw=math.pi + 0.55, smile=0.7)
        place(c["tomas"], 1.7, 5.1, yaw=math.pi + 0.35, smile=0.8,
              bounce=abs(math.sin(t * 9)) * 0.12)
        place(c["sofia"], 3.3, 5.2, yaw=math.pi + 0.65, smile=0.8,
              bounce=abs(math.sin(t * 9.5 + 1)) * 0.12)
        place(c["luis"], -3.8, 7.4, yaw=math.pi - 0.85, smile=0.6)
        people = [c[k] for k in ("luis", "pedro", "rosa", "tomas",
                                  "sofia", "luna")]
        extra = lambda: draw_statue(scene, (0.2, 0, 8.6))  # noqa: E731
        cam = Camera(vlerp((2.9, 3.4, -0.8), (3.8, 6.2, -4.2), smooth(p)),
                     (0.1, 2.2, 7.8))

    # boca del que habla: se abre y cierra mientras suena su voz
    speaker = SPEAKERS.get(shot)
    if speaker and VOICE_LEAD <= local <= VOICE_LEAD + VOICES[shot]:
        c[speaker].talk = clamp(
            0.55 + 0.45 * math.sin(t * 17.0) * math.sin(t * 6.3 + 1.0))
    for ch in people:
        draw_character(scene, ch)
    if monster:
        draw_monster(scene, monster)
    extra()
    img = render(scene, cam, mood=mood)
    cap_p = clamp((local - VOICE_LEAD) / max(VOICES[shot], 0.1))
    return draw_caption(img, text, cap_p)


# --------------------------------------------------------------------- música
def build_music(path):
    sr = 44100
    n = int(TOTAL * sr)
    t = np.arange(n) / sr
    audio = np.zeros(n)

    def chord(freqs, start, dur, vol, decay=2.2):
        i0, i1 = int(start * sr), min(n, int((start + dur) * sr))
        if i0 >= n:
            return
        tt = np.arange(i1 - i0) / sr
        env = np.exp(-tt * decay) * np.minimum(1, tt * 30)
        sig = sum(np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt)
                  for f in freqs) / len(freqs)
        audio[i0:i1] += vol * env * sig

    def section(shot_from, shot_to, progression, beat, vol, decay=2.2):
        start, end = STARTS[shot_from], STARTS[shot_to] + DURATIONS[shot_to]
        k = 0
        tt = start
        while tt < end:
            chord(progression[k % len(progression)], tt, beat * 1.9, vol, decay)
            tt += beat
            k += 1

    C = [261.6, 329.6, 392.0]
    Am = [220.0, 261.6, 329.6]
    F = [174.6, 220.0, 261.6]
    G = [196.0, 246.9, 293.7]
    Dm = [146.8, 174.6, 220.0]
    section(0, 3, [C, Am, F, G], beat=1.15, vol=0.16)          # pueblo tranquilo
    section(4, 9, [Dm, Dm, [155.6, 185.0, 233.1], Dm], beat=0.62,
            vol=0.20, decay=3.5)                              # tensión
    section(10, 12, [Am, F, C, G], beat=1.7, vol=0.17, decay=1.4)  # triste
    section(13, 14, [C, G, Am, F], beat=1.3, vol=0.17, decay=1.6)  # esperanza

    # rugido del monstruo al aparecer y al enfrentar a Mateo
    rng = np.random.default_rng(7)
    for start, dur, vol in [(STARTS[4] + 1.1, 1.7, 0.30),
                            (STARTS[7] + 0.4, 1.1, 0.20)]:
        i0 = int(start * sr)
        tt = np.arange(int(dur * sr)) / sr
        freq = 95 - 42 * (tt / dur)
        phase = np.cumsum(2 * np.pi * freq / sr)
        sig = (np.sin(phase) + 0.6 * np.sin(2 * phase)
               + 0.35 * rng.standard_normal(len(tt)))
        env = np.sin(np.pi * tt / dur) ** 1.5
        audio[i0:i0 + len(tt)] += vol * env * sig
    # golpe sordo cuando el monstruo cae y cuando Mateo se desploma
    for start in [STARTS[9] + DURATIONS[9] * 0.38,
                  STARTS[10] + DURATIONS[10] * 0.45]:
        i0 = int(start * sr)
        tt = np.arange(int(0.5 * sr)) / sr
        sig = np.sin(2 * np.pi * 58 * tt) * np.exp(-tt * 9)
        audio[i0:i0 + len(tt)] += 0.35 * sig

    audio = np.clip(audio, -0.95, 0.95)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())


def main():
    frames = int(TOTAL * FPS)
    silent = OUT / "demo3d-v21-silent.mp4"
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", "720x1280", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
         "-preset", "medium", str(silent)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)
    for i in range(frames):
        proc.stdin.write(frame(i / FPS).tobytes())
        if i % 150 == 0:
            print(f"frame {i}/{frames}", flush=True)
    proc.stdin.close()
    proc.wait()

    music = OUT / "music-v21.wav"
    build_music(music)
    final = OUT / "demo-robot-3d-v21.mp4"
    inputs = ["-i", str(silent), "-i", str(music)]
    filters = ["[1:a]volume=0.55[mus]"]
    labels = ["[mus]"]
    for i in range(len(SHOTS)):
        f = AUDIO / f"{i + 1:02d}.mp3"
        if not f.exists():
            continue
        inputs += ["-i", str(f)]
        idx = len(labels) + 1
        delay = int((STARTS[i] + VOICE_LEAD) * 1000)
        filters.append(f"[{idx}:a]adelay={delay}|{delay},volume=1.15[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels)
                   + f"amix=inputs={len(labels)}:normalize=0,"
                     "alimiter=limit=0.95[aout]")
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
         "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "160k", "-t", f"{TOTAL:.3f}", str(final)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"final: {final}  duración {TOTAL:.1f}s")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for i in range(len(SHOTS)):
            frame(STARTS[i] + DURATIONS[i] * 0.55).save(
                OUT / f"still-{i + 1:02d}.png")
        print("stills ok, total", round(TOTAL, 1), "s")
    else:
        main()
