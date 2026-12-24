#!/usr/bin/env python3
"""Demo "Nene malo": en este pueblo todos dicen NENE MALO.

Historia pedida por Christian tras la v2.1: misma estética triste,
música y voces, pero divertida. En el pueblo nadie dice hola, todos
dicen "nene malo" para todo; un niño nuevo pregunta por qué, don Pedro
cuenta que era lo único que decía el bebé más querido del pueblo antes
de mudarse lejos, y el pueblo lo siguió diciendo para que, si volvía,
supiera que era su casa. Al final vuelve, ya alto: "Volví a casa".

Voces: output/nene-malo/audio/NN.mp3 (una línea por archivo).
Generarlas:  python src/demo_nene_malo.py voices
Revisar fotos: python src/demo_nene_malo.py stills
Video:         python src/demo_nene_malo.py
"""
import math
import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from block3d import (FPS, FONT_PATH, Camera, Character, Scene, build_forest,
                     build_town, clamp, draw_caption, draw_character,
                     draw_flowers, lerp, render, smooth, vlerp)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "nene-malo"
AUDIO = OUT / "audio"
OUT.mkdir(parents=True, exist_ok=True)
AUDIO.mkdir(parents=True, exist_ok=True)

# (texto, pausa tras la voz, cielo, quién habla)
SHOTS = [
    ("En este pueblo nadie dice hola. Todos dicen...", 0.35, "day", "narrador"),
    ("¡Nene malo!", 0.45, "day", "pedro"),
    ("Para comprar pan, para pedir perdón, hasta para enamorarse.",
     0.35, "day", "narrador"),
    ("Nene malo...", 0.55, "day", "luis"),
    ("Un día llegó Nico, un niño nuevo, y no entendía nada.",
     0.35, "day", "narrador"),
    ("¿Por qué todos dicen nene malo?", 0.40, "day", "nico"),
    ("Ay, mijo... todo empezó con un bebé.", 0.45, "dusk", "pedro"),
    ("Era el bebé más querido del pueblo. Solo sabía decir dos palabras.",
     0.40, "dusk", "narrador"),
    ("¡Nene malo! ¡Nene malo!", 0.50, "dusk", "nene"),
    ("Un día su familia se mudó lejos, y el pueblo se quedó muy triste.",
     0.55, "dusk", "narrador"),
    ("Prometimos decirlo siempre, para que si volvía, supiera que era su casa.",
     0.60, "sunset", "pedro"),
    ("Pasaron muchos años... hasta que una tarde, alguien alto llegó caminando.",
     0.50, "sunset", "narrador"),
    ("¿Nene malo?", 0.55, "sunset", "rosa"),
    ("Nene malo... volví a casa.", 0.75, "sunset", "mateo"),
    ("¿En tu pueblo qué frase dicen todos?", 1.10, "sunset", "narrador"),
]
VOICE_LEAD = 0.25
# Voces mexicanas distintas por personaje (tts de Muse)
VOICE_IDS = {
    "narrador": "avocado_v2:vdc_5723_es_mx",   # masculina resonante
    "pedro": "avocado_v2:vdc_13210_es_mx",     # masculina grave, ronca
    "rosa": "avocado_v2:MAI_01_es_mx",         # femenina cálida
    "luis": "avocado_v2:vdc_12430_es_mx",      # masculina amistosa
    "nico": "avocado_v2:vdc_NOID15_es_mx",     # masculina joven, cariñosa
    "nene": "avocado_v2:vdc_11859_es_mx",      # femenina brillante (bebé)
    "mateo": "avocado_v2:MAI_03_es_mx",        # masculina suave
}
# En qué escenas sale el letrero grande ¡NENE MALO!
BIG_TEXT = {1: "¡NENE MALO!", 8: "¡NENE MALO!", 13: "¡NENE MALO!"}


def generate_voices():
    for i, (text, _, _, speaker) in enumerate(SHOTS):
        out = AUDIO / f"{i + 1:02d}.mp3"
        if out.exists():
            print("ya existe", out.name)
            continue
        subprocess.run(
            ["/opt/hatch/bin/tts", "speak", "--voice", VOICE_IDS[speaker],
             "--language", "es", "--output", str(out), "--text-stdin"],
            input=text.encode(), check=True)
        print("voz", out.name, speaker)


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
DURATIONS = [VOICE_LEAD + v + pad for v, (_, pad, _, _) in zip(VOICES, SHOTS)]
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
        "nico": Character(height=1.7, shirt=(40, 180, 175),
                          pants=(90, 70, 140), cap=(250, 160, 40)),
        "nene": Character(height=1.15, shirt=(150, 205, 250),
                          pants=(250, 250, 250), cap=None, hat="hair",
                          hair=(60, 40, 26), skin=(250, 205, 165)),
    }


def place(ch, x, z, yaw=math.pi, **kw):
    ch.pos = (x, 0, z)
    ch.yaw = yaw
    for k, v in kw.items():
        setattr(ch, k, v)
    return ch


def greet(ch, t, speed=8.0):  # no llamarla wave: tapa el módulo wave
    ch.arm_r = 2.85 + math.sin(t * speed) * 0.35
    ch.arm_r_side = 0.55
    return ch


def frame(t):
    shot, p, local = shot_at(t)
    text, _, mood, speaker = SHOTS[shot]
    scene = Scene()
    build_town(scene, t)
    build_forest(scene, z=25.0)
    c = cast()
    people = []
    extra = lambda: None  # noqa: E731

    if shot == 0:
        # mañana en el pueblo: todos caminan y saludan
        place(c["pedro"], -1.9, lerp(9.5, 6.4, smooth(p)), yaw=math.pi - 0.3,
              walk=t * 4.6, smile=1)
        greet(c["pedro"], t)
        place(c["rosa"], 2.0, lerp(10.5, 7.2, smooth(p)), yaw=math.pi + 0.3,
              walk=t * 4.8, smile=1, arm_l=2.85 + math.sin(t * 8 + 2) * 0.35,
              arm_l_side=0.55)
        place(c["luis"], -2.7, 8.2, yaw=math.pi - 0.6, smile=0.9)
        greet(c["luis"], t, 7)
        place(c["luna"], 1.8, lerp(6.0, 4.8, smooth(p)), yaw=math.pi + 0.2,
              walk=t * 7, smile=1,
              bounce=abs(math.sin(t * 7)) * 0.10)
        place(c["tomas"], -1.6, 5.2, yaw=math.pi - 0.2, smile=1,
              bounce=abs(math.sin(t * 9)) * 0.12)
        greet(c["tomas"], t, 10)
        place(c["sofia"], 2.7, 5.8, yaw=math.pi + 0.5, smile=1,
              bounce=abs(math.sin(t * 9.5 + 1)) * 0.12)
        people = [c[k] for k in ("luis", "pedro", "rosa", "sofia",
                                  "tomas", "luna")]
        cam = Camera(vlerp((1.6, 2.5, -2.2), (1.3, 2.2, -0.8), smooth(p)),
                     (-0.2, 1.8, 6.6))
    elif shot == 1:
        # don Pedro saluda a doña Rosa: ¡NENE MALO!
        place(c["pedro"], -1.5, 4.6, yaw=math.pi - 0.45, smile=1,
              bounce=abs(math.sin(t * 6)) * 0.08)
        greet(c["pedro"], t, 9)
        place(c["rosa"], 1.7, 5.0, yaw=math.pi + 0.45, smile=1,
              arm_l=2.85 + math.sin(t * 9 + 1) * 0.35, arm_l_side=0.55,
              bounce=abs(math.sin(t * 6 + 1)) * 0.08)
        place(c["tomas"], 3.2, 6.4, yaw=math.pi + 0.6, smile=0.9)
        greet(c["tomas"], t, 10)
        place(c["luna"], -3.3, 6.2, yaw=math.pi - 0.6, smile=0.9)
        greet(c["luna"], t, 10)
        people = [c[k] for k in ("tomas", "luna", "rosa", "pedro")]
        cam = Camera(vlerp((-2.6, 2.8, -1.2), (-2.3, 2.6, 0.0), smooth(p)),
                     (0.1, 1.9, 5.4))
    elif shot == 2:
        # en la tienda: pan, perdón y enamorarse, todo con la frase
        place(c["luis"], 3.1, 7.4, yaw=math.pi + 0.75, smile=0.9,
              arm_r=1.35, arm_r_side=0.25)
        place(c["rosa"], 1.2, 6.2, yaw=math.pi - 0.55, smile=0.9,
              arm_l=1.2, arm_l_side=0.25,
              bounce=abs(math.sin(t * 5)) * 0.06)
        place(c["pedro"], -2.2, 6.0, yaw=math.pi - 0.35, smile=0.7,
              lean=0.22, head_tilt=0.3, arm_r=1.0, arm_r_side=0.2)
        place(c["luna"], -0.6, 5.0, yaw=math.pi + 0.15, smile=0.8)
        greet(c["luna"], t, 9)
        place(c["sofia"], -3.4, 7.0, yaw=math.pi - 0.7, smile=0.8)
        people = [c[k] for k in ("sofia", "pedro", "luis", "rosa", "luna")]
        extra = lambda: scene.box((2.15, 1.75, 6.85), (0.55, 0.32, 0.4),  # noqa: E731
                                  (238, 190, 120), bias=-0.2)  # el pan
        cam = Camera(vlerp((3.6, 3.0, 0.4), (3.2, 2.8, 1.4), smooth(p)),
                     (0.6, 1.9, 6.8))
    elif shot == 3:
        # Luis enamorado, de rodillas con flores
        place(c["luis"], 0.9, 5.6, yaw=math.pi + 0.35, smile=1,
              bounce=-0.55, lean=0.18, arm_r=1.45, arm_r_side=0.15,
              head_tilt=-0.25)
        place(c["rosa"], -1.3, 5.2, yaw=math.pi - 0.4, smile=1,
              arm_l=1.1, arm_r=1.1, arm_l_side=0.45, arm_r_side=0.45,
              bounce=abs(math.sin(t * 6)) * 0.09, head_tilt=0.3)
        place(c["luna"], -3.2, 6.4, yaw=math.pi - 0.6, smile=0.9)
        place(c["tomas"], 3.3, 6.6, yaw=math.pi + 0.6, smile=0.9,
              bounce=abs(math.sin(t * 9)) * 0.10)
        people = [c[k] for k in ("luna", "tomas", "rosa", "luis")]
        extra = lambda: draw_flowers(scene, (0.15, 1.15, 5.45), n=7,  # noqa: E731
                                     spread=0.32, seed=4)
        cam = Camera(vlerp((2.9, 2.6, -0.6), (2.6, 2.4, 0.4), smooth(p)),
                     (-0.2, 1.7, 5.8))
    elif shot == 4:
        # llega Nico con su mochila, todos lo saludan igual
        z = lerp(12.5, 6.8, smooth(p))
        place(c["nico"], 0.1, z, yaw=math.pi, walk=t * 6.5, smile=0.4,
              head_tilt=0.35)
        place(c["pedro"], -2.8, 6.6, yaw=math.pi - 0.55, smile=1)
        greet(c["pedro"], t)
        place(c["rosa"], 2.9, 7.0, yaw=math.pi + 0.55, smile=1,
              arm_l=2.85 + math.sin(t * 8 + 2) * 0.35, arm_l_side=0.55)
        place(c["luna"], 2.0, 5.4, yaw=math.pi + 0.3, smile=1,
              bounce=abs(math.sin(t * 8)) * 0.11)
        greet(c["luna"], t, 10)
        place(c["luis"], -3.6, 8.4, yaw=math.pi - 0.7, smile=0.9)
        greet(c["luis"], t, 7)
        people = [c[k] for k in ("luis", "pedro", "rosa", "luna", "nico")]
        extra = lambda: scene.box((0.1, 1.05, z + 0.34), (0.52, 0.72, 0.3),  # noqa: E731
                                  (235, 90, 90), bias=-0.15)  # mochila
        cam = Camera(vlerp((2.3, 2.5, -1.4), (1.9, 2.2, 0.0), smooth(p)),
                     (0, 1.7, 7.2))
    elif shot == 5:
        # Nico pregunta; el pueblo se encoge de hombros riendo
        place(c["nico"], 0, 4.9, yaw=math.pi, smile=0.1, head_tilt=0.45,
              arm_l=0.85, arm_r=0.85, arm_l_side=1.0, arm_r_side=1.0,
              bounce=abs(math.sin(t * 5)) * 0.05)
        shrug = 0.75 + math.sin(t * 6) * 0.18
        place(c["pedro"], -2.5, 6.2, yaw=math.pi - 0.5, smile=0.9,
              arm_l=shrug, arm_r=shrug, arm_l_side=1.05, arm_r_side=1.05)
        place(c["rosa"], 2.6, 6.4, yaw=math.pi + 0.5, smile=0.9,
              arm_l=shrug, arm_r=shrug, arm_l_side=1.05, arm_r_side=1.05,
              bounce=abs(math.sin(t * 7)) * 0.07)
        place(c["luna"], 1.7, 5.5, yaw=math.pi + 0.3, smile=1,
              bounce=abs(math.sin(t * 9)) * 0.12)
        place(c["tomas"], -1.8, 5.4, yaw=math.pi - 0.3, smile=1,
              bounce=abs(math.sin(t * 9.5)) * 0.12)
        people = [c[k] for k in ("pedro", "rosa", "tomas", "luna", "nico")]
        cam = Camera(vlerp((-2.4, 2.5, -1.0), (-2.1, 2.3, 0.2), smooth(p)),
                     (0.1, 1.7, 5.8))
    elif shot == 6:
        # don Pedro cuenta la historia; Nico escucha sentado en la banqueta
        place(c["pedro"], -1.4, 5.4, yaw=math.pi - 0.35, smile=0.55,
              lean=0.16, arm_r=1.25 + math.sin(t * 3.2) * 0.22,
              arm_r_side=0.3, head_tilt=0.2)
        place(c["nico"], 1.5, 4.8, yaw=math.pi + 0.4, smile=0.5,
              bounce=-0.38, lean=0.22, head_tilt=-0.3)
        place(c["luna"], 3.1, 5.8, yaw=math.pi + 0.55, smile=0.6,
              bounce=-0.3, lean=0.2)
        place(c["rosa"], -3.2, 6.6, yaw=math.pi - 0.65, smile=0.5, lean=0.12)
        people = [c[k] for k in ("rosa", "luna", "nico", "pedro")]
        cam = Camera(vlerp((2.7, 2.7, -0.8), (2.4, 2.5, 0.4), smooth(p)),
                     (-0.2, 1.8, 5.8))
    elif shot == 7:
        # flashback: el bebé querido en el centro del pueblo
        place(c["nene"], 0, 5.6, yaw=math.pi, smile=1,
              bounce=abs(math.sin(t * 8)) * 0.16,
              arm_l=2.7 + math.sin(t * 9) * 0.3,
              arm_r=2.7 - math.sin(t * 9) * 0.3,
              arm_l_side=0.6, arm_r_side=0.6)
        ring = [("pedro", -2.3, 6.6, -0.55), ("rosa", 2.4, 6.8, 0.55),
                ("luis", -3.5, 7.8, -0.8), ("luna", 1.6, 5.2, 0.35),
                ("tomas", -1.7, 5.1, -0.35), ("sofia", 3.4, 5.8, 0.7)]
        for name, x, z, yaw in ring:
            place(c[name], x, z, yaw=math.pi + yaw, smile=1, lean=0.18,
                  bounce=abs(math.sin(t * 7 + x)) * 0.07)
        greet(c["luna"], t, 10)
        greet(c["tomas"], t, 10)
        people = [c[k] for k in ("luis", "pedro", "rosa", "sofia",
                                  "tomas", "luna", "nene")]
        extra = lambda: draw_flowers(scene, (0, 0, 4.3), n=14, spread=1.5,  # noqa: E731
                                     seed=6)
        cam = Camera(vlerp((-3.0, 3.0, 0.2), (-2.6, 2.7, 1.2), smooth(p)),
                     (0.1, 1.5, 6.2))
    elif shot == 8:
        # el bebé solo dice eso, y todos se ríen
        place(c["nene"], 0, 4.7, yaw=math.pi, smile=1,
              bounce=abs(math.sin(t * 9)) * 0.20,
              arm_l=2.8 + math.sin(t * 10) * 0.35,
              arm_r=2.8 - math.sin(t * 10) * 0.35,
              arm_l_side=0.65, arm_r_side=0.65)
        for name, x, z, yaw in [("pedro", -2.4, 6.2, -0.5),
                                ("rosa", 2.5, 6.4, 0.5),
                                ("luna", 1.8, 5.3, 0.3),
                                ("tomas", -1.9, 5.2, -0.3),
                                ("luis", -3.6, 7.4, -0.75)]:
            place(c[name], x, z, yaw=math.pi + yaw, smile=1,
                  lean=0.24 + math.sin(t * 8 + x) * 0.07,
                  bounce=abs(math.sin(t * 8 + x * 2)) * 0.10,
                  head_tilt=0.3)
        people = [c[k] for k in ("luis", "pedro", "rosa", "tomas",
                                  "luna", "nene")]
        cam = Camera(vlerp((2.5, 2.4, -1.2), (2.2, 2.2, 0.0), smooth(p)),
                     (0, 1.5, 5.6))
    elif shot == 9:
        # la familia se muda: el bebé se aleja con su maletita
        z = lerp(6.4, 13.5, smooth(p))
        place(c["nene"], 0.3, z, yaw=0, walk=t * 7, smile=-0.5,
              head_tilt=0.3)
        place(c["rosa"], -2.6, 5.8, yaw=0.35, smile=-0.9, lean=0.2,
              arm_l=2.6 + math.sin(t * 4) * 0.2, arm_l_side=0.5)
        place(c["pedro"], 2.7, 6.0, yaw=-0.35, smile=-0.9, lean=0.2)
        greet(c["pedro"], t, 4)
        place(c["luna"], -1.5, 5.0, yaw=0.2, smile=-0.9,
              arm_r=2.6 + math.sin(t * 4.5) * 0.2, arm_r_side=0.5)
        place(c["tomas"], 1.7, 5.1, yaw=-0.2, smile=-0.9)
        greet(c["tomas"], t, 4.5)
        place(c["luis"], -3.7, 6.8, yaw=0.5, smile=-0.8, lean=0.18)
        people = [c[k] for k in ("luis", "rosa", "pedro", "tomas",
                                  "luna", "nene")]
        extra = lambda: scene.box((0.95, 0.32, z - 0.15), (0.5, 0.62, 0.28),  # noqa: E731
                                  (150, 100, 70), bias=-0.1)  # maletita
        cam = Camera(vlerp((-2.4, 3.0, -0.6), (-2.1, 3.3, -1.4), smooth(p)),
                     (0.2, 1.7, 8.4))
    elif shot == 10:
        # la promesa, al atardecer
        place(c["pedro"], -1.6, 5.2, yaw=math.pi - 0.35, smile=0.35,
              lean=0.14, arm_r=2.2, arm_r_side=0.35, head_tilt=0.2)
        place(c["nico"], 1.0, 4.9, yaw=math.pi + 0.4, smile=0.6,
              bounce=-0.38, lean=0.2, head_tilt=-0.3)
        place(c["rosa"], 2.7, 6.2, yaw=math.pi + 0.55, smile=0.4, lean=0.16,
              arm_l=1.0, arm_r=1.0, arm_l_side=0.4, arm_r_side=0.4)
        place(c["luna"], -3.2, 6.4, yaw=math.pi - 0.6, smile=0.5, lean=0.14)
        place(c["luis"], 3.7, 7.4, yaw=math.pi + 0.75, smile=0.4, lean=0.14)
        people = [c[k] for k in ("luis", "luna", "rosa", "nico", "pedro")]
        extra = lambda: draw_flowers(scene, (-0.2, 0, 4.0), n=12, spread=1.4,  # noqa: E731
                                     seed=8)
        cam = Camera(vlerp((2.8, 2.8, -0.6), (2.5, 2.6, 0.6), smooth(p)),
                     (-0.2, 1.8, 5.8))
    elif shot == 11:
        # años después: alguien alto llega caminando desde lejos
        z = lerp(17.5, 10.5, smooth(p))
        place(c["mateo"], 0.2, z, yaw=math.pi, walk=t * 4.6, smile=0.35,
              head_tilt=0.2)
        place(c["pedro"], -2.7, 6.4, yaw=0.4, smile=0.2, lean=0.15)
        place(c["rosa"], 2.8, 6.6, yaw=-0.4, smile=0.2, lean=0.15,
              arm_l=1.2, arm_l_side=0.3)
        place(c["nico"], 1.6, 5.4, yaw=-0.25, smile=0.4)
        place(c["luna"], -1.7, 5.3, yaw=0.25, smile=0.4,
              bounce=abs(math.sin(t * 6)) * 0.06)
        people = [c[k] for k in ("pedro", "rosa", "luna", "nico", "mateo")]
        cam = Camera(vlerp((0.9, 3.1, -1.8), (0.7, 2.9, -0.6), smooth(p)),
                     (0.1, 2.2, 9.5))
    elif shot == 12:
        # doña Rosa da un paso: ¿Nene malo?
        x = lerp(3.0, 1.8, smooth(clamp(p * 1.8)))
        place(c["rosa"], x, 6.0, yaw=math.pi + 0.5, smile=0.5,
              walk=t * 6 if p < 0.5 else 0, lean=0.2, head_tilt=-0.35,
              arm_l=1.15, arm_l_side=0.25)
        place(c["mateo"], -0.7, 8.4, yaw=math.pi - 0.2, smile=0.45,
              head_tilt=0.3)
        place(c["pedro"], -3.0, 6.6, yaw=math.pi - 0.6, smile=0.3, lean=0.18)
        place(c["nico"], 3.4, 5.2, yaw=math.pi + 0.65, smile=0.5)
        place(c["luna"], -2.0, 5.4, yaw=math.pi - 0.4, smile=0.5,
              bounce=abs(math.sin(t * 6)) * 0.06)
        people = [c[k] for k in ("pedro", "luna", "nico", "mateo", "rosa")]
        cam = Camera(vlerp((-1.9, 2.9, -0.4), (-1.6, 2.7, 0.6), smooth(p)),
                     (0.4, 2.1, 7.2))
    elif shot == 13:
        # "Volví a casa": abrazo y fiesta
        place(c["mateo"], 0, 6.6, yaw=math.pi, smile=1, lean=0.12,
              arm_l=1.5, arm_r=1.5, arm_l_side=1.15, arm_r_side=1.15,
              bounce=abs(math.sin(t * 5)) * 0.07)
        ring = [("rosa", -2.0, 5.6, -0.45), ("pedro", 2.2, 5.8, 0.45),
                ("luna", -1.4, 4.7, -0.3), ("nico", 1.5, 4.7, 0.3),
                ("tomas", -3.2, 6.6, -0.65), ("sofia", 3.4, 6.6, 0.65),
                ("luis", 0.2, 8.6, 0.05)]
        for name, x, z, yaw in ring:
            place(c[name], x, z, yaw=math.pi + yaw, smile=1,
                  bounce=abs(math.sin(t * 8 + x * 1.7)) * 0.14)
            greet(c[name], t, 9)
        c["luis"].yaw = 0  # Luis detrás, de frente a Mateo
        people = [c[k] for k in ("luis", "tomas", "sofia", "pedro",
                                  "rosa", "luna", "nico", "mateo")]
        extra = lambda: draw_flowers(scene, (0, 0, 4.1), n=18, spread=1.8,  # noqa: E731
                                     seed=12)
        cam = Camera(vlerp((2.9, 3.1, -1.4), (2.5, 2.9, -0.2), smooth(p)),
                     (0, 2.1, 6.6))
    else:
        # cierre: todos saludan a la cámara
        place(c["mateo"], 0, 7.4, yaw=math.pi, smile=1)
        greet(c["mateo"], t, 8)
        ring = [("rosa", -2.2, 6.2, -0.45), ("pedro", 2.4, 6.4, 0.45),
                ("luna", -1.5, 5.2, -0.3), ("nico", 1.6, 5.2, 0.3),
                ("tomas", -3.4, 7.2, -0.7), ("sofia", 3.6, 7.2, 0.7),
                ("luis", -3.9, 8.6, -0.85)]
        for name, x, z, yaw in ring:
            place(c[name], x, z, yaw=math.pi + yaw, smile=1,
                  bounce=abs(math.sin(t * 8 + x)) * 0.11)
            greet(c[name], t, 9)
        people = [c[k] for k in ("luis", "tomas", "sofia", "pedro",
                                  "rosa", "luna", "nico", "mateo")]
        extra = lambda: draw_flowers(scene, (0, 0, 4.4), n=16, spread=1.7,  # noqa: E731
                                     seed=15)
        cam = Camera(vlerp((2.5, 2.9, -0.2), (3.6, 5.8, -4.0), smooth(p)),
                     (0, 2.0, 7.4))

    # boca del que habla mientras suena su voz
    if speaker in c and VOICE_LEAD <= local <= VOICE_LEAD + VOICES[shot]:
        c[speaker].talk = clamp(
            0.55 + 0.45 * math.sin(t * 17.0) * math.sin(t * 6.3 + 1.0))
    for ch in people:
        draw_character(scene, ch)
    extra()
    img = render(scene, cam, mood=mood)
    if shot in BIG_TEXT:
        # letrero grande que entra con un brinquito
        pop = smooth(clamp(local / 0.35))
        size = int(64 + 26 * pop)
        font = ImageFont.truetype(FONT_PATH, size)
        d = ImageDraw.Draw(img)
        txt = BIG_TEXT[shot]
        w = d.textlength(txt, font=font)
        d.text(((720 - w) / 2, 150 - 18 * pop), txt, font=font,
               fill=(255, 214, 64), stroke_width=9, stroke_fill=(20, 20, 26))
    cap_p = clamp((local - VOICE_LEAD) / max(VOICES[shot], 0.1))
    return draw_caption(img, text, cap_p)


# --------------------------------------------------------------------- música
def build_music(path):
    sr = 44100
    n = int(TOTAL * sr)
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
        k, tt = 0, start
        while tt < end:
            chord(progression[k % len(progression)], tt, beat * 1.9, vol, decay)
            tt += beat
            k += 1

    C = [261.6, 329.6, 392.0]
    Am = [220.0, 261.6, 329.6]
    F = [174.6, 220.0, 261.6]
    G = [196.0, 246.9, 293.7]
    section(0, 5, [C, Am, F, G], beat=1.0, vol=0.15)            # pueblo alegre
    section(6, 10, [Am, F, C, G], beat=1.6, vol=0.17, decay=1.4)  # triste
    section(11, 14, [C, G, Am, F], beat=1.25, vol=0.17, decay=1.6)  # esperanza

    # campanita suave cada vez que sale el ¡NENE MALO! grande
    for shot in BIG_TEXT:
        start = STARTS[shot] + VOICE_LEAD
        for j, f in enumerate([880.0, 1174.7]):
            i0 = int((start + j * 0.16) * sr)
            tt = np.arange(int(0.7 * sr)) / sr
            sig = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 6)
            audio[i0:i0 + len(tt)] += 0.10 * sig

    audio = np.clip(audio, -0.95, 0.95)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())


def _frame_bytes(i):
    return frame(i / FPS).tobytes()


def main(render_frames=True):
    frames = int(TOTAL * FPS)
    silent = OUT / "nene-malo-silent.mp4"
    if not render_frames and silent.exists():
        print("reutilizando", silent)
        return mux(silent)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", "720x1280", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
         "-preset", "medium", str(silent)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)
    workers = min(4, os.cpu_count() or 1)
    if workers > 1:
        from multiprocessing import Pool
        with Pool(workers) as pool:
            for i, data in enumerate(pool.imap(_frame_bytes, range(frames),
                                               chunksize=6)):
                proc.stdin.write(data)
                if i % 300 == 0:
                    print(f"frame {i}/{frames}", flush=True)
    else:
        for i in range(frames):
            proc.stdin.write(_frame_bytes(i))
    proc.stdin.close()
    proc.wait()
    mux(silent)


def mux(silent):
    music = OUT / "music.wav"
    build_music(music)
    final = OUT / "demo-nene-malo.mp4"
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
    mode = sys.argv[1] if len(sys.argv) > 1 else "video"
    if mode == "voices":
        generate_voices()
    elif mode == "stills":
        for i in range(len(SHOTS)):
            frame(STARTS[i] + DURATIONS[i] * 0.55).save(
                OUT / f"still-{i + 1:02d}.png")
        print("stills ok, total", round(TOTAL, 1), "s")
    elif mode == "mux":
        main(render_frames=False)
    else:
        main()
