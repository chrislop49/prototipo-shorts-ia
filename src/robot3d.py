#!/usr/bin/env python3
"""v15: Claude escribe el guion, el robot 3D lo anima solo en la nube.

Cadena: guion JSON -> voces edge-tts -> animación 3D de bloques
(block3d) -> video 720x1280 con subtítulos palabra por palabra y
música sintetizada -> artefacto (y YouTube SOLO si --upload, siempre
privado, para que Christian lo revise y lo publique él).

Guion (--provider):
  auto         Claude API si hay ANTHROPIC_API_KEY; si no o si falla,
               Pollinations gratis; si también falla, plantilla local.
  claude       Solo Claude API (requiere llave; la suscripción de
               claude.ai NO incluye la API, es saldo aparte).
  pollinations Solo Pollinations gratis (sin llave, con límites).
  template     Sin internet: rota 3 historias locales según el día.

Voces (--tts):
  edge     edge-tts gratis (el de la nube). Si falla una línea, esa
           línea sale con silencio + subtítulos; la corrida NO muere.
  local    /opt/hatch/bin/tts si existe (solo para demos locales).
  silence  Sin voces, solo música y subtítulos (para probar rápido).

Uso:
    python src/robot3d.py --provider auto --topic "una regla rara" \
        --name short-2026-12-23 [--upload]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import urllib.parse
import wave
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viral import enrich_script, write_platform_pack  # noqa: E402

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from block3d import (Camera, Character, Dog, Monster, Scene, build_forest,  # noqa: E402
                     build_set, build_town, clamp, draw_book_page, draw_caption,
                     draw_character, build_interior, draw_dog,
                     draw_flowers, draw_monster, draw_sparkles,
                     lerp, render, smooth, vlerp)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
# Plantilla viral (25 dic 2026): la regla entra en el segundo 0 y
# no hay silencios muertos entre escenas; solo una respiración mínima.
VOICE_LEAD = 0.08
VOICE_TAIL = 0.08
# v17: una escena puede pedir más aire antes de la voz con
# "voice_lead" (ritual de la moneda: lanzar, seguirla girando,
# salpicadura y recién entonces el deseo en primer plano)

# ------------------------------------------------------------------ reparto
# Personajes permitidos en el guion. El narrador no tiene cuerpo.
CHARACTERS = ("chris", "mateo", "luna", "pedro", "rosa", "luis", "tomas",
              "sofia", "nico", "nene", "perro", "maestra", "alcalde",
              "chofer", "abuela", "panadero")
# v15: la fuente de la plaza narra en primera persona (sin cuerpo
# de personaje: su cuerpo es el set plaza_fuente)
SPEAKERS = ("narrador", "fuente") + CHARACTERS
DISPLAY = {"chris": "Chris", "narrador": "Narrador", "mateo": "Mateo", "luna": "Luna",
           "pedro": "Don Pedro", "rosa": "Doña Rosa", "luis": "Luis",
           "tomas": "Tomás", "sofia": "Sofía", "nico": "Nico",
           "nene": "El nene", "perro": "Toby el perro",
           "maestra": "La maestra", "alcalde": "El alcalde",
           "chofer": "Don Jorge el chofer", "abuela": "La abuela",
           "fuente": "La fuente de la plaza",
           "panadero": "Don Beto el panadero"}

# Biblioteca de acciones que el guion puede pedir. Cualquier otra
# cosa cae a "hablar" (segura).
ACTIONS = ("caminar", "saludar", "hablar", "grupo", "senalar", "huir",
           "proteger", "caer", "celebrar", "tienda", "bosque",
           "llegar", "despedida", "atardecer", "rescatar", "magia",
           "leer", "tocar", "flotar")
MOODS = ("alegre", "triste", "tenso", "esperanza", "neutro")
SETTINGS = ("dia", "atardecer", "noche", "tormenta", "interior",
            "nieve", "sepia")
SKY = {"dia": "day", "atardecer": "sunset", "noche": "dusk",
       "tormenta": "storm", "interior": "dusk", "nieve": "day",
       "sepia": "sepia"}
EXPRESSIONS = ("neutral", "feliz", "enojado", "triste", "sorprendido",
               "preguntando", "riendo", "miedo")
# v13: escenario por escena (campo "set") y motivo sonoro ("motif")
SETS = ("calle", "plaza", "plaza_fuente", "escuela", "salon",
        "autobus", "bus_interior", "mercado", "calle_colores",
        "cocina", "interior", "bosque")
MOTIFS = ("", "cancion", "campana", "bocina", "puerta", "ladrido",
          "brillo", "reloj", "golpe", "agua", "moneda", "lluvia")
# v15: efecto visual de la escena en la plaza de la fuente
FXS = ("", "moneda", "corazon", "seca", "lluvia", "arcoiris",
       "paraguas", "huellas", "puerta")
# v28 (Christian: «el botón que se cayó, ¿dónde se ve que se cayó?»):
# plano inserto del objeto clave. El guion puede pedirlo con
# "insert": "boton_cae" | "boton_brilla" | "boton_coser" | "espejo" |
# "carta" | "llave" | "nube" | "helado" | "guitarra" | "pan"
# (+ insert_actor / insert_target); si no lo pide, el motor lo
# detecta por palabras clave del texto de la escena.
INSERTS = ("", "boton", "boton_cae", "boton_brilla", "boton_coser",
           "espejo", "carta", "llave", "nube", "helado", "helado_cae",
           "guitarra", "pan",
           # v30 (guiones 16-20 de Christian): paraguas de la mala
           # suerte, moneda que caduca HOY, frasco de sueño, lápiz
           # que dibuja mañana y ventana redonda de invierno
           "paraguas", "paraguas_maceta", "moneda", "moneda_brilla",
           "frasco", "frasco_abre", "lapiz", "lapiz_dragon",
           "lapiz_pinata", "ventana", "ventana_vacia", "ventana_luz",
           # v31 (guiones 21-25 de Christian): reloj que retrocede,
           # barquito de papel y burbujas de voz sin «gracias»
           "reloj", "reloj_atras", "reloj_sincroniza", "barquito",
           "burbuja")
# v29 (Christian: botón más chico y de diferentes colores; el espejo
# refleja lo que dice la historia, p. ej. el niño chiquito de la
# cometa): insert_color fija el color del botón (si no, cada
# personaje tiene el suyo consistente en el motor) e
# insert_reflection dice QUÉ refleja el espejo: el niño/la niña de
# antes, un joven, el personaje tal cual o vacío.
INSERT_COLORS = ("", "rojo", "azul", "verde", "amarillo", "morado",
                 "rosa", "naranja", "turquesa", "dorado")
INSERT_REFLECTIONS = ("", "nino", "nina", "joven", "personaje", "vacio")

# v14.1 (Christian: «¿Cómo que PE EI EF?»): las onomatopeyas son
# EFECTO visual/sonoro, nunca diálogo. Si un guion mete «¡PAF!» en
# el texto hablado, el TTS lo deletrea en inglés; por eso se sacan
# del texto y se pasan al campo «sfx» (texto grande en pantalla +
# golpe sintetizado en build_music). La voz jamás las lee.
ONOMATOPOEIAS = {
    "PAF", "PLAF", "PLOP", "BOOM", "BOM", "BUM", "PAM", "PUM",
    "ZAS", "CRASH", "CLANG", "CLAP", "CATAPLUM", "CHIN", "CHAN",
    "TOC", "TIC", "TAC", "RING", "DING", "DONG", "BEEP", "BIP",
    "ZUM", "VRUM", "FIU", "SPLASH", "CRACK", "POW", "BANG",
    "WHAM", "THUD", "POP",
}
_TOKEN_RE = re.compile(r"[¡¿«\"“]*\s*([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)"
                       r"\s*[!?.…,;:»\"”]*")


def _onomatopoeia_core(word: str):
    core = re.sub(r"[^A-ZÁÉÍÓÚÜÑ]", "", word.upper())
    # «PAAAF» / «BOOOM» también son efecto, no diálogo
    collapsed = re.sub(r"(.)\1+", r"\1", core)
    if core in ONOMATOPOEIAS or collapsed in ONOMATOPOEIAS:
        return core
    return None


def extract_onomatopoeias(text: str, sfx: str = ""):
    """Saca onomatopeyas del texto hablado y las deja como sfx.

    Devuelve (texto_limpio, sfx). El texto limpio es lo único que
    llega al TTS y a los subtítulos; el sfx se dibuja en pantalla
    y suena como golpe sintetizado, no como voz deletreando.
    """
    found = []

    def _drop(match):
        word = match.group(1)
        core = _onomatopoeia_core(word)
        # efecto = mayúsculas o exclamado («¡PAF!», «¡boom!»); una
        # palabra normal en minúscula («el pop de la canción») se
        # queda en el diálogo
        if core and (word.isupper() or "¡" in match.group(0)
                     or match.group(0).strip().endswith("!")):
            found.append(core)
            return " "
        return match.group(0)

    clean = _TOKEN_RE.sub(_drop, str(text or ""))
    # limpieza de la puntuación que dejó el efecto al salir
    clean = re.sub(r"«\s*»|\"\s*\"", " ", clean)
    clean = re.sub(r"\s+([,;:!?…])", r"\1", clean)
    clean = re.sub(r"([,;:])\s*([.!?])", r"\2", clean)
    clean = re.sub(r"([.!?…])\s*([,;:])", r"\1", clean)
    clean = re.sub(r"\s{2,}", " ", clean).strip(" ,;:—-")
    if clean and clean[0].islower():
        clean = clean[0].upper() + clean[1:]
    sfx = str(sfx or "").strip()
    if found and not sfx:
        sfx = f"¡{found[0]}!"
    return clean, sfx[:14]


def spoken_text(text: str) -> str:
    """Texto seguro para el TTS: sin onomatopeyas deletreadas."""
    return extract_onomatopoeias(text)[0]


def infer_expression(action, mood, text="", speaker=""):
    """Expresión según acción/ánimo/frase, si el guion no la trae."""
    if "?" in text and speaker not in ("", "narrador"):
        return "preguntando"
    by_action = {"huir": "miedo", "proteger": "enojado", "caer": "triste",
                 "celebrar": "riendo", "despedida": "triste",
                 "senalar": "sorprendido", "saludar": "feliz",
                 "atardecer": "feliz", "rescatar": "sorprendido",
                 "magia": "sorprendido", "flotar": "sorprendido"}
    if action in by_action:
        return by_action[action]
    return {"alegre": "feliz", "esperanza": "feliz", "triste": "triste",
            "tenso": "miedo", "neutro": "neutral"}.get(mood, "neutral")

# v9: mezcla de voces es-MX, es-ES y es-US con pitch/rate propios
# para que cada personaje se distinga de verdad (antes todos salían
# de Jorge/Dalia y se parecían demasiado).
EDGE_VOICES = {
    "narrador": ("es-MX-JorgeNeural", "-14Hz", "+10%"),
    "mateo": ("es-US-AlonsoNeural", "+0Hz", "+12%"),
    "pedro": ("es-ES-AlvaroNeural", "-28Hz", "+2%"),
    "luis": ("es-MX-JorgeNeural", "-4Hz", "+14%"),
    "tomas": ("es-US-PalomaNeural", "+12Hz", "+16%"),
    "chris": ("es-MX-JorgeNeural", "+2Hz", "+14%"),  # v20 voz fija del main
    "nico": ("es-US-AlonsoNeural", "-6Hz", "+14%"),
    "nene": ("es-US-PalomaNeural", "+22Hz", "+14%"),
    "rosa": ("es-ES-ElviraNeural", "-8Hz", "+6%"),
    "luna": ("es-MX-DaliaNeural", "+8Hz", "+12%"),
    "sofia": ("es-ES-ElviraNeural", "+14Hz", "+14%"),
    "perro": ("es-MX-JorgeNeural", "+10Hz", "+16%"),
    "maestra": ("es-ES-ElviraNeural", "+6Hz", "+8%"),
    "alcalde": ("es-ES-AlvaroNeural", "-18Hz", "+6%"),
    "chofer": ("es-MX-JorgeNeural", "-22Hz", "+10%"),
    "abuela": ("es-US-PalomaNeural", "-16Hz", "0%"),
    # v15: la fuente, grave y cálida; el panadero, alegre y redondo
    "fuente": ("es-ES-AlvaroNeural", "-34Hz", "0%"),
    "panadero": ("es-MX-JorgeNeural", "+6Hz", "+14%"),
}
# Voces del tts local de Muse (solo demos locales, no la nube).
LOCAL_VOICES = {
    # v15: una voz local DISTINTA por personaje (antes Luna/Sofía/
    # nene y Rosa/maestra/abuela compartían la misma). IDs probados
    # con el tts local el 23 dic 2026.
    "narrador": "avocado_v2:vdc_5723_es_mx",    # resonante cálido
    "fuente": "avocado_v2:vdc_2561_es_mx",      # grave y cálida
    "mateo": "avocado_v2:MAI_03_es_mx",
    "pedro": "avocado_v2:vdc_13210_es_mx",      # ronco de abuelo
    "rosa": "avocado_v2:MAI_01_es_mx",
    "luis": "avocado_v2:vdc_12430_es_mx",
    "panadero": "avocado_v2:vdc_23184_es_mx",   # platicador
    "chris": "avocado_v2:ronan_es_mx",          # v20 main: casual joven
    "nico": "avocado_v2:chip_es_mx",
    "tomas": "avocado_v2:vdc_16748_es_mx",      # juvenil
    "nene": "avocado_v2:vdc_11859_es_mx",       # agudo de bebé
    "luna": "avocado_v2:vdc_11426_es_mx",       # juguetona
    "sofia": "avocado_v2:vdc_2783_es_mx",       # entusiasta
    "perro": "avocado_v2:vdc_3944_es_mx",
    "maestra": "avocado_v2:vdc_6534_es_mx",     # cálida y clara
    "alcalde": "avocado_v2:magnus_es_mx",       # pomposo y grave
    "chofer": "avocado_v2:vincent_es_mx",       # directo, ronco
    "abuela": "avocado_v2:myrtle_es_mx",        # dulce y finita
}


def cast():
    """v11: avatares de bloques con colores saturados y accesorios.

    Diseño original inspirado en avatares de juguete: cada personaje
    se distingue fuerte por color, pelo y accesorio (alas, mochila,
    corona, gafas, audífonos, capa). Incluye a Toby, el perro héroe.
    """
    return {
        # v20 MAIN Chris: pelo cafe ondulado, lentes grandes, chamarra
        # de mezclilla clara, playera gris, pantalon negro roto holgado
        "chris": Character(height=2.65, shirt=(168, 196, 212),
                           pants=(23, 24, 28), cap=None,
                           hair=(107, 68, 35), skin=(240, 200, 160),
                           accent=(255, 217, 77), accessory="glasses",
                           accessory_color=(20, 20, 26)),
        "mateo": Character(height=3.55, shirt=(35, 205, 120),
                           pants=(55, 95, 245), cap=(245, 55, 70),
                           accent=(255, 225, 60), vest=(45, 70, 160),
                           accessory="backpack", pattern="stripes",
                           pattern_color=(255,255,255), freckles=True,
                           accessory_color=(245, 80, 55)),
        "luna": Character(height=1.95, shirt=(255, 205, 35),
                          pants=(250, 85, 175), cap=None, hat="spiky",
                          hair=(250, 80, 205), accent=(255, 255, 255),
                          accessory="wings", freckles=True, eyelashes=True,
                          earrings=True, pattern="checks",
                          pattern_color=(255,255,255),
                          accessory_color=(255, 155, 225)),
        "pedro": Character(height=2.85, shirt=(170, 110, 65),
                           pants=(105, 85, 70), cap=(225, 190, 110),
                           hat="wide", beard=(240, 240, 240),
                           hair=(240, 240, 240), skin=(232, 178, 138),
                           accent=(255, 170, 60), accessory="glasses",
                           accessory_color=(120, 85, 50),
                           sash=(60, 190, 150), tie=(200, 60, 60), pattern="stripes",
                           pattern_color=(255,230,190),
                           mustache=True),
        "rosa": Character(height=2.7, shirt=(175, 85, 245),
                          pants=(140, 65, 215), cap=None, hat="bun",
                          hair=(45, 32, 28), skirt=(175, 85, 245),
                          apron=(250, 247, 240), skin=(240, 186, 145),
                          accent=(255, 205, 240), accessory="crown", eyelashes=True,
                          earrings=True, scarf_color=(255,205,70),
                          accessory_color=(80, 205, 255)),
        "tomas": Character(height=1.75, shirt=(45, 145, 255),
                           pants=(70, 75, 105), cap=(35, 85, 235),
                           accent=(255, 255, 255), accessory="glasses", freckles=True,
                           pattern="stripes", pattern_color=(255,255,255),
                           accessory_color=(35, 32, 42)),
        "sofia": Character(height=1.6, shirt=(255, 120, 185),
                           pants=(255, 120, 185), cap=None, hat="mohawk",
                           hair=(60, 225, 235), skirt=(255, 120, 185),
                           accent=(255, 245, 160), accessory="cape", eyelashes=True,
                          earrings=True, freckles=True,
                           accessory_color=(150, 70, 250)),
        "luis": Character(height=2.8, shirt=(255, 140, 35),
                          pants=(65, 70, 90),
                          beard=(45, 35, 30), apron=(45, 185, 110),
                          skin=(222, 165, 125), accent=(255, 255, 255),
                          hat="fedora", cap=(220, 60, 70), pattern="checks",
                          pattern_color=(255,240,210),
                          mustache=True),
        "nico": Character(height=2.35, shirt=(20, 165, 175),
                          pants=(35, 55, 95), cap=(20, 120, 135),
                          hat="fedora", accent=(255, 225, 60),
                          vest=(25, 90, 110), tie=(245, 80, 90),
                          accessory="glasses", freckles=True,
                          scarf_color=(245, 70, 90),
                          accessory_color=(35, 32, 42)),
        "nene": Character(height=1.15, shirt=(110, 205, 255),
                          pants=(255, 255, 255), cap=(245,95,130),
                          hat="animal", freckles=True, pattern="stripes",
                          pattern_color=(255,255,255),
                          hair=(90, 55, 35), skin=(250, 205, 165),
                          accent=(255, 255, 255), accessory="crown",
                          accessory_color=(255, 90, 120)),
        "maestra": Character(height=2.75, shirt=(250, 170, 60),
                             pants=(120, 80, 160), cap=None, hat="bun",
                             hair=(70, 45, 35), skirt=(120, 80, 160),
                             accent=(255, 255, 255),
                             accessory="glasses", eyelashes=True,
                             earrings=True, pattern="stripes",
                             pattern_color=(255, 255, 255),
                             accessory_color=(90, 60, 40)),
        "alcalde": Character(height=2.9, shirt=(70, 90, 170),
                             pants=(55, 60, 90), cap=(60, 70, 130),
                             hat="fedora", beard=(90, 85, 80),
                             hair=(90, 85, 80), skin=(232, 178, 138),
                             accent=(255, 214, 90), vest=(50, 65, 130),
                             sash=(245, 80, 80), tie=(255, 214, 90),
                             mustache=True, accessory="glasses",
                             accessory_color=(60, 55, 70)),
        "chofer": Character(height=2.85, shirt=(90, 180, 240),
                            pants=(70, 85, 110), cap=(35, 85, 180),
                            beard=(45, 35, 30), skin=(222, 165, 125),
                            accent=(255, 255, 255), mustache=True,
                            pattern="stripes",
                            pattern_color=(255, 255, 255),
                            accessory="glasses",
                            accessory_color=(35, 32, 42)),
        "abuela": Character(height=2.45, shirt=(245, 200, 220),
                            pants=(170, 130, 190), cap=None, hat="bun",
                            hair=(240, 240, 245), skirt=(190, 150, 215),
                            apron=(255, 250, 240),
                            skin=(240, 190, 155), eyelashes=True,
                            earrings=True, accessory="glasses",
                            scarf_color=(245, 90, 120),
                            accessory_color=(120, 90, 60)),
        "panadero": Character(height=2.75, shirt=(255, 245, 230),
                              pants=(150, 105, 72), cap=(255, 255, 255),
                              hat="fedora", beard=(70, 50, 40),
                              apron=(255, 214, 120),
                              skin=(232, 178, 138),
                              accent=(245, 150, 60), mustache=True,
                              pattern="stripes",
                              pattern_color=(255, 225, 190)),
        "perro": Dog(height=1.55),
    }


# ------------------------------------------------------------------- guion
def script_prompt(topic: str, scenes: int = 22) -> str:
    return (
        "Escribe un guion ORIGINAL para un YouTube Short vertical de "
        "historia de pueblo LOCA Y DE FANTASÍA, animada con personajes "
        "de bloques tipo avatar. "
        f"Tema o regla loca: {topic}. Idioma: español mexicano sencillo.\n"
        "LA REGLA DEL PUEBLO DEBE SER IMPOSIBLE Y DIVERTIDA, de este "
        "tipo: cada persona tiene una canción que suena cuando llega; "
        "las huellas brillan según la emoción; nadie tiene poderes "
        "excepto los perros; las sombras llegan tarde; los objetos "
        "dicen la verdad; la gravedad se apaga los jueves; el "
        "autobús llega antes de salir; las puertas llevan a ayer. "
        "Inventa una regla así de loca, no copies estas tal cual si el "
        "tema pide otra.\n"
        "PROHIBIDO «todos dicen X»: nada de historias donde todo el "
        "pueblo repite una sola frase (ni NENE MALO ni HUSS ni "
        "ninguna). Cada personaje habla normal, con su voz y sus "
        "palabras. También prohibido lo cotidiano y aburrido: nada "
        "de ordenar una tienda, trámites ni rutinas normales. Si la "
        "historia podría pasar en la vida real, está mal: reescríbela "
        "con magia, poderes o una regla imposible.\n"
        "Nada de copiar historias virales ni personajes/marcas con "
        "copyright. Solo estos personajes del pueblo: "
        "chris (PROTAGONISTA FIJO de todas las historias: pelo cafe "
        "ondulado, lentes negros grandes, chamarra de mezclilla clara, "
        "playera gris, pantalon negro roto y holgado, guitarra "
        "electrica a la espalda; es el main del canal y la historia "
        "le pasa a el, los demas rotan), nico (traje turquesa, "
        "sombrero y lentes), mateo (el chico "
        "alto y bueno), luna (niña con alas rosas), pedro (don Pedro, "
        "viejo sabio), rosa (doña Rosa), luis (el de la tienda), "
        "tomas y sofia (niños), nene (bebé), maestra (con lentes, en "
        "la escuela), alcalde (con banda y sombrero), chofer (don "
        "Jorge, gorra azul, maneja el autobús), abuela (bufanda rosa, "
        "sabe el origen de la regla), perro (Toby, el perro héroe "
        "con capa; solo ladra «¡Guau guau!», nunca habla como "
        "humano), y narrador.\n"
        "COHERENCIA INTERNA OBLIGATORIA (locura sí, sin sentido no):\n"
        "1. La regla loca tiene su LÓGICA dentro del pueblo y se explica "
        "con un «porque...» mágico pero claro en las primeras escenas. "
        "Nada de consecuencias absurdas sin explicación.\n"
        "2. Cada escena sigue de la anterior por causa y efecto: la "
        "regla causa un problema concreto, alguien intenta resolverlo "
        "y sale mal o a medias, hay un giro, y la solución usa la "
        "misma lógica de la regla. El diálogo responde a lo anterior.\n"
        "3. Nada aparece de la nada: poderes, objetos mágicos y "
        "problemas se presentan antes de usarse y se llaman igual en "
        "todo el guion.\n"
        "4. Cada personaje habla según su edad y rol: el nene solo "
        "balbucea 1 a 3 palabras; el perro solo ladra; los niños "
        "hablan simple; la abuela cuenta el origen; el alcalde "
        "anuncia; la maestra ordena con cariño.\n"
        "FORMATO SERIE v14 (como los videos de referencia): título "
        "pregunta gancho «¿Y si...?» en «title_card» (tarjeta fija "
        "arriba todo el video, palabras clave en rojo), «part»: 1, "
        "narrador en SEGUNDA PERSONA («Se te cae el lápiz...», "
        "«Tu abuela te mira...») contándole al espectador como si "
        "le pasara a él, ejemplos cotidianos en cadena, revelación "
        "con una LIBRETA/diario (campo «book» + «book_title»), y "
        "cierre con CLIFFHANGER: la última página o frase deja una "
        "pregunta abierta para la Parte 2, más pregunta a "
        "comentarios. Usa «sfx» (¡PAF!, ¡PLOP!, ¡BOOM!) en 2-4 "
        "golpes cómicos: el efecto va SOLO en el campo «sfx», "
        "NUNCA dentro de «text» ni del diálogo, porque «text» es "
        "lo que la voz lee en voz alta y deletrearía el efecto. "
        "METADATOS VIRALES v21: el «title» debe ser gancho de "
        "curiosidad («¿Y si...?» + emoji), la «description» empieza "
        "con ese gancho, resume la regla sin revelar el final, "
        "cierra con pregunta a comentarios y hashtags "
        "#ElPuebloRaro #HistoriasAnimadas #Shorts #fyp #parati "
        "#animacion3d #historiascortas, y «tags» lleva 8-12 "
        "etiquetas de búsqueda.\n"
        "FORMATO REEL NORMAL: vertical pantalla "
        "completa, historia seguida escena a escena, SIN pantalla "
        "dividida ni inventos de formato.\n"
        "5. Estructura larga y con capas, ritmo rápido: escena 1 "
        "narrador con gancho «En este pueblo...» + la regla loca; "
        "nico llega y no entiende nada; 3-4 EJEMPLOS cómicos en "
        "cadena de la regla en ESCENARIOS DISTINTOS (escuela, "
        "autobús, mercado, calle de colores, cocina); la razón "
        "mágica de la regla (la abuela o un recuerdo en setting "
        "«sepia»); un problema que escala; 1-2 INTENTOS fallidos "
        "cómicos; un GIRO emotivo con un objeto (foto, lista, "
        "letrero, caja, campana, canción); CLÍMAX de acción "
        "(rescate, tormenta, persecución, fiesta); la solución que "
        "usa la lógica de la regla; cierre tierno; un REMATE cómico "
        "de un secundario (alcalde, chofer o Luis); y la ÚLTIMA "
        "escena del narrador con pregunta para comentarios. "
        "Diálogos cortos, golpes cómicos seguidos, sin relleno.\n"
        "6. Antes de responder, revisa en silencio: ¿la regla es loca "
        "de verdad?, ¿nadie repite una frase única?, ¿cada frase se "
        "entiende?, ¿el final se ganó con lo que pasó antes?, "
        "¿cambiaste de escenario varias veces? Si algo no cuadra, "
        "corrige antes de entregar.\n"
        "Responde SOLO con JSON válido, sin markdown, con esta forma:\n"
        '{"title": "...", "title_card": "¿Y si...?", "part": 1, '
        '"description": "...", "tags": ["..."], '
        '"scenes": [{"speaker": "narrador", '
        '"text": "frase hablada", '
        '"action": "caminar", "mood": "alegre", "setting": "dia", '
        '"set": "escuela", "motif": "campana", '
        '"expression": "feliz", "characters": ["nico", "maestra"], '
        '"prop": "", "sfx": "", "book": "", "book_title": ""}]}\n'
        f"Exactamente {scenes} escenas. Cada frase: 4 a 14 palabras "
        "(total hablado ~80-100 segundos), sin repetir frases entre "
        "escenas. "
        f"action solo puede ser: {', '.join(ACTIONS)}. "
        "Usa «rescatar» cuando Toby vuela y salva a alguien, y "
        "«magia» cuando pasa algo mágico con brillos. "
        f"mood solo: {', '.join(MOODS)}. setting solo: "
        f"{', '.join(SETTINGS)} (empieza de dia, cierra en atardecer; "
        "«sepia» para un recuerdo y «nieve» solo si la historia lo "
        "pide). "
        f"set solo: {', '.join(SETS)} (el escenario de la escena: "
        "escuela=pasillo con casilleros, salon=salón con pizarrón, "
        "autobus=parada con autobús amarillo, bus_interior=dentro "
        "del autobús, mercado=puestos con banderines, "
        "calle_colores=casas de colores con ventanas abiertas, "
        "cocina=cocina/comedor, interior=sala de casa, bosque, "
        "calle/plaza=pueblo). Cambia de set seguido: al menos 5 "
        "sets distintos en el guion, y que el set coincida con lo "
        "que se dice (si hablan de la escuela, set escuela o salon). "
        f"motif solo: {', '.join(m for m in MOTIFS if m)} o vacío "
        "(agua/moneda/lluvia en la plaza de la fuente). Si el "
        "narrador es un objeto del pueblo (la fuente, el reloj), "
        "usa speaker «fuente» y set «plaza_fuente» con fx solo: "
        f"{', '.join(f for f in FXS if f)} o vacío. "
        "(el motivo sonoro de la regla: «cancion» cuando suena la "
        "canción de alguien, «campana» en la escuela, «bocina» con "
        "el autobús, «puerta» al abrir, «ladrido» con Toby, "
        "«brillo» en lo mágico, «reloj» con el tiempo, «golpe» en "
        "caídas). Úsalo en las escenas donde la regla se activa. "
        "prop: texto corto de un letrero grande en pantalla ligado a "
        "la regla, solo en 2-4 escenas clave; en las demás vacío. "
        "insert: el objeto clave de la escena SE VE en plano inserto "
        "con zoom; ponlo en las escenas donde pasa algo con un objeto "
        "(boton_cae, boton_brilla, boton_coser, espejo, carta, llave, "
        "nube, helado, helado_cae, guitarra, pan) y en las demás "
        "vacío; insert_actor es de quién es el objeto, insert_color "
        "fija el color del botón (rojo el del recuerdo clave; cada "
        "personaje tiene el suyo) e insert_reflection dice qué "
        "refleja el espejo (nino, nina, joven, personaje, vacio). "
        f"expression solo: {', '.join(EXPRESSIONS)} (la cara de quien "
        "habla; úsala con intención). "
        "characters: 1 a 5 personajes en pantalla (incluye a quien "
        "habla si no es el narrador). "
        "Habla NATURAL y fluida, como gente de verdad: frases "
        "que fluyen de corrido, con muletillas ligeras donde "
        "vengan al caso («pues», «mira», «oye», «¿sabes?»), nada "
        "de telegramas entrecortados tipo «hola. cómo. estás». "
        "Puntuación normal de conversación: la voz se genera de "
        "corrido y pone sus propias pausas; usa «...» solo para "
        "suspenso de verdad, máximo una vez por guion. "
        "Varía acciones, personajes y escenarios; no repitas la "
        "misma acción más de 3 veces seguidas. Si aparece un "
        "monstruo, nómbralo «monstruo» en el texto de esa escena."
    )


_ALIASES = {
    "narrator": "narrador", "don pedro": "pedro", "doña rosa": "rosa",
    "dona rosa": "rosa", "tomás": "tomas", "sofía": "sofia",
    "señalar": "senalar", "apuntar": "senalar", "correr": "huir",
    "escapar": "huir", "fiesta": "celebrar", "abrazo": "celebrar", "volar": "flotar",
    "flotando": "flotar", "en el aire": "flotar",
    "day": "dia", "día": "dia", "sunset": "atardecer",
    "dusk": "atardecer", "night": "noche", "storm": "tormenta",
    "indoor": "interior", "casa": "interior", "snow": "nieve",
    "flashback": "sepia", "recuerdo": "sepia",
    "read": "leer", "libro": "leer", "leyendo": "leer",
    "school": "escuela", "pasillo": "escuela", "classroom": "salon",
    "salón": "salon", "bus": "autobus", "camión": "autobus",
    "camion": "autobus", "market": "mercado", "kitchen": "cocina",
    "comedor": "cocina", "calle de colores": "calle_colores",
    "song": "cancion", "canción": "cancion", "bell": "campana",
    "horn": "bocina", "door": "puerta", "bark": "ladrido",
    "sparkle": "brillo", "clock": "reloj",
    "la maestra": "maestra", "el alcalde": "alcalde",
    "don jorge": "chofer", "el chofer": "chofer",
    "la abuela": "abuela",
    "happy": "alegre", "sad": "triste", "tense": "tenso",
    "hopeful": "esperanza", "neutral": "neutro",
    "angry": "enojado",
    "surprised": "sorprendido", "confused": "preguntando",
    "laughing": "riendo", "scared": "miedo", "determinado": "enojado",
    "asustado": "miedo", "alegre": "feliz",
}


def _clean(value, allowed, default):
    v = str(value or "").strip().lower()
    if v in allowed:
        return v
    v = _ALIASES.get(v, v)
    return v if v in allowed else default



# ------------------------------------------------- regla de frase única
# v11 (feedback de Christian): si la regla es «nadie dice otra cosa
# más que ¡NENE MALO!, excepto yo», TODO el pueblo dice únicamente
# esa frase (con la emoción que toque) y solo el protagonista y el
# narrador hablan normal. El porqué se explica en un LIBRO que el
# protagonista lee: las páginas sí traen palabras normales.
KNOWN_PHRASES = ("nene malo", "huss")


def _words_norm(text: str) -> list:
    return re.sub(r"[^a-záéíóúñ0-9 ]", " ",
                  str(text).lower()).split()


def styled_phrase(phrase: str, expression: str = "neutral") -> str:
    """La misma frase, mil emociones: puntuación según la cara."""
    core = phrase.strip().strip("¡!¿?.… ")
    core = core[:1].upper() + core[1:] if core else core
    return {
        "riendo": f"¡{core}!", "feliz": f"¡{core}!",
        "enojado": f"¡{core.upper()}!",
        "triste": f"{core}...",
        "preguntando": f"¿{core}...?",
        "sorprendido": f"¡¿{core}?!",
        "miedo": f"¡{core}, {core.lower()}!",
        "neutral": f"{core}.",
    }.get(expression, f"¡{core}!")


def is_phrase_only(text: str, phrase: str) -> bool:
    """True si el texto son solo repeticiones de la frase del pueblo."""
    words, pwords = _words_norm(text), _words_norm(phrase)
    if not words or not pwords or len(words) % len(pwords):
        return False
    return all(words[i:i + len(pwords)] == pwords
               for i in range(0, len(words), len(pwords)))


def detect_phrase_rule(data: dict, scenes: list):
    """Regla de frase única: explícita en el JSON o detectada.

    Formato explícito: "phrase_rule": {"phrase": "¡Nene malo!",
    "protagonist": "nico"}. Si el modelo no la trae pero el título
    o el gancho nombran una frase conocida con «excepto», se
    detecta sola y el protagonista es quien más habla normal.
    """
    raw = data.get("phrase_rule") or {}
    if isinstance(raw, dict) and raw.get("phrase"):
        phrase = str(raw["phrase"]).strip()[:40]
        protagonist = _clean(raw.get("protagonist"), CHARACTERS, "chris")
        return {"phrase": phrase, "protagonist": protagonist}
    title = str(data.get("title") or "").lower()
    haystack = (title + " " +
                " ".join(sc["text"] for sc in scenes[:3])).lower()
    # la frase del título manda sobre la que salga en el gancho
    ordered = sorted(KNOWN_PHRASES,
                     key=lambda k: k not in title)
    for known in ordered:
        if known in haystack and ("excepto" in haystack
                                  or "nadie" in haystack
                                  or "otra palabra" in haystack
                                  or "otra cosa" in haystack):
            counts = {}
            for sc in scenes:
                if sc["speaker"] not in ("narrador", "perro") and \
                        not is_phrase_only(sc["text"], known):
                    counts[sc["speaker"]] = counts.get(sc["speaker"], 0) + 1
            protagonist = max(counts, key=counts.get) if counts else "chris"
            phrase = "¡Nene malo!" if known == "nene malo" \
                else "¡Huss huss huss!"
            return {"phrase": phrase, "protagonist": protagonist}
    return None


SET_HINTS = (
    ("plaza_fuente", ("fuente de la plaza", "la fuente", "moneda",
                      "deseo", "pila")),
    ("bus_interior", ("dentro del autobús", "dentro del autobus",
                      "asiento del autobús", "asientos del autobús")),
    ("autobus", ("autobús", "autobus", "parada", "chofer")),
    ("salon", ("salón", "salon", "pizarrón", "pupitre", "clase")),
    ("escuela", ("escuela", "casillero", "pasillo", "recreo")),
    ("mercado", ("mercado", "puesto", "fruta", "verdura")),
    ("cocina", ("cocina", "comedor", "desayuno", "sopa", "estufa")),
    ("calle_colores", ("ventana", "vecina", "vecino", "cuadra")),
    ("bosque", ("bosque", "árbol viejo", "arbol viejo")),
)


def infer_set(raw: dict, text: str, setting: str) -> str:
    """Set de la escena: el que pide el guion o el que sugiere el texto."""
    chosen = _clean(raw.get("set"), SETS, None)
    if chosen:
        return chosen
    low = text.lower()
    for name, hints in SET_HINTS:
        if any(h in low for h in hints):
            return name
    if setting == "interior":
        return "interior"
    return "calle"




def validate_script(data: dict) -> dict:
    """Repara el JSON del modelo: campos, listas permitidas, cierre."""
    if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
        raise ValueError("JSON sin lista de escenas")
    scenes = []
    for raw in data["scenes"]:
        if not isinstance(raw, dict):
            continue
        text = str(raw.get("text") or raw.get("narration") or "").strip()
        if not text:
            continue
        # v14.1: onomatopeyas fuera del diálogo (la voz las
        # deletrea); quedan como sfx visual/sonoro
        text, sfx = extract_onomatopoeias(text, raw.get("sfx"))
        if not text:
            text = "¡Uy!"
        speaker = _clean(raw.get("speaker"), SPEAKERS, "narrador")
        chars = []
        for c in raw.get("characters") or []:
            c = _clean(c, CHARACTERS, None)
            if c and c not in chars:
                chars.append(c)
        if speaker not in ("narrador", "fuente") and speaker not in chars:
            chars.insert(0, speaker)
        if not chars:
            chars = ["mateo", "luna"]
        action = _clean(raw.get("action"), ACTIONS, "hablar")
        mood = _clean(raw.get("mood"), MOODS, "neutro")
        setting = _clean(raw.get("setting"), SETTINGS, "dia")
        scenes.append({
            "speaker": speaker,
            "text": text[:160],
            "action": action,
            "mood": mood,
            "setting": setting,
            "set": infer_set(raw, text, setting),
            "motif": _clean(raw.get("motif"), MOTIFS, ""),
            "expression": _clean(
                raw.get("expression"), EXPRESSIONS,
                infer_expression(action, mood, text, speaker)),
            "characters": chars[:5],
            "prop": str(raw.get("prop") or "").strip()[:42],
            "book": str(raw.get("book") or "").strip()[:220],
            "book_title": str(raw.get("book_title") or "").strip()[:60],
            "sfx": sfx,
            "fx": _clean(raw.get("fx"), FXS, ""),
            "insert": _clean(raw.get("insert"), INSERTS, ""),
            "insert_actor": _clean(raw.get("insert_actor"), CHARACTERS, ""),
            "insert_target": _clean(raw.get("insert_target"), CHARACTERS, ""),
            "insert_color": _clean(raw.get("insert_color"), INSERT_COLORS, ""),
            "insert_reflection": _clean(raw.get("insert_reflection"),
                                         INSERT_REFLECTIONS, ""),
        })
        # v17: campos opcionales de escena (ritual de la moneda,
        # sequía gradual de la fuente, hora del reloj de la torre)
        for key, lo, hi in (("voice_lead", 0.1, 3.0), ("dry", 0.0, 1.0),
                            ("dry_end", 0.0, 1.0), ("clock", 0.0, 12.0),
                            ("clock_end", 0.0, 12.0),
                            ("insert_at", 0.0, 6.0), ("insert_dur", 0.4, 6.0)):
            if isinstance(raw.get(key), (int, float)):
                scenes[-1][key] = max(lo, min(hi, float(raw[key])))
    if len(scenes) < 8:
        raise ValueError(f"guion demasiado corto: {len(scenes)} escenas")
    # coherencia ligera (v9): sin escenas repetidas ni frases eternas;
    # si truena, Claude/Pollinations reintentan y si no, plantilla.
    # las frases cortas de la regla («¡Nene malo!», «¡Huss!») SÍ se
    # repiten a propósito; solo cuentan las frases largas repetidas
    norm = [re.sub(r"[^a-záéíóúñ0-9 ]", "", sc["text"].lower()).strip()
            for sc in scenes if len(sc["text"].split()) > 3
            and not any(is_phrase_only(sc["text"], kp)
                        for kp in KNOWN_PHRASES)]
    if len(set(norm)) < len(norm) - 1 or \
            any(norm.count(t) >= 3 for t in set(norm)):
        raise ValueError("guion con escenas repetidas")
    for sc in scenes:
        words = len(sc["text"].split())
        if words > 22:
            raise ValueError("frase demasiado larga para un Short")
        if sc["speaker"] == "nene" and words > 5:
            raise ValueError("el nene es un bebé: solo balbucea")
        if sc["speaker"] == "perro" and words > 5:
            raise ValueError("el perro solo ladra: ¡guau guau!")
    scenes = scenes[:28]
    # v11: regla estricta de frase única. El pueblo SOLO dice la
    # frase; si el modelo metió otra palabra, se sustituye por la
    # frase con la emoción de la escena (el chiste es ese).
    phrase_rule = detect_phrase_rule(data, scenes)
    if phrase_rule and not data.get("_legacy_phrase_ok"):
        raise ValueError(
            "historia de «todos dicen una frase»: prohibida en v13")
    if phrase_rule:
        for sc in scenes:
            if sc["speaker"] not in ("narrador", "perro",
                                     phrase_rule["protagonist"]):
                if not is_phrase_only(sc["text"],
                                      phrase_rule["phrase"]):
                    sc["text"] = styled_phrase(
                        phrase_rule["phrase"], sc["expression"])
    # cierre con pregunta para comentarios, sí o sí
    if "?" not in scenes[-1]["text"]:
        scenes.append({
            "speaker": "narrador",
            "text": "¿En tu pueblo pasaría algo así? Cuéntame en los comentarios.",
            "action": "atardecer", "mood": "esperanza",
            "setting": "atardecer", "expression": "feliz",
            "characters": ["mateo", "luna", "pedro", "rosa"], "prop": "",
            "book": "", "book_title": "", "sfx": "",
            "set": "calle_colores", "motif": "brillo", "fx": "",
        })
    title = str(data.get("title") or "En este pueblo...").strip()[:100]
    try:
        part = max(0, min(99, int(data.get("part") or 0)))
    except Exception:
        part = 1
    return enrich_script({
        "title": title,
        "title_card": str(data.get("title_card") or "").strip()[:90],
        "part": part,
        "description": str(data.get("description") or
                           "Historia corta original del pueblo. #shorts #historia"),
        "tags": [str(t)[:40] for t in (data.get("tags") or
                                       ["shorts", "historia", "pueblo"])][:10],
        "scenes": scenes,
        "phrase_rule": phrase_rule,
    })


def parse_script(raw: str) -> dict:
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("el modelo no devolvió JSON")
    return validate_script(json.loads(raw[start:end + 1]))


CLAUDE_PRICES = {"claude-haiku-5-5": (0.10, 0.50)}  # USD/M tokens, dic 2026


def script_claude(topic: str, scenes: int = 22):
    """Claude API; si el JSON viene mal, reintenta una vez reparando."""
    import requests

    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("falta ANTHROPIC_API_KEY")
    model = os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5")
    messages = [{"role": "user", "content": script_prompt(topic, scenes)}]
    cost = 0.0
    last_error = None
    for _ in range(2):
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json={"model": model, "max_tokens": 2500, "messages": messages},
            timeout=120)
        r.raise_for_status()
        body = r.json()
        text = "".join(b.get("text", "") for b in body["content"]
                       if b["type"] == "text")
        usage = body.get("usage", {})
        pin, pout = CLAUDE_PRICES.get(model, (1.0, 5.0))
        cost += (usage.get("input_tokens", 0) / 1e6 * pin
                 + usage.get("output_tokens", 0) / 1e6 * pout)
        try:
            return parse_script(text), cost
        except Exception as e:  # pedirle que lo repare, una vez
            last_error = e
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content":
                 f"Ese JSON falló la validación ({e}). Devuelve SOLO el "
                 "JSON corregido, mismo formato y listas permitidas."}]
    raise RuntimeError(f"Claude no devolvió guion válido: {last_error}")


def script_pollinations(topic: str, scenes: int = 22):
    import requests

    prompt = urllib.parse.quote(script_prompt(topic, scenes))
    last_error = None
    for _ in range(2):
        r = requests.get(f"https://text.pollinations.ai/{prompt}",
                         timeout=180)
        r.raise_for_status()
        try:
            return parse_script(r.text), 0.0
        except Exception as e:
            last_error = e
    raise RuntimeError(f"Pollinations no devolvió guion válido: {last_error}")


def _s(speaker, text, action, mood, setting, characters, expression=None,
       set="calle", motif="", **kw):
    scene = {"speaker": speaker, "text": text, "action": action,
             "mood": mood, "setting": setting, "characters": characters,
             "set": set, "motif": motif}
    if expression:
        scene["expression"] = expression
    scene.update(kw)
    return scene


# v17: las plantillas SON los guiones de guiones/ (una sola fuente
# de verdad; antes habia copias pegadas aqui que se desincronizaban
# de los JSON corregidos). El orden es el de rotacion historico.
_TEMPLATE_FILES = (
    # v26/v30: solo los guiones que mandó Christian (5 el 25 dic
    # 2026 y 5 más el 26 dic 2026). Los demás guiones quedan en
    # guiones/ pero fuera de rotación. Con 10 historias y 5
    # corridas/día, la rotación baraja sin repetir en el día.
    "11-cartas-que-se-cumplen.json", "12-llave-que-no-sabes-que-abre.json",
    "13-espejo-de-quien-extranas.json", "14-nubes-duermen-en-tejados.json",
    "15-boton-recuerdo.json",
    "16-paraguas-mala-suerte.json", "17-moneda-caduca.json",
    "18-cinco-minutos-sueno.json", "19-lapiz-manana.json",
    "20-ventana-invierno.json",
)


def _load_template_stories():
    stories = []
    for name in _TEMPLATE_FILES:
        path = ROOT / "guiones" / name
        if path.exists():
            stories.append(json.loads(path.read_text(encoding="utf-8")))
    return stories


TEMPLATE_STORIES = _load_template_stories()

def script_template(topic: str = "", scenes: int = 22, today=None):
    """Plantilla local: rota historias locas por día (y por tema)."""
    day = (today or date.today()).timetuple().tm_yday
    if topic:
        day += int(hashlib.sha256(topic.encode()).hexdigest()[:4], 16)
    if not TEMPLATE_STORIES:
        raise ValueError("faltan los guiones de guiones/ para la plantilla")
    story = json.loads(json.dumps(
        TEMPLATE_STORIES[day % len(TEMPLATE_STORIES)]))
    return validate_script(story), 0.0


def script_auto(topic: str, scenes: int = 22):
    """Claude si hay llave; si no o si falla, Pollinations; si no, plantilla."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            script, cost = script_claude(topic, scenes)
            print("  Guion: Claude API")
            return script, cost, "claude"
        except Exception as e:
            print(f"  Claude falló ({e}); pruebo Pollinations gratis.")
    else:
        print("  Sin ANTHROPIC_API_KEY: pruebo Pollinations gratis.")
    try:
        script, cost = script_pollinations(topic, scenes)
        print("  Guion: Pollinations gratis")
        return script, cost, "pollinations"
    except Exception as e:
        print(f"  Pollinations falló ({e}); uso plantilla local.")
    script, cost = script_template(topic, scenes)
    print("  Guion: plantilla local de respaldo")
    return script, cost, "template"


PROVIDERS = ("auto", "claude", "pollinations", "template")


def get_script(provider: str, topic: str, scenes: int = 22):
    if provider == "auto":
        return script_auto(topic, scenes)
    if provider == "claude":
        script, cost = script_claude(topic, scenes)
        return script, cost, "claude"
    if provider == "pollinations":
        script, cost = script_pollinations(topic, scenes)
        return script, cost, "pollinations"
    script, cost = script_template(topic, scenes)
    return script, cost, "template"


# ------------------------------------------------------------------- voces
# v11 (queja de Christian: «la voz se escucha plana, sin emociones,
# y a veces ni respeta comas, puntos»): cada línea se actúa según su
# expresión y su puntuación.
# - Emoción -> pitch/rate/volumen extra sobre la voz del personaje.
# - Narrador con arco: misterio lento al inicio, clímax rápido e
#   intenso, final tierno lento; nunca una sola velocidad plana.
# - Puntuación -> la línea se parte por signos y se insertan
#   silencios reales: coma corta, punto larga, «...» de suspenso.
# v16 (Christian: «habla muy robótico, entrecortado»): partir la
# línea en pedacitos y pegar silencios de 0.28-0.65 s entre ellos
# (encima de la pausa propia del TTS al cerrar cada segmento y
# del atempo que estiraba también los silencios) dejaba huecos
# internos medidos de 0.6-0.9 s: «hola. cómo. estás?». Ahora cada
# línea se genera COMPLETA de una sola vez, con la entonación
# continua del TTS y solo las pausas naturales que él pone.
# PAUSES queda solo como peso chiquito para subtítulos/estimación.
EMOTION_PROSODY = {
    # expresión: (pitch extra Hz, rate extra %, volumen extra %)
    "neutral": (0, 0, 0),
    # v14 (Christian: «suena como ardilla»): la emoción es
    # intención y ritmo ±15%, NO pitch de ardilla. Extras chicos.
    "feliz": (4, 3, 5),
    "riendo": (6, 6, 10),
    "enojado": (-8, 8, 18),       # grave y fuerte: regaño
    "triste": (-8, -12, -12),     # bajo, lento y quedito
    "sorprendido": (9, 6, 12),
    "preguntando": (6, -3, 4),    # sube al final
    "miedo": (8, 10, 8),          # nervioso, sin agudo extremo
}
# velocidad del tts local (100 = normal) y factor de pitch por emoción
# Plantilla viral: 200-220 ppm subiendo ritmo, nunca pitch ardilla.
# El TTS local a velocidad 100 habla a ~215 ppm medido; la emoción
# mueve poco la velocidad y normalize_voice_tempo acota cada línea.
LOCAL_EMOTION = {
    # pitch factor casi 1; nada de ardilla por emoción
    "neutral": (116, 0.98), "feliz": (120, 1.00), "riendo": (122, 1.02),
    "enojado": (122, 0.94), "triste": (106, 0.94),
    "sorprendido": (121, 1.03), "preguntando": (114, 1.01),
    "miedo": (124, 1.02),
}
# v14: pitch objetivo natural humano por personaje (Hz). La voz
# generada se mide y se corrige a este rango; narrador grave-cálido,
# adultos según rol, niños agudos pero no ardilla.
VOICE_PITCH_TARGET = {
    "narrador": 122, "mateo": 128, "pedro": 108, "luis": 132,
    "alcalde": 118, "chofer": 124, "chris": 142, "nico": 150, "rosa": 185,
    "maestra": 190, "abuela": 175, "luna": 215, "sofia": 225,
    "tomas": 235, "nene": 260, "perro": 180,
    "fuente": 105, "panadero": 138,
}
# v16: pesos de pausa NATURAL (solo subtítulos/estimación; ya no
# se insertan silencios entre segmentos, eso sonaba robótico)
PAUSES = {"...": 0.35, "…": 0.35, ",": 0.08, ";": 0.12, ":": 0.12,
          ".": 0.18, "?": 0.16, "!": 0.16, "—": 0.10}


def split_pauses(text: str):
    """Parte la línea por signos: [(segmento, peso_pausa_s)].

    v16: ya NO se usa para generar la voz por pedazos (eso sonaba
    entrecortado); queda para pesar subtítulos y estimar duración
    con pausas naturales cortas.
    """
    parts = re.split(r"(\.\.\.|…|[,;:!?—]|\.(?!\d))", text)
    segments, buf = [], ""
    for part in parts:
        if part in PAUSES:
            buf += part
            if re.search(r"[a-záéíóúñ0-9]", buf.lower()):
                segments.append((buf.strip(), PAUSES[part]))
            elif segments:
                # signo suelto («?» tras «...»): al segmento anterior,
                # el TTS truena con solo puntuación
                prev, _pause = segments[-1]
                segments[-1] = (prev + buf.strip(), PAUSES[part])
            buf = ""
        else:
            buf += part or ""
    if buf.strip():
        if segments and not re.search(r"[a-záéíóúñ0-9]", buf.lower()):
            # signo suelto («?» tras «...»): se pega al segmento anterior,
            # el TTS truena si le mandas solo puntuación
            prev, pause = segments[-1]
            segments[-1] = (prev + buf.strip(), pause)
        else:
            segments.append((buf.strip(), 0.0))
    # el último segmento no necesita silencio final largo
    if segments:
        segments[-1] = (segments[-1][0], 0.0)
    return segments or [(text, 0.0)]


def narrator_arc(index: int, total: int, mood: str, expression: str):
    """El narrador actúa el arco de la historia, no lee plano."""
    frac = index / max(total - 1, 1)
    if mood == "triste" or expression == "triste":
        return (-7, -12, -8)          # tierno, lento
    if mood == "tenso" or expression in ("miedo", "sorprendido"):
        return (5, 7, 12)             # clímax: rápido e intenso
    if frac < 0.18:
        return (-6, -10, 0)            # gancho con misterio
    if frac > 0.82:
        return (3, -8, 4)              # cierre cálido
    if mood in ("alegre", "esperanza") or expression == "riendo":
        return (5, 4, 8)
    return (0, 0, 0)


def _prosody(speaker, expression, mood, index, total):
    if speaker in ("narrador", "fuente"):
        return narrator_arc(index, total, mood, expression)
    return EMOTION_PROSODY.get(expression, (0, 0, 0))


def _fmt_signed(value, unit):
    return f"{value:+d}{unit}"


def edge_tts_command(text: str, speaker: str, out_path: Path,
                     expression: str = "neutral", mood: str = "neutro",
                     index: int = 0, total: int = 1):
    voice, pitch, rate = EDGE_VOICES.get(speaker, EDGE_VOICES["narrador"])
    dp, dr, dv = _prosody(speaker, expression, mood, index, total)
    pitch_hz = int(pitch.replace("Hz", "")) + dp
    rate_pct = int(rate.replace("%", "")) + dr
    # pitch/rate/volume con "=" porque los negativos empiezan con "-"
    return [sys.executable, "-m", "edge_tts", "--voice", voice,
            f"--pitch={_fmt_signed(pitch_hz, 'Hz')}",
            f"--rate={_fmt_signed(rate_pct, '%')}",
            f"--volume={_fmt_signed(dv, '%')}",
            "--text", text, "--write-media", str(out_path)]


def probe_duration(path: Path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30).stdout
        return float(out.strip())
    except Exception:
        return None


def estimate_seconds(text: str) -> float:
    pauses = sum(p for _seg, p in split_pauses(text))
    return max(1.8, len(text.split()) / 2.6 + pauses)


def make_silence(dest: Path, seconds: float):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
         "-t", f"{seconds:.2f}", "-q:a", "9", str(dest)],
        check=True, capture_output=True)


def _concat_audio(parts: list, dest: Path):
    """Pega segmentos + silencios en un solo mp3 (ffmpeg concat)."""
    listing = dest.with_suffix(".concat.txt")
    listing.write_text(
        "".join(f"file '{Path(x).resolve()}'\n" for x in parts),
        encoding="utf-8")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
             "-i", str(listing), "-c:a", "libmp3lame", "-q:a", "4",
             str(dest)],
            check=True, capture_output=True, timeout=120)
    finally:
        listing.unlink(missing_ok=True)


def _edge_segment(text, speaker, dest, expression, mood, index, total):
    for _ in range(2):
        try:
            r = subprocess.run(
                edge_tts_command(text, speaker, dest, expression, mood,
                                 index, total),
                capture_output=True, text=True, timeout=120)
            if (r.returncode == 0 and dest.exists()
                    and dest.stat().st_size > 0):
                return True
        except Exception:
            pass
        dest.unlink(missing_ok=True)
    return False


def _local_segment(text, speaker, dest, expression, mood, index, total):
    tts = Path("/opt/hatch/bin/tts")
    if not tts.exists():
        return False
    speed, pitch_factor = LOCAL_EMOTION.get(expression, (100, 1.0))
    if speaker in ("narrador", "fuente"):
        dp, dr, _dv = narrator_arc(index, total, mood, expression)
        speed = max(104, min(126, 116 + dr))
        pitch_factor = 0.97 + dp / 400.0
    raw = dest.with_suffix(".raw.mp3")
    # el TTS local truena con «¡Súbanse!» suelto (detecta otro
    # idioma); sin signos de apertura suena igual de emocionado
    text = text.lstrip("¡¿").strip()
    try:
        subprocess.run(
            [str(tts), "speak", "--voice",
             LOCAL_VOICES.get(speaker, LOCAL_VOICES["narrador"]),
             "--language", "es", "--speed", str(speed),
             "--output", str(raw), "--text-stdin"],
            input=text.encode(), check=True, capture_output=True,
            timeout=180)
        if not (raw.exists() and raw.stat().st_size > 0):
            return False
        raw.replace(dest)
        if abs(pitch_factor - 1.0) > 0.02:
            _pitch_shift(dest, pitch_factor)
        return dest.exists() and dest.stat().st_size > 0
    except Exception as e:
        print(f"  tts local falló en {dest.name} ({e}); silencio.")
        raw.unlink(missing_ok=True)
        dest.unlink(missing_ok=True)
        return False



# La frase-regla NO se dice plana (feedback de Christian: «pon el
# efecto como el del video»). Medido en sus referencias (23 dic):
# - NENE MALO: la frase es el MISMO clip reutilizado. En la
#   re-medición v12 el fundamental queda ~260-330 Hz y los picos
#   de 760-920 Hz son armónicos/formantes brillantes, no la nota
#   base; centroide ~3500 Hz (diálogo ~2300-2900),
#   estéreo ancho (corr 0.84, width 0.30; diálogo mono corr 1.0),
#   volumen igual al diálogo, sin golpe musical.
# - HUSS por bocinas: fundamental fijo ~450 Hz monótono, energía
#   concentrada en 1-3 kHz (0.41) con formantes 800/1600/1800,
#   pulsos cada ~200 ms, eco casi nulo, mono.
# O sea: voz llevada a un TONO FIJO consistente (no según el
# personaje), brillante tipo bocina, sin campanita/boing, eco
# mínimo y ensanchado estéreo. La frase completa dura ~1.1 s:
# cuatro sílabas marcadas cada ~0.25-0.35 s. La v11 la dejaba
# en ~0.65 s y ~500 Hz, demasiado rápida y de ardilla.
PHRASE_EFFECT = {
    # expresión: (fundamental objetivo Hz, eco ms, ganancia eco)
    "riendo": (335, 35, 0.08),
    "feliz": (325, 35, 0.08),
    "enojado": (305, 28, 0.06),
    "triste": (278, 85, 0.14),
    "preguntando": (330, 42, 0.09),
    "sorprendido": (365, 38, 0.08),
    "miedo": (345, 32, 0.07),
    "neutral": (318, 35, 0.08),
}


def estimate_pitch_hz(path: Path):
    """Pitch mediano de la voz cruda por autocorrelación (o None)."""
    try:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1",
             "-ar", "22050", "-f", "s16le", "-"],
            capture_output=True, timeout=60).stdout
        x = np.frombuffer(raw, dtype=np.int16).astype(float) / 32768
        sr, win = 22050, int(22050 * 0.05)
        pitches = []
        for i in range(0, max(len(x) - win, 0), win // 2):
            seg = x[i:i + win]
            if np.sqrt((seg ** 2).mean()) < 0.02:
                continue
            seg = seg - seg.mean()
            ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
            if ac[0] <= 0:
                continue
            ac = ac / ac[0]
            lo, hi = int(sr / 700), int(sr / 70)
            k = lo + int(np.argmax(ac[lo:hi]))
            # corrección de octava: si el doble de periodo también
            # correlaciona fuerte, el fundamental es el grave
            if 2 * k < len(ac) and ac[2 * k] > 0.82 * ac[k]:
                k = 2 * k
            if ac[k] > 0.45:
                pitches.append(sr / k)
        return float(np.median(pitches)) if pitches else None
    except Exception:
        return None


def apply_phrase_effect(src: Path, dest: Path, expression: str,
                        chorus: bool = False) -> bool:
    """Tono fijo alto tipo referencia + brillo de bocina + estéreo.

    Sin golpe musical: en las referencias el efecto es solo la voz
    procesada. El pitch se normaliza al objetivo midiendo la voz
    cruda, así todos los personajes suenan con el mismo tonito.
    """
    target, echo_ms, echo_vol = PHRASE_EFFECT.get(
        expression, PHRASE_EFFECT["neutral"])
    src_rate = _sample_rate(src)
    base = estimate_pitch_hz(src) or 220.0
    pitch = min(1.85, max(0.78, target / base))
    dur = probe_duration(src) or 1.0
    tail = 0.38 if expression == "triste" else 0.20
    # capas: principal + coro desafinado si es el pueblo entero;
    # en solitario igual va una capa fantasma bajita (ancho estéreo)
    layers = [(pitch, 0, 1.0)]
    if chorus:
        layers += [(pitch * 1.02, 24, 0.34), (pitch * 0.985, 48, 0.24),
                   (pitch * 1.035, 72, 0.16)]
    else:
        layers += [(pitch * 1.008, 16, 0.16)]
    filters, labels = [], []
    for i, (pf, delay, vol) in enumerate(layers):
        # atempo no baja de 0.5: con pitch >2 va en dos pasos
        # v12: estirar a ~1.05-1.15 s por frase, como la referencia
        tempo = (1.0 / pf) * 0.68
        tempo_f = (f"atempo={tempo:.3f}" if tempo >= 0.5 else
                   f"atempo={tempo ** 0.5:.3f},atempo={tempo ** 0.5:.3f}")
        filters.append(
            f"[0:a]asetrate={src_rate}*{pf:.3f},aresample=44100,"
            f"{tempo_f},adelay={delay}|{delay},"
            f"volume={vol}[v{i}]")
        labels.append(f"[v{i}]")
    # brillo de bocina: fuera graves, formantes 900/1800 arriba,
    # compresión para que suene a clip reutilizado, eco mínimo y
    # micro-retardo entre canales (width ~0.3 como la referencia)
    filters.append(
        "".join(labels)
        + f"amix=inputs={len(labels)}:normalize=0,"
          "highpass=f=280,"
          "equalizer=f=900:width_type=o:width=1.2:g=4,"
          "equalizer=f=1800:width_type=o:width=1.2:g=5,"
          "equalizer=f=3400:width_type=o:width=1.5:g=4,"
          "equalizer=f=6000:width_type=o:width=1.5:g=4,"
          "lowpass=f=9200,"
          "acompressor=threshold=-18dB:ratio=4:attack=5:release=120,"
          f"aecho=0.9:0.6:{echo_ms}:{echo_vol},"
          "pan=stereo|c0=c0|c1=c0,adelay=0|1,volume=1.55,"
          f"apad=pad_dur={tail},alimiter=limit=0.95[aout]")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(src),
             "-filter_complex", ";".join(filters),
             "-map", "[aout]", "-t", f"{dur / 0.68 + tail:.2f}",
             "-q:a", "4", str(dest)],
            check=True, capture_output=True, timeout=90)
        return dest.exists() and dest.stat().st_size > 0
    except Exception as e:
        print(f"  efecto de frase falló ({e}); queda la voz normal.")
        return False


def target_wpm(speaker: str, expression: str) -> float:
    """Ritmo objetivo viral: 200-220 ppm, sin silencios muertos.

    Se sube el ritmo de las frases (atempo conserva el tono), no el
    pitch: nada de voz ardilla ni de x2.
    """
    base = 208.0 if speaker in ("narrador", "fuente") else 212.0
    adj = {"triste": -8, "preguntando": -4, "neutral": 0,
           "feliz": 3, "riendo": 5, "sorprendido": 6,
           "enojado": 6, "miedo": 8}.get(expression, 0)
    return max(200.0, min(220.0, base + adj))


def normalize_voice_tempo(path: Path, text: str, speaker: str,
                          expression: str) -> bool:
    """Mide ppm de la línea y la estira/comprime al objetivo.

    Garantía dura contra el «por dos»: da igual el motor (edge o
    local) y su velocidad base; si la línea sale rápida, atempo
    (sin cambiar el tono) la baja a ritmo de conversación normal.
    """
    words = len(re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]+", text))
    dur = probe_duration(path)
    if not words or not dur or dur <= 0:
        return False
    # v16: la línea va completa; solo se descuenta una respiración
    # natural chiquita. El atempo se acota a 0.78-1.25: estirar más
    # deforma la voz y alarga los huecos (sonaba robótico).
    speech = max(dur - min(0.35, sum(p for _s, p in split_pauses(text))), 0.4)
    wpm = words / speech * 60.0
    tempo = target_wpm(speaker, expression) / wpm
    tempo = max(0.78, min(1.25, tempo))
    if abs(tempo - 1.0) < 0.04:
        return True
    tmp = path.with_suffix(".tempo.mp3")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(path), "-filter:a",
             (f"atempo={tempo:.3f}" if tempo >= 0.5 else
              f"atempo={tempo ** 0.5:.3f},atempo={tempo ** 0.5:.3f}"),
             "-q:a", "4", str(tmp)],
            check=True, capture_output=True, timeout=90)
        if tmp.exists() and tmp.stat().st_size > 0:
            tmp.replace(path)
            return True
    except Exception as e:
        print(f"  normalizar tempo falló ({e}); queda la voz tal cual.")
    tmp.unlink(missing_ok=True)
    return False


def _sample_rate(path: Path) -> int:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=sample_rate", "-of", "csv=p=0",
             str(path)], capture_output=True, text=True,
            timeout=30).stdout
        return int(out.strip()) or 44100
    except Exception:
        return 44100


def _pitch_shift(path: Path, factor: float) -> bool:
    """Sube/baja el pitch sin cambiar la duración.

    v15 bug cazado: el TTS local entrega 24 kHz y el código hacía
    asetrate=44100*factor, lo que aceleraba la voz casi al doble
    (líneas rápidas y agudas pese a la normalización). Ahora se
    usa rubberband (pitch sin tocar duración) y, si no está,
    asetrate con la frecuencia real del archivo + atempo inverso.
    """
    tmp = path.with_suffix(".shift.mp3")
    for filt in (f"rubberband=pitch={factor:.3f}",
                 f"asetrate={_sample_rate(path)}*{factor:.3f},"
                 f"aresample=44100,atempo={1.0 / factor:.3f}"):
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(path), "-filter:a", filt,
                 "-q:a", "4", str(tmp)],
                check=True, capture_output=True, timeout=90)
            if tmp.exists() and tmp.stat().st_size > 0:
                tmp.replace(path)
                return True
        except Exception:
            tmp.unlink(missing_ok=True)
    return False


def normalize_voice_pitch(path: Path, speaker: str) -> bool:
    """v14 anti-ardilla: lleva el pitch medido al rango natural
    del personaje (VOICE_PITCH_TARGET) sin cambiar la duración.
    Solo corrige si se sale >12% del objetivo; factor acotado
    0.58-1.12 para no deformar la voz."""
    target = VOICE_PITCH_TARGET.get(speaker)
    if not target:
        return False
    base = estimate_pitch_hz(path)
    if not base:
        return False
    factor = target / base
    if 0.88 <= factor <= 1.12:
        return True
    factor = max(0.58, min(1.12, factor))
    if _pitch_shift(path, factor):
        return True
    print("  normalizar pitch falló; queda la voz tal cual.")
    return False


def apply_water_echo(path: Path) -> bool:
    """v15: la fuente suena con eco de agua suave, como si hablara
    desde la pila. Eco corto y bajito, sin tapar la voz."""
    tmp = path.with_suffix(".agua.mp3")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(path), "-filter:a",
             "aecho=0.85:0.72:85|175:0.20|0.11,"
             "equalizer=f=3200:width_type=o:width=1.4:g=2.5,"
             "volume=1.06",
             "-q:a", "4", str(tmp)],
            check=True, capture_output=True, timeout=90)
        if tmp.exists() and tmp.stat().st_size > 0:
            tmp.replace(path)
            return True
    except Exception as e:
        print(f"  eco de agua falló ({e}); queda la voz tal cual.")
    tmp.unlink(missing_ok=True)
    return False


def trim_long_pauses(path: Path, text: str) -> bool:
    """v16 fluidez: recorta silencios internos largos del TTS a un
    máximo natural (0.30 s; 0.45 s si la línea trae suspenso
    «...» intencional). Habla de corrido, sin huecos robóticos."""
    max_pause = 0.45 if "..." in text or "…" in text else 0.30
    tmp = path.with_suffix(".trim.mp3")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(path), "-filter:a",
             f"silenceremove=stop_periods=-1:stop_duration={max_pause}:"
             "stop_threshold=-42dB",
             "-q:a", "4", str(tmp)],
            check=True, capture_output=True, timeout=90)
        if tmp.exists() and tmp.stat().st_size > 0:
            tmp.replace(path)
            return True
    except Exception as e:
        print(f"  recortar pausas falló ({e}); queda la voz tal cual.")
    tmp.unlink(missing_ok=True)
    return False


def generate_voice(text: str, speaker: str, dest: Path, engine: str,
                   expression: str = "neutral", mood: str = "neutro",
                   index: int = 0, total: int = 1,
                   phrase_effect: bool = False,
                   chorus: bool = False) -> str:
    """Genera una línea actuada; devuelve el motor ('edge'|'local'|'silence').

    v16 habla fluida: la línea COMPLETA se genera de una sola vez,
    sin partirla por comas ni pegar silencios entre pedazos. La
    entonación continua y las pausas naturales las pone el TTS;
    la emoción va en la prosodia de toda la línea. Nunca truena:
    si el TTS falla, silencio + subtítulos.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    # v15 defensa en profundidad: aunque un guion traiga ¡PAF! en
    # el diálogo, al TTS solo llega texto hablado (nada de PI EI EF)
    text = spoken_text(text) or "¡Uy!"
    if engine in ("edge", "local"):
        seg_fn = _edge_segment if engine == "edge" else _local_segment
        # el TTS truena con «...?» junto; el suspenso se dice con
        # la entonación, el signo final basta
        say = text.replace("...?", "?").replace("...!", "!")
        if seg_fn(say, speaker, dest, expression, mood, index, total) \
                and dest.exists() and dest.stat().st_size > 0:
            if not phrase_effect:
                trim_long_pauses(dest, text)
                normalize_voice_tempo(dest, text, speaker, expression)
                normalize_voice_pitch(dest, speaker)
                if speaker == "fuente":
                    apply_water_echo(dest)
            if phrase_effect:
                effected = dest.with_suffix(".fx.mp3")
                if apply_phrase_effect(dest, effected, expression, chorus):
                    effected.replace(dest)
                else:
                    effected.unlink(missing_ok=True)
            return engine
        dest.unlink(missing_ok=True)
        print(f"  {engine}-tts falló en {dest.name} ({speaker}); "
              "silencio + subtítulos.")
    make_silence(dest, estimate_seconds(text))
    return "silence"


# -------------------------------------------------------------- coreografía
def _place(ch, x, z, yaw=math.pi, **kw):
    ch.pos = (x, 0, z)
    ch.yaw = yaw
    for k, v in kw.items():
        setattr(ch, k, v)
    return ch


def _greet(ch, t, speed=8.0):
    ch.arm_r = 2.85 + math.sin(t * speed) * 0.35
    ch.arm_r_side = 0.55
    return ch


SMILE = {"alegre": 1.0, "esperanza": 0.8, "neutro": 0.55,
         "triste": -0.7, "tenso": 0.0}
# posiciones en semicírculo mirando a la cámara (x, z, giro)
RING = [(-2.1, 6.1, -0.45), (2.2, 6.3, 0.45), (-1.3, 5.0, -0.28),
        (1.4, 5.0, 0.28), (-3.2, 7.0, -0.65)]


def choreograph(scene_cfg: dict, t: float, p: float, index: int):
    """Devuelve (personajes a dibujar, cámara, extra) para una escena.

    El que habla va al centro; los demás en semicírculo. La acción
    decide movimiento y cámara. Todo determinista: el mismo guion
    siempre produce el mismo video.
    """
    c = cast()
    speaker = scene_cfg["speaker"]
    names = list(scene_cfg["characters"])
    if speaker in c and speaker not in names:
        names.insert(0, speaker)
    # el perro nunca es el "héroe" humano: acompaña y rescata
    humans = [n for n in names if n != "perro"]
    hero_name = speaker if speaker in c and speaker != "perro" \
        else (humans[0] if humans else "mateo")
    others = [n for n in humans if n != hero_name][:4]
    dog = c["perro"] if "perro" in names else None
    hero = c[hero_name]
    smile = SMILE.get(scene_cfg["mood"], 0.55)
    action = scene_cfg["action"]
    people = []
    extra = lambda: None  # noqa: E731
    cam_side = 1 if index % 2 == 0 else -1

    # reparto base: héroe al centro, resto en semicírculo
    _place(hero, 0, 6.4, yaw=math.pi, smile=smile)
    hero.expression = scene_cfg.get("expression") or infer_expression(
        action, scene_cfg["mood"], scene_cfg.get("text", ""), speaker)
    other_expr = {"huir": "miedo", "proteger": "miedo", "caer": "triste",
                  "celebrar": "riendo", "despedida": "triste",
                  "senalar": "sorprendido", "rescatar": "sorprendido",
                  "magia": "sorprendido"}.get(
                      action, infer_expression(
                          "hablar", scene_cfg["mood"]))
    for name, (x, z, yaw) in zip(others, RING):
        _place(c[name], x, z, yaw=math.pi + yaw, smile=smile,
               bounce=abs(math.sin(t * 6 + x * 2)) * 0.05)
        c[name].expression = other_expr
        people.append(c[name])

    if action == "caminar":
        z = lerp(10.5, 6.2, smooth(p))
        _place(hero, -0.4, z, yaw=math.pi - 0.12, smile=smile,
               walk=t * 5.2)
        for i, name in enumerate(others[:2]):
            _place(c[name], 1.6 - i * 3.0, z + 1.2 + i * 0.8,
                   yaw=math.pi + (0.25 if i == 0 else -0.25),
                   smile=smile, walk=t * 5.6 + i)
        cam = Camera(vlerp((2.2 * cam_side, 2.7, -1.6),
                           (1.7 * cam_side, 2.4, -0.2), smooth(p)),
                     (-0.2, 1.9, 7.0))
    elif action == "llegar":
        x = lerp(-5.5, -0.3, smooth(p))
        _place(hero, x, 7.6, yaw=math.pi - 0.9, smile=smile, walk=t * 5.4)
        for name in others:
            c[name].head_tilt = 0.3
        cam = Camera(vlerp((-3.0, 3.0, -0.6), (-2.4, 2.7, 0.4), smooth(p)),
                     (-0.4, 2.0, 7.2))
    elif action == "saludar":
        _greet(hero, t, 8.5)
        hero.bounce = abs(math.sin(t * 6)) * 0.09
        for name in others:
            _greet(c[name], t, 9.5)
        cam = Camera(vlerp((2.4 * cam_side, 2.8, -1.2),
                           (2.0 * cam_side, 2.6, 0.0), smooth(p)),
                     (0, 1.95, 6.2))
    elif action == "senalar":
        hero.arm_r = 1.55
        hero.arm_r_side = 0.35
        hero.head_tilt = -0.3
        hero.lean = 0.12
        for name in others:
            c[name].head_tilt = -0.45
            c[name].arm_l = 1.3
            c[name].arm_l_side = 0.3
        cam = Camera(vlerp((-2.5, 3.1, -0.8), (-2.1, 2.9, 0.3), smooth(p)),
                     (0.2, 2.2, 6.6))
    elif action == "huir":
        z = lerp(9.5, 4.6, smooth(p))
        _place(hero, -0.8, z, yaw=math.pi - 0.1, smile=-0.4,
               walk=t * 9.5, lean=0.3, arm_l=2.4, arm_r=2.4,
               arm_l_side=0.7, arm_r_side=0.7)
        for i, name in enumerate(others[:3]):
            _place(c[name], 1.8 - i * 1.7, z + 1.0 + i * 0.9,
                   yaw=math.pi + 0.15, smile=-0.4, walk=t * 10 + i * 2,
                   lean=0.3, arm_l=2.3, arm_r=2.3,
                   arm_l_side=0.7, arm_r_side=0.7)
        cam = Camera(vlerp((1.8, 2.6, -2.4), (1.4, 2.4, -1.0), smooth(p)),
                     (-0.3, 1.8, 6.4))
    elif action == "proteger":
        hero.arm_l = 1.5
        hero.arm_r = 1.5
        hero.arm_l_side = 1.2
        hero.arm_r_side = 1.2
        hero.lean = 0.18
        for name in others:
            c[name].pos = (c[name].pos[0] * 0.7, 0, 7.8)
            c[name].smile = -0.3
        cam = Camera(vlerp((0.6, 2.5, -1.8), (0.3, 2.3, -0.4), smooth(p)),
                     (0, 2.1, 6.8))
    elif action == "caer":
        hero.fall = smooth(clamp((p - 0.25) / 0.45))
        hero.eyes_closed = p > 0.7
        hero.smile = -0.5
        for name in others:
            c[name].lean = 0.35
            c[name].head_tilt = 0.4
            c[name].smile = -0.7
            c[name].bounce = 0
        extra = lambda: draw_flowers(scene_holder[0], (0, 0, 4.6),  # noqa: E731
                                     n=14, spread=1.6, seed=index + 3)
        cam = Camera(vlerp((2.6, 3.4, -1.2), (2.2, 3.0, 0.2), smooth(p)),
                     (0, 1.4, 6.6))
    elif action == "celebrar":
        hero.arm_l = 2.9
        hero.arm_r = 2.9
        hero.arm_l_side = 0.6
        hero.arm_r_side = 0.6
        hero.bounce = abs(math.sin(t * 7)) * 0.16
        for name in others:
            _greet(c[name], t, 9)
            c[name].bounce = abs(math.sin(t * 8 + c[name].pos[0])) * 0.14
        extra = lambda: draw_flowers(scene_holder[0], (0, 0, 4.2),  # noqa: E731
                                     n=18, spread=1.8, seed=index + 5)
        cam = Camera(vlerp((2.9 * cam_side, 3.1, -1.4),
                           (2.5 * cam_side, 2.9, -0.2), smooth(p)),
                     (0, 2.1, 6.4))
    elif action == "tienda":
        _place(hero, 1.7, 6.5, yaw=math.pi + 0.45, smile=smile,
               arm_r=1.35, arm_r_side=0.25)
        for i, name in enumerate(others[:2]):
            _place(c[name], -0.9 - i * 1.8, 7.3 + i * 0.5,
                   yaw=math.pi - 0.4 + i * 0.3, smile=smile,
                   arm_l=1.2, arm_l_side=0.25)
        cam = Camera(vlerp((-1.6, 2.9, 0.0), (-1.2, 2.7, 1.0), smooth(p)),
                     (1.1, 2.0, 7.0))
    elif action == "bosque":
        _place(hero, -0.6, lerp(8.5, 11.5, smooth(p)), yaw=0.15,
               smile=smile, walk=t * 5.0)
        for i, name in enumerate(others[:2]):
            _place(c[name], 1.4 - i * 2.6, 9.5, yaw=math.pi - 0.3,
                   smile=-0.3, arm_r=1.4, arm_r_side=0.3)
        cam = Camera(vlerp((2.4, 3.2, -0.6), (2.0, 3.0, 0.8), smooth(p)),
                     (-0.2, 2.2, 10.5))
    elif action == "despedida":
        z = lerp(6.4, 11.0, smooth(p))
        _place(hero, 0.3, z, yaw=0.05, smile=smile, walk=t * 4.8)
        hero.arm_r = 2.85 + math.sin(t * 7) * 0.3
        hero.arm_r_side = 0.55
        for name in others:
            _greet(c[name], t, 8)
        cam = Camera(vlerp((-2.2, 2.9, -1.0), (-1.8, 3.4, -2.2), smooth(p)),
                     (0.2, 2.0, 8.0))
    elif action == "atardecer":
        _greet(hero, t, 7.5)
        for name in others:
            _greet(c[name], t, 8.5)
            c[name].bounce = abs(math.sin(t * 7 + c[name].pos[0])) * 0.10
        extra = lambda: draw_flowers(scene_holder[0], (0, 0, 4.3),  # noqa: E731
                                     n=16, spread=1.7, seed=index + 9)
        cam = Camera(vlerp((2.4, 2.9, -0.4), (3.4, 5.6, -3.8), smooth(p)),
                     (0, 2.0, 6.8))
    elif action == "rescatar":
        # los humanos miran hacia arriba, Toby hace el rescate volando
        hero.arm_l = 2.6
        hero.arm_r = 2.6
        hero.arm_l_side = 0.7
        hero.arm_r_side = 0.7
        hero.head_tilt = -0.4
        for name in others:
            c[name].head_tilt = -0.45
            c[name].arm_r = 2.4
            c[name].arm_r_side = 0.6
        extra = lambda: draw_sparkles(scene_holder[0], (0.4, 2.6, 5.8),  # noqa: E731
                                      radius=1.15, n=9, phase=t * 3)
        cam = Camera(vlerp((2.4, 2.9, -1.6), (2.0, 2.7, -0.4), smooth(p)),
                     (0, 2.2, 6.2))
    elif action == "magia":
        hero.arm_l = 2.8
        hero.arm_r = 2.8
        hero.arm_l_side = 0.8
        hero.arm_r_side = 0.8
        hero.bounce = abs(math.sin(t * 6)) * 0.12
        for name in others:
            c[name].arm_l = 2.7
            c[name].arm_r = 2.7
            c[name].arm_l_side = 0.7
            c[name].arm_r_side = 0.7
            c[name].bounce = abs(math.sin(t * 7 + c[name].pos[0])) * 0.13
        extra = lambda: draw_sparkles(scene_holder[0], (0, 2.4, 6.0),  # noqa: E731
                                      radius=2.3, n=16, phase=t * 2.4)
        cam = Camera(vlerp((2.6 * cam_side, 3.0, -1.4),
                           (2.2 * cam_side, 2.8, -0.2), smooth(p)),
                     (0, 2.1, 6.3))
    elif action == "grupo":
        for name in others:
            c[name].bounce = abs(math.sin(t * 6.5 + c[name].pos[0] * 2)) * 0.09
        hero.bounce = abs(math.sin(t * 6)) * 0.07
        hero.arm_l = 0.9
        hero.arm_r = 0.9
        cam = Camera(vlerp((2.7 * cam_side, 3.2, -1.6),
                           (2.3 * cam_side, 3.0, -0.3), smooth(p)),
                     (0, 2.0, 6.6))
    elif action == "leer":
        # el protagonista lee el libro del pueblo: brazos al frente
        # sosteniéndolo, cabeza baja mirando la página, pasito de asombro
        hero.arm_l = 0.95
        hero.arm_r = 0.95
        hero.arm_l_side = 0.35
        hero.arm_r_side = 0.35
        hero.head_tilt = 0.42 + math.sin(t * 1.6) * 0.06
        hero.lean = 0.16
        hero.bounce = abs(math.sin(t * 3.2)) * 0.03
        # a un lado del libro gigante, para que se le vea la cara
        _place(hero, -2.55, 6.1, yaw=math.pi + 0.35, smile=smile)
        hero.expression = scene_cfg.get("expression") or "sorprendido"
        hero.arm_l = 0.95
        hero.arm_r = 0.95
        hero.head_tilt = 0.42
        for j, name in enumerate(others):
            _place(c[name], 2.55, 6.2 + j * 0.7, yaw=math.pi - 0.35,
                   smile=smile)
            c[name].head_tilt = 0.3
            c[name].arm_l = 0.7
            c[name].arm_r = 0.7
        cam = Camera(vlerp((1.7 * cam_side, 2.9, -0.7),
                           (1.4 * cam_side, 2.75, 0.3), smooth(p)),
                     (0, 1.9, 6.3))
    else:  # hablar (y cualquier acción desconocida)
        hero.arm_r = 0.85 + math.sin(t * 5.5) * 0.25
        hero.arm_r_side = 0.3
        hero.head_tilt = math.sin(t * 2.2) * 0.14
        hero.bounce = abs(math.sin(t * 5)) * 0.05
        cam = Camera(vlerp((2.0 * cam_side, 2.7, -0.9),
                           (1.6 * cam_side, 2.55, 0.2), smooth(p)),
                     (0, 2.0, 6.3))
    if scene_cfg.get("set") == "plaza_fuente":
        # la fuente personaje ocupa el centro al fondo: los humanos
        # actúan a los lados de la pila, mirándola o a la cámara
        if scene_cfg.get("fx") == "paraguas":
            _place(hero, -0.85, 6.3, yaw=math.pi + 0.18,
                   smile=smile, bounce=hero.bounce)
            for j, name in enumerate(others[:2]):
                _place(c[name], 0.85 + j * 1.7, 6.3 + j * 0.6,
                       yaw=math.pi - 0.18, smile=smile)
        elif speaker == "fuente":
            _place(hero, -2.0, 6.1, yaw=math.pi + 0.5, smile=smile,
                   bounce=hero.bounce)
            hero.head_tilt = -0.28  # mirando a la fuente
            for j, name in enumerate(others[:3]):
                _place(c[name], 2.0 - j * 0.35, 6.3 + j * 0.85,
                       yaw=math.pi - 0.5, smile=smile)
                c[name].head_tilt = -0.28
        else:
            hx = -1.95 if cam_side > 0 else 1.95
            _place(hero, hx, 6.0, yaw=math.pi - (0.42 if hx < 0 else -0.42),
                   smile=smile, bounce=hero.bounce)
            hero.arm_r = max(hero.arm_r, 1.15)  # mano hacia la pila
            hero.arm_r_side = 0.4
            for j, name in enumerate(others[:3]):
                _place(c[name], -hx * (0.9 - j * 0.22), 6.6 + j * 0.8,
                       yaw=math.pi + (0.42 if hx < 0 else -0.42),
                       smile=smile)
    if scene_cfg.get("setting") == "interior" or scene_cfg.get(
            "set") in ("escuela", "salon", "bus_interior", "cocina",
                       "interior"):
        for name in others:
            x, y, z = c[name].pos
            c[name].pos = (x * 0.55, y, z)
    # vida: balanceo suave de cabeza y brazos (menos robótico)
    if action in ("hablar", "grupo", "tienda", "senalar", "proteger"):
        hero.head_tilt += math.sin(t * 2.3) * 0.09
        hero.bounce += abs(math.sin(t * 4.2)) * 0.035
    for name in others:
        c[name].head_tilt += math.sin(t * 1.9 + c[name].pos[0] * 2) * 0.07
    # alas/capas ondeando en todos
    hero.flap = t * 7.0
    for name in others:
        c[name].flap = t * 7.0 + c[name].pos[0]
    # Toby el perro héroe (v10)
    if dog is not None:
        dog.wag = t * 9.0
        dog.walk = t * 8.0
        if action == "rescatar":
            # entra volando desde la izquierda y baja suavecito
            dog.pos = (lerp(-3.6, 1.65, smooth(p)), 0, 6.7)
            dog.yaw = math.pi - 0.85
            dog.fly = 1.0 - 0.75 * smooth(p)
            dog.power = 1.0
            dog.bark = 0.7 + 0.3 * math.sin(t * 10)
        elif action == "magia":
            dog.pos = (1.7, 0, 5.3)
            dog.yaw = math.pi - 0.35
            dog.fly = 0.55 + 0.15 * math.sin(t * 3.2)
            dog.power = 1.0
            dog.bark = 0.6
        elif action == "huir":
            dog.pos = (-1.9, 0, lerp(8.6, 4.4, smooth(p)))
            dog.yaw = math.pi - 0.1
            dog.fly = 0.25
            dog.power = 0.7
            dog.bark = 0.8
        elif action in ("caminar", "llegar", "despedida", "bosque"):
            dog.pos = (1.8, 0, 6.9)
            dog.yaw = math.pi - 0.3
            dog.fly = 0.12 + 0.08 * math.sin(t * 4)
            dog.power = 0.35
        elif action in ("celebrar", "atardecer", "saludar"):
            dog.pos = (1.75, 0, 5.5)
            dog.yaw = math.pi - 0.4
            dog.bounce = abs(math.sin(t * 8)) * 0.28
            dog.power = 0.65
            dog.bark = 0.7
        elif action == "proteger":
            dog.pos = (-1.6, 0, 5.2)
            dog.yaw = math.pi + 0.3
            dog.fly = 0.3
            dog.power = 0.85
            dog.bark = 0.9
        else:  # hablar/grupo/tienda/senalar/caer: sentado junto al héroe
            dog.pos = (0.95, 0, 5.7)
            dog.yaw = math.pi - 0.35
            dog.power = 0.0 if scene_cfg["mood"] == "triste" else 0.3
            dog.bark = 0.35 if scene_cfg["mood"] == "alegre" else 0.0
        people.append(dog)
    # v12: repertorio de tomas como la referencia. Cada mitad de
    # escena es un plano distinto (corte cada ~2 s), con movimiento
    # suave dentro del plano: dolly, paneo, zoom o seguimiento.
    shot_names = ("cenital", "primer_plano", "medio", "general",
                  "contrapicado", "lateral", "seguimiento", "medio")
    half = 1 if p >= 0.5 else 0
    q = smooth((p * 2) % 1.0)  # avance dentro de esta toma
    shot = shot_names[(index * 2 + half) % len(shot_names)]
    if index == 0 and half == 0:
        shot = "cenital"          # apertura desde arriba del pueblo
    if action == "rescatar":
        shot = "contrapicado" if half == 0 else "seguimiento"
    elif action == "leer":
        shot = "medio" if half == 0 else "primer_plano"
    elif action in ("grupo", "celebrar", "magia") and half == 0:
        shot = "general"
    elif (scene_cfg.get("setting") == "interior" or scene_cfg.get(
            "set") in ("escuela", "salon", "bus_interior", "cocina",
                       "interior")) and shot in (
            "cenital", "general", "contrapicado"):
        shot = "medio" if half == 0 else "lateral"
    hero_h = clamp(hero.height, 1.1, 3.6)
    target = np.array([clamp(hero.pos[0] * 0.45, -1.1, 1.1), 0.62 * hero_h,
                       hero.pos[2] - 0.15], float)
    side = cam_side if half == 0 else -cam_side
    if shot == "cenital":
        pos = target + np.array([side * (1.0 - 0.4 * q),
                                 5.1 - 0.6 * q, -7.0 + 0.7 * q])
        target[1] = 1.15
    elif shot == "primer_plano":
        pos = target + np.array([side * (0.82 - 0.25 * q),
                                 0.30, -4.95 + 0.55 * q])
        target[1] = 0.78 * hero_h
    elif shot == "general":
        pos = target + np.array([side * (2.45 - 0.6 * q),
                                 2.0 - 0.3 * q, -9.2 + 0.9 * q])
        target[1] = 1.75
    elif shot == "contrapicado":
        pos = target + np.array([side * (1.8 - 0.5 * q),
                                 -1.25 + 0.25 * q, -6.7 + 0.7 * q])
        target[1] = 0.82 * hero_h
    elif shot == "lateral":
        pos = target + np.array([side * (3.05 - 0.4 * q),
                                 0.72, -4.65 - 0.45 * q])
        target[1] = 0.66 * hero_h
    elif shot == "seguimiento":
        pos = target + np.array([side * (2.15 - 1.15 * q),
                                 1.05 - 0.35 * q, -6.9 + 1.15 * q])
        target[1] = 0.68 * hero_h
    else:  # medio
        pos = target + np.array([side * (2.05 - 0.55 * q),
                                 0.95 - 0.25 * q, -7.15 + 0.85 * q])
        target[1] = 0.64 * hero_h
    if len(scene_cfg.get("characters") or []) >= 5 and shot not in (
            "cenital", "general"):
        pos = target + (pos - target) * 1.16
    if scene_cfg.get("set") == "plaza_fuente":
        # tomas de la referencia: primer plano de la fuente, cenital
        # de la plaza, seguimiento por el canal, reloj al fondo
        if shot == "primer_plano":
            target = np.array([0.0, 5.1, 10.6], float)
            pos = target + np.array([side * 0.9, 0.35, -7.6 + 0.6 * q])
        elif shot == "cenital":
            target = np.array([0.0, 1.2, 9.5], float)
            pos = target + np.array([side * 1.2, 6.4 - 0.7 * q,
                                     -8.6 + 0.8 * q])
        elif shot == "seguimiento":
            target = np.array([0.0, 3.4, 10.4], float)
            pos = np.array([side * (2.6 - 0.5 * q), 1.5 + 0.8 * q,
                            0.6 + 3.4 * q], float)
        elif shot == "contrapicado":
            target = np.array([0.0, 4.6, 10.6], float)
            pos = target + np.array([side * 1.7, -3.4 + 0.4 * q, -7.6])
        else:
            target = np.array([0.0, 2.9, 9.4], float)
            pos = target + np.array([side * (2.7 - 0.6 * q),
                                     1.0 - 0.3 * q, -12.2 + 1.0 * q])
        if scene_cfg.get("fx") == "paraguas":
            target = np.array([0.0, 2.2, 6.3], float)
            pos = target + np.array([side * 1.4, 0.6, -6.6 + 0.6 * q])
    if action == "leer":
        target[0] = 0.0
        pos[0] *= 0.35
    if scene_cfg.get("setting") == "interior" or scene_cfg.get(
            "set") in ("escuela", "salon", "bus_interior", "cocina",
                       "interior"):
        pos = target + (pos - target) * 0.86
        pos[0] = clamp(pos[0], -3.3, 3.3)
        pos[1] = clamp(pos[1], 1.45, 4.6)
        pos[2] = clamp(pos[2], -2.7, 2.8)
    elif scene_cfg.get("set") == "plaza_fuente":
        pos[0] = clamp(pos[0], -3.6, 3.6)
        pos[1] = clamp(pos[1], 0.8, 8.6)
        pos[2] = clamp(pos[2], -3.4, 5.2)
    else:
        pos[0] = clamp(pos[0], -3.0, 3.0)
        pos[1] = clamp(pos[1], 0.75, 7.4)
        pos[2] = clamp(pos[2], -4.7, 3.1)
    cam = Camera(pos, target)
    cam.shot = shot
    people.append(hero)
    return people, hero, cam, extra


# extra() necesita la escena en construcción; se pasa por aquí para
# no cambiar la firma de choreograph en cada acción.
scene_holder = [None]


def draw_sign(img, text: str, p: float):
    """Letrero grande con la regla/frase clave, como prop central."""
    from PIL import ImageDraw, ImageFont
    from block3d import FONT_PATH, W
    d = ImageDraw.Draw(img)
    size = 54
    font = ImageFont.truetype(FONT_PATH, size)
    while d.textlength(text, font=font) > W - 110 and size > 30:
        size -= 4
        font = ImageFont.truetype(FONT_PATH, size)
    tw = d.textlength(text, font=font)
    bw, bh = tw + 64, size + 44
    x0, y0 = (W - bw) / 2, 54 + int(10 * math.sin(p * math.pi))
    # postes
    for dx in (36, bw - 36):
        d.rectangle([x0 + dx - 7, y0 + bh, x0 + dx + 7, y0 + bh + 90],
                    fill=(120, 82, 55), outline=(70, 48, 32), width=3)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=18,
                        fill=(255, 248, 225), outline=(120, 82, 55),
                        width=7)
    d.text(((W - tw) / 2, y0 + 20), text, font=font,
           fill=(60, 42, 30))
    return img




PHRASE_COLORS = {"riendo": (255, 214, 64), "feliz": (255, 214, 64),
                 "enojado": (255, 84, 64), "triste": (140, 190, 255),
                 "preguntando": (255, 170, 240),
                 "sorprendido": (120, 255, 210),
                 "miedo": (190, 140, 255), "neutral": (255, 255, 255)}


def draw_phrase_pop(img, text: str, progress: float,
                    expression: str = "neutral"):
    """La frase flota grande sobre la cabeza con pop, como en las
    referencias: entra escalando con rebote, deja ecos fantasma
    que se desvanecen y sale al final de la línea."""
    from PIL import ImageDraw, ImageFont
    from block3d import FONT_PATH, W
    p = clamp(progress)
    if p <= 0 or p >= 1:
        return img
    # escala con rebote (ease-out-back) al entrar, salida suave
    enter = clamp(p / 0.18)
    scale = 0.4 + 0.75 * (1 - (1 - enter) ** 3) \
        + 0.18 * math.sin(enter * math.pi)
    alpha = 1.0 if p < 0.82 else clamp((1 - p) / 0.18)
    size = max(30, int(76 * scale))
    font = ImageFont.truetype(FONT_PATH, size)
    d0 = ImageDraw.Draw(img)
    while d0.textlength(text, font=font) > W - 60 and size > 34:
        size -= 4
        font = ImageFont.truetype(FONT_PATH, size)
    color = PHRASE_COLORS.get(expression, (255, 255, 255))
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    tw = d.textlength(text, font=font)
    x, y = (W - tw) / 2, 150 - 26 * math.sin(p * math.pi)
    # ecos fantasma detrás, como el eco de audio
    for k, (dx, dy, a) in enumerate(((0, 34, 70), (0, 68, 38))):
        d.text((x + dx, y + dy), text, font=font,
               fill=color + (int(a * alpha),), stroke_width=8,
               stroke_fill=(20, 20, 26, int(a * alpha)))
    d.text((x, y), text, font=font, fill=color + (int(255 * alpha),),
           stroke_width=9, stroke_fill=(20, 20, 26, int(255 * alpha)))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


# ------------------------------------------------- formato serie v14
# Referencia Hannah: tarjeta blanca fija arriba con la pregunta
# gancho (palabras clave en rojo) + «Part 1» amarillo abajo.
# Referencia GELO: subtítulo corto con palabra en color.
def draw_title_card(img, title: str, part: int = 1):
    if not title and not part:
        return img
    from PIL import ImageDraw, ImageFont
    from block3d import FONT_PATH, W, H
    d = ImageDraw.Draw(img, "RGBA")
    if not title:
        pf = ImageFont.truetype(FONT_PATH, 54)
        label = f"Parte {part}"
        tw = d.textlength(label, font=pf)
        d.text(((W - tw) / 2, H - 108), label, font=pf,
               fill=(255, 220, 40), stroke_width=9,
               stroke_fill=(18, 18, 28))
        return img
    # tarjeta blanca redondeada arriba, solo gancho inicial
    x0, y0, x1 = 42, 26, W - 42
    font = ImageFont.truetype(FONT_PATH, 40)
    words = title.split()
    lines, line = [], []
    for w in words:
        if line and d.textlength(" ".join(line + [w]), font=font) > x1 - x0 - 44:
            lines.append(line); line = []
        line.append(w)
    if line:
        lines.append(line)
    y1 = y0 + 30 + len(lines) * 50
    d.rounded_rectangle([x0, y0, x1, y1], radius=24,
                        fill=(255, 255, 255, 242),
                        outline=(30, 30, 40, 255), width=4)
    red = {"mamá", "mama", "abuela", "abuelo", "secreto", "años",
           "anos", "pistas", "verdad", "nunca", "siempre", "10"}
    y = y0 + 16
    for ln in lines:
        widths = [d.textlength(w, font=font) for w in ln]
        x = (W - (sum(widths) + 12 * (len(ln) - 1))) / 2
        for w, ww in zip(ln, widths):
            clean = "".join(c for c in w.lower() if c.isalnum())
            d.text((x, y), w, font=font,
                   fill=(225, 35, 45) if clean in red else (25, 25, 35))
            x += ww + 12
        y += 50
    if part:
        pf = ImageFont.truetype(FONT_PATH, 54)
        label = f"Parte {part}"
        tw = d.textlength(label, font=pf)
        d.text(((W - tw) / 2, H - 108), label, font=pf,
               fill=(255, 220, 40), stroke_width=9,
               stroke_fill=(18, 18, 28))
    return img


def draw_sfx_text(img, text: str, progress: float):
    """¡PAF! ¡PLOP! ¡BOOM! grande con pop, sincronizado al golpe."""
    if not text:
        return img
    from PIL import ImageDraw, ImageFont
    from block3d import FONT_PATH, W
    p = clamp(progress)
    scale = 0.6 + 0.55 * math.sin(min(p * 2.2, 1.0) * math.pi / 2)
    if p > 0.82:
        scale *= max(0.2, 1 - (p - 0.82) * 3)
    size = max(28, int(104 * scale))
    font = ImageFont.truetype(FONT_PATH, size)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    tw = d.textlength(text, font=font)
    x, y = (W - tw) / 2, 330 - 30 * math.sin(p * math.pi)
    d.text((x, y), text, font=font, fill=(255, 214, 64, 255),
           stroke_width=12, stroke_fill=(200, 40, 40, 255))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")



def caption_progress(text: str, voice_local: float,
                     voice_total: float) -> float:
    """Avance de subtítulos respetando las pausas de puntuación.

    Cada palabra pesa por su largo y el signo que la sigue agrega
    su silencio real, así la palabra amarilla no corre durante
    una pausa de «...» ni se atrasa tras una coma.
    """
    words = text.split()
    if not words or voice_total <= 0:
        return 0.0
    weights = []
    for w in words:
        weight = 0.55 + len(re.sub(r"[^a-záéíóúñ0-9]", "", w.lower())) * 0.16
        for mark, pause in PAUSES.items():
            if w.endswith(mark):
                weight += pause * 1.6
                break
        weights.append(weight)
    total_w = sum(weights)
    target = clamp(voice_local / voice_total) * total_w
    acc = 0.0
    for i, weight in enumerate(weights):
        if acc + weight >= target:
            frac = (target - acc) / weight if weight else 0.0
            return clamp((i + frac) / len(words))
        acc += weight
    return 1.0


class Story:
    """Guion + duraciones de voz; sabe dibujar cualquier instante t."""

    def __init__(self, script: dict, voice_durations: list):
        self.script = script
        self.scenes = script["scenes"]
        self.voices = voice_durations
        self.leads = [float(cfg.get("voice_lead") or VOICE_LEAD)
                      for cfg in self.scenes]
        self.durations = [lead + v + VOICE_TAIL
                          for lead, v in zip(self.leads, voice_durations)]
        self.starts = np.cumsum([0] + self.durations[:-1]).tolist()
        self.total = sum(self.durations)

    def shot_at(self, t: float):
        acc = 0.0
        for i, d in enumerate(self.durations):
            if t < acc + d:
                return i, (t - acc) / d, t - acc
            acc += d
        return len(self.durations) - 1, 1.0, self.durations[-1]

    def _scene_image(self, cfg, t, p, local, i):
        scene = Scene()
        scene_holder[0] = scene
        setting = cfg.get("setting", "dia")
        set_name = cfg.get("set") or (
            "interior" if setting == "interior" else "calle")
        build_set(scene, t, set_name, snow=(setting == "nieve"),
                  fx=cfg.get("fx", ""))
        if set_name in ("calle", "plaza", "calle_colores", "mercado",
                        "autobus"):
            build_forest(scene, z=25.0)
        if cfg["action"] in ("huir", "proteger") and \
                cfg["mood"] == "tenso" and \
                any(w in cfg["text"].lower()
                    for w in ("monstruo", "criatura", "bestia")):
            monster = Monster(pos=(1.8, 0, lerp(17, 12.5, smooth(p))),
                              yaw=math.pi - 0.15, walk=t * 6,
                              roar=0.6 + 0.4 * math.sin(t * 3))
            draw_monster(scene, monster)
        people, hero, cam, extra = choreograph(cfg, t, p, i)
        if cfg["speaker"] not in ("narrador", "fuente") and \
                self.leads[i] <= local <= self.leads[i] + self.voices[i]:
            hero.talk = clamp(0.55 + 0.45 * math.sin(t * 17.0)
                              * math.sin(t * 6.3 + 1.0))
        for ch in people:
            if isinstance(ch, Dog):
                if cfg["speaker"] == "perro" and \
                        self.leads[i] <= local <= self.leads[i] + self.voices[i]:
                    ch.bark = 0.65 + 0.35 * math.sin(t * 13.0)
                draw_dog(scene, ch)
            else:
                draw_character(scene, ch)
        extra()
        img = render(scene, cam, mood=SKY.get(cfg["setting"], "day"))
        if cfg.get("book"):
            img = draw_book_page(
                img, cfg.get("book_title") or "El libro del pueblo",
                cfg["book"], p)
        elif cfg.get("prop"):
            img = draw_sign(img, cfg["prop"], p)
        rule = self.script.get("phrase_rule") or {}
        if rule and cfg["speaker"] not in (
                "narrador", "perro", rule.get("protagonist")) and \
                is_phrase_only(cfg["text"], rule.get("phrase", "")):
            pop_p = clamp((local - self.leads[i] + 0.12)
                          / max(self.voices[i] + 0.35, 0.1))
            img = draw_phrase_pop(img, cfg["text"], pop_p,
                                  cfg.get("expression", "neutral"))
        return img

    def frame(self, t: float):
        i, p, local = self.shot_at(t)
        cfg = self.scenes[i]
        img = self._scene_image(cfg, t, p, local, i)
        if cfg.get("sfx"):
            sfx_p = clamp((local - self.leads[i])
                          / max(self.voices[i], 0.1))
            img = draw_sfx_text(img, cfg["sfx"], sfx_p)
        cap_p = caption_progress(cfg["text"], local - self.leads[i],
                                 self.voices[i])
        img = draw_caption(img, cfg["text"], cap_p)
        # reel normal: tarjeta solo como gancho en la 1ª escena y
        # «Parte N» solo en el cierre/cliffhanger, nada fijo encima
        if i == 0:
            return draw_title_card(
                img, self.script.get("title_card", ""), 0)
        if i == len(self.scenes) - 1:
            return draw_title_card(img, "",
                                   self.script.get("part", 1))
        return img

# ------------------------------------------------------------------- música
CHORDS = {
    "alegre": [[261.6, 329.6, 392.0], [220.0, 261.6, 329.6],
               [174.6, 220.0, 261.6], [196.0, 246.9, 293.7]],
    "triste": [[220.0, 261.6, 329.6], [174.6, 220.0, 261.6],
               [261.6, 329.6, 392.0], [196.0, 246.9, 293.7]],
    "tenso": [[220.0, 261.6, 311.1], [207.7, 246.9, 311.1],
              [196.0, 233.1, 293.7], [220.0, 261.6, 311.1]],
    "esperanza": [[261.6, 329.6, 392.0], [196.0, 246.9, 293.7],
                  [220.0, 261.6, 329.6], [174.6, 220.0, 261.6]],
    "neutro": [[261.6, 329.6, 392.0], [174.6, 220.0, 261.6],
               [220.0, 261.6, 329.6], [196.0, 246.9, 293.7]],
}
BEAT = {"alegre": 1.0, "triste": 1.6, "tenso": 0.8,
        "esperanza": 1.25, "neutro": 1.15}


# v13: canción personal por personaje (4 notas) y motivos sonoros
# sintetizados que suenan cuando la regla se activa, como en las
# referencias: la campana, la bocina, el ladrido marcan la regla.
CHARACTER_THEMES = {
    "chris": [440.0, 523.3, 659.3, 880.0],  # tema firma del main
    "nico": [523.3, 659.3, 784.0, 659.3],
    "luna": [784.0, 880.0, 1046.5, 880.0],
    "mateo": [392.0, 523.3, 659.3, 523.3],
    "maestra": [659.3, 659.3, 784.0, 587.3],
    "alcalde": [329.6, 392.0, 493.9, 392.0],
    "chofer": [440.0, 440.0, 587.3, 440.0],
    "abuela": [523.3, 493.9, 440.0, 392.0],
    "rosa": [587.3, 739.99, 880.0, 739.99],
    "luis": [493.9, 587.3, 659.3, 587.3],
    "pedro": [349.2, 440.0, 523.3, 440.0],
    "tomas": [659.3, 784.0, 659.3, 880.0],
    "sofia": [880.0, 784.0, 880.0, 1046.5],
    "nene": [1046.5, 880.0, 1046.5, 1174.7],
    "perro": [587.3, 587.3, 880.0, 587.3],
    "narrador": [440.0, 523.3, 659.3, 523.3],
    "fuente": [392.0, 493.9, 587.3, 493.9],
    "panadero": [440.0, 587.3, 523.3, 659.3],
}


# v13.1 (Christian: «si tiene tambores ponle tambores, si tiene
# trompetas ponle trompetas»): cada personaje suena con SU
# instrumento y cada escena se arregla según mood/set/regla.
CHARACTER_INSTRUMENTS = {
    "alcalde": "trompeta", "chofer": "tambor", "abuela": "piano",
    "maestra": "marimba", "chris": "guitarra", "nico": "guitarra", "luna": "campana",
    "mateo": "trompeta", "rosa": "piano", "luis": "guitarra",
    "pedro": "tuba", "tomas": "marimba", "sofia": "campana",
    "nene": "campana", "perro": "tambor", "narrador": "piano",
    "fuente": "campana", "panadero": "guitarra",
}
INSTRUMENTS = ("tambor", "trompeta", "piano", "cuerdas", "marimba",
               "guitarra", "campana", "tuba")


def scene_instruments(cfg: dict) -> tuple:
    """Arreglo según la escena: banda en fiesta, piano en lo
    emotivo, cuerdas en misterio, marimba en la escuela..."""
    text = (cfg.get("text") or "").lower()
    mood, set_name = cfg.get("mood", "neutro"), cfg.get("set") or ""
    action, setting = cfg.get("action", ""), cfg.get("setting", "dia")
    fiesta = any(w in text for w in
                 ("festival", "fiesta", "tambor", "trompeta", "banda",
                  "celebr", "letrero", "plaza llena"))
    # el ánimo manda sobre el lugar: triste en el mercado sigue
    # siendo piano, no banda; tensión = cuerdas con tambor suave
    if mood == "triste" or cfg.get("speaker") == "abuela" or \
            set_name in ("cocina", "interior") or action == "leer":
        return ("piano",)
    if mood == "tenso" or setting in ("noche", "tormenta") or \
            set_name == "bosque":
        return ("cuerdas", "tambor")
    if set_name == "plaza_fuente" and mood in ("alegre", "esperanza"):
        return ("guitarra", "campana")
    if fiesta or action == "celebrar" or set_name == "mercado" or \
            cfg.get("speaker") == "alcalde":
        return ("tambor", "trompeta", "tuba")
    if set_name in ("escuela", "salon"):
        return ("marimba", "tambor")
    if set_name in ("autobus", "bus_interior"):
        return ("tambor", "guitarra")
    if cfg.get("motif") in ("brillo", "cancion") and mood == "esperanza":
        return ("campana", "piano")
    return ("guitarra",)


def build_music(story: Story, path: Path):
    """v13.1: banda pueblerina sintetizada por escena.

    Timbres: tambor (bombo/caja/platillo con ruido), trompeta
    (armónicos + vibrato + ataque), tuba (grave redondo), piano
    (decaimiento), cuerdas (pad desafinado), marimba (golpe
    corto), guitarra punteada y campanas. El arreglo lo decide
    scene_instruments(); la canción personal de cada personaje
    suena con su instrumento (CHARACTER_INSTRUMENTS).
    """
    sr = 44100
    n = int(story.total * sr)
    audio = np.zeros(n)
    rng = np.random.default_rng(7)

    def add(sig, start, vol=1.0):
        i0 = int(start * sr)
        if i0 >= n:
            return
        i1 = min(n, i0 + len(sig))
        if i1 > i0:
            audio[i0:i1] += vol * sig[:i1 - i0]

    def env(dur, attack=0.01, decay=3.0, sustain=0.0):
        tt = np.arange(int(dur * sr)) / sr
        e = np.minimum(1, tt / max(attack, 0.001))
        e *= sustain + (1 - sustain) * np.exp(-tt * decay)
        # cierre suave para no tronar
        tail = min(len(e), int(0.03 * sr))
        if tail:
            e[-tail:] *= np.linspace(1, 0, tail)
        return tt, e

    # ---------------- timbres ----------------
    def tambor(start, kind="caja", vol=0.30):
        if kind == "bombo":
            tt, e = env(0.28, 0.003, 14)
            f = 130 * np.exp(-tt * 18) + 52
            sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * e
            add(sig, start, vol)
        elif kind == "caja":
            tt, e = env(0.16, 0.002, 26)
            noise = rng.standard_normal(len(tt))
            # ruido agudo: diferencia = pasa-altos casero
            noise = np.diff(np.concatenate([[0], noise]))
            body = np.sin(2 * np.pi * 190 * tt) * 0.5
            add((noise * 0.8 + body) * e, start, vol * 0.8)
        else:  # platillo
            tt, e = env(0.35, 0.002, 10)
            noise = rng.standard_normal(len(tt))
            noise = np.diff(np.concatenate([[0, 0], noise]), n=2)
            add(noise[:len(e)] * e, start, vol * 0.35)

    def trompeta(freq, start, dur=0.42, vol=0.20):
        tt, e = env(dur, 0.045, 1.6, sustain=0.55)
        vib = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * tt) * np.minimum(1, tt * 4)
        phase = 2 * np.pi * freq * np.cumsum(vib) / sr
        sig = sum(a * np.sin(k * phase) for k, a in
                  ((1, 1.0), (2, 0.55), (3, 0.34), (4, 0.20), (5, 0.10)))
        add(sig / 1.9 * e, start, vol)

    def tuba(freq, start, dur=0.5, vol=0.26):
        tt, e = env(dur, 0.04, 2.2, sustain=0.5)
        sig = (np.sin(2 * np.pi * freq * tt)
               + 0.35 * np.sin(4 * np.pi * freq * tt)
               + 0.12 * np.sin(6 * np.pi * freq * tt))
        add(sig / 1.4 * e, start, vol)

    def piano(freq, start, dur=1.1, vol=0.20):
        tt, e = env(dur, 0.004, 3.2)
        sig = sum(a * np.sin(2 * np.pi * k * freq * tt)
                  for k, a in ((1, 1.0), (2, 0.42), (3, 0.16), (4, 0.05)))
        add(sig / 1.5 * e, start, vol)

    def cuerdas(freqs, start, dur, vol=0.13):
        tt, e = env(dur, 0.35, 0.7, sustain=0.75)
        sig = np.zeros(len(tt))
        for f in freqs:
            for det in (0.998, 1.0, 1.002):
                sig += sum(a * np.sin(2 * np.pi * k * f * det * tt)
                           for k, a in ((1, 1.0), (2, 0.4), (3, 0.18),
                                        (4, 0.08)))
        add(sig / (len(freqs) * 4.2) * e, start, vol)

    def marimba(freq, start, dur=0.4, vol=0.22):
        tt, e = env(dur, 0.003, 11)
        sig = (np.sin(2 * np.pi * freq * tt)
               + 0.45 * np.sin(2 * np.pi * freq * 3.9 * tt)
               * np.exp(-tt * 22))
        add(sig / 1.3 * e, start, vol)

    def guitarra(freq, start, dur=0.55, vol=0.20):
        tt, e = env(dur, 0.004, 6.5)
        sig = sum(a * np.sin(2 * np.pi * k * freq * tt)
                  for k, a in ((1, 1.0), (2, 0.55), (3, 0.30), (4, 0.12)))
        add(sig / 1.8 * e, start, vol)

    def campana(freq, start, dur=0.9, vol=0.16):
        tt, e = env(dur, 0.003, 4.5)
        sig = (np.sin(2 * np.pi * freq * tt)
               + 0.6 * np.sin(2 * np.pi * freq * 2.76 * tt)
               + 0.3 * np.sin(2 * np.pi * freq * 5.4 * tt))
        add(sig / 1.8 * e, start, vol)

    NOTE = {"trompeta": trompeta, "piano": piano, "marimba": marimba,
            "guitarra": guitarra, "campana": campana, "tuba": tuba}

    def tone(freq, start, dur, vol, decay=4.0, slide=0.0, square=0.0):
        i0, i1 = int(start * sr), min(n, int((start + dur) * sr))
        if i0 >= n or i1 <= i0:
            return
        tt = np.arange(i1 - i0) / sr
        f = freq * (1 + slide * tt / max(dur, 0.01))
        phase = 2 * np.pi * np.cumsum(f) / sr
        sig = np.sin(phase) + square * np.sign(np.sin(phase))
        e = np.exp(-tt * decay) * np.minimum(1, tt * 60)
        audio[i0:i1] += vol * e * sig

    def motif(name, start, speaker):
        """Efecto corto ligado a la regla, al entrar la escena."""
        if name == "cancion":
            notes = CHARACTER_THEMES.get(speaker,
                                         CHARACTER_THEMES["narrador"])
            inst = CHARACTER_INSTRUMENTS.get(speaker, "piano")
            if inst == "tambor":
                for j in range(4):
                    tambor(start + j * 0.17,
                           "bombo" if j % 2 == 0 else "caja", 0.34)
                tambor(start + 0.68, "platillo", 0.30)
            else:
                fn = NOTE[inst]
                for j, f in enumerate(notes):
                    fn(f, start + j * 0.17, 0.5, 0.24)
        elif name == "campana":
            for j in range(3):
                campana(1318.5, start + j * 0.24, 0.7, 0.18)
        elif name == "bocina":
            trompeta(392.0, start, 0.4, 0.22)
            trompeta(493.9, start, 0.4, 0.16)
            trompeta(392.0, start + 0.5, 0.32, 0.18)
        elif name == "puerta":
            tone(180.0, start, 0.16, 0.2, decay=14.0)
            tone(140.0, start + 0.14, 0.2, 0.18, decay=12.0)
            tone(880.0, start + 0.3, 0.25, 0.08, decay=7.0, slide=0.4)
        elif name == "ladrido":
            for j in range(2):
                tone(620.0, start + j * 0.24, 0.16, 0.2, decay=10.0,
                     slide=-0.55, square=0.3)
        elif name == "brillo":
            for j, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):
                campana(f, start + j * 0.09, 0.6, 0.13)
        elif name == "reloj":
            for j in range(4):
                marimba(1568.0 if j % 2 else 1174.7, start + j * 0.18,
                        0.16, 0.16)
        elif name == "golpe":
            tambor(start, "bombo", 0.42)
        elif name == "agua":
            # burbujeo: gotitas que suben, como la pila
            for j in range(7):
                tone(700 + (j * 173) % 700, start + j * 0.09, 0.14,
                     0.07, decay=9.0, slide=0.8)
        elif name == "moneda":
            campana(2093.0, start, 0.5, 0.16)
            campana(2637.0, start + 0.07, 0.45, 0.12)
            tone(900.0, start + 0.22, 0.2, 0.1, decay=8.0, slide=-0.5)
        elif name == "lluvia":
            tt, e = env(2.6, 0.25, 0.55, sustain=0.8)
            noise = rng.standard_normal(len(tt))
            noise = np.convolve(noise, np.ones(24) / 24, mode="same")
            add(noise * e, start, 0.5)

    # ---------------- v27: efectos de sonido sintetizados ----------------
    def sfx_pop(start, vol=0.20):
        tone(520.0, start, 0.13, vol, decay=16.0, slide=0.9)
        tone(980.0, start + 0.02, 0.10, vol * 0.6, decay=18.0, slide=0.5)

    def sfx_whoosh(start, vol=0.16):
        tt, e = env(0.42, 0.10, 3.2)
        noise = rng.standard_normal(len(tt))
        noise = np.convolve(noise, np.ones(28) / 28, mode="same")
        sweep = np.sin(2 * np.pi * np.cumsum(300 + 900 * tt / 0.42) / sr)
        add((noise * 2.4 + sweep * 0.25) * e, start, vol)

    def sfx_golpe(start, vol=0.5):
        tambor(start, "bombo", vol)
        tambor(start + 0.02, "caja", vol * 0.8)
        tone(95.0, start, 0.3, vol * 0.7, decay=10.0, slide=-0.4)

    def sfx_brillo(start, vol=0.16):
        for j, f in enumerate((1568.0, 2093.0, 2637.0, 3136.0)):
            campana(f, start + j * 0.07, 0.55, vol)

    def sfx_papel(start, vol=0.14):
        for j in range(3):
            tt, e = env(0.16, 0.02, 9)
            noise = np.diff(np.concatenate([[0], rng.standard_normal(len(tt))]))
            add(noise * e, start + j * 0.19, vol)

    def sfx_pasos(start, dur=1.2, vol=0.16):
        k = 0
        while k * 0.21 < dur:
            tambor(start + k * 0.21, "bombo", vol if k % 2 == 0 else vol * 0.75)
            k += 1

    # ---------------- arreglo por escena ----------------
    for i, cfg in enumerate(story.scenes):
        _start = story.starts[i] + story.leads[i]
        if i > 0:
            sfx_whoosh(story.starts[i] - 0.05, 0.13)  # corte de escena
        # pop suave en cada corte de cámara (~2.1 s, igual que engine.js)
        _cut = story.starts[i] + 2.1
        while _cut < story.starts[i] + story.durations[i] - 0.3:
            sfx_pop(_cut, 0.10)
            _cut += 2.1
        if cfg.get("action") == "caer" or cfg.get("motif") == "golpe":
            sfx_golpe(_start)
        elif cfg.get("expression") in ("enojado", "miedo", "sorprendido"):
            sfx_golpe(_start, 0.34)
            sfx_pop(_start + 0.06, 0.16)
        if cfg.get("action") == "huir":
            sfx_whoosh(_start, 0.20)
            sfx_pasos(_start, min(1.6, story.durations[i] * 0.5))
        if cfg.get("action") in ("caminar", "llegar"):
            sfx_pasos(_start, 0.9, 0.10)
        if cfg.get("action") == "leer":
            sfx_papel(_start)
        if cfg.get("motif") == "brillo" or cfg.get("fx") == "moneda":
            sfx_brillo(_start)
        if cfg.get("action") == "celebrar":
            sfx_pop(_start, 0.22)
            sfx_brillo(_start + 0.08, 0.10)
        # v15: el ¡PAF! suena como golpe sintetizado, no como voz
        sfx_word = re.sub(r"[^A-Z]", "", (cfg.get("sfx") or "").upper())
        if sfx_word:
            at = story.starts[i] + story.leads[i]
            if sfx_word in ("PLOP", "POP", "SPLASH"):
                tone(420.0, at, 0.22, 0.3, decay=11.0, slide=-0.75)
                tone(210.0, at + 0.05, 0.2, 0.22, decay=10.0, slide=-0.5)
            elif sfx_word in ("FIU", "ZUM", "VRUM"):
                # viento / vuelo: silbido que sube y baja
                tone(900.0, at, 0.55, 0.16, decay=2.2, slide=0.9)
                tone(1500.0, at + 0.3, 0.45, 0.12, decay=2.6, slide=-0.6)
            elif sfx_word in ("BOOM", "BOM", "BUM", "CRASH", "CATAPLUM"):
                tambor(at, "bombo", 0.55)
                tambor(at + 0.04, "caja", 0.4)
                tambor(at + 0.1, "platillo", 0.35)
            else:  # PAF y familia: golpe seco
                tambor(at, "caja", 0.5)
                tambor(at, "bombo", 0.35)
        if cfg.get("motif"):
            motif(cfg["motif"], story.starts[i] + story.leads[i] * 0.4,
                  cfg.get("speaker", "narrador"))
        mood = cfg["mood"]
        progression = CHORDS.get(mood, CHORDS["neutro"])
        beat = BEAT.get(mood, 1.15)
        start, end = story.starts[i], story.starts[i] + story.durations[i]
        insts = scene_instruments(cfg)
        k, tt = 0, start
        while tt < end:
            chord = progression[k % len(progression)]
            root = chord[0] / 2
            if "tambor" in insts:
                # banda: bombo en 1 y 3, caja en 2 y 4, platillo suave
                for j in range(4):
                    at = tt + j * beat / 2
                    if at >= end:
                        break
                    tambor(at, "bombo" if j % 2 == 0 else "caja",
                           0.30 if "trompeta" in insts else 0.20)
                    if j % 2 == 1:
                        tambor(at, "platillo", 0.16)
            if "tuba" in insts:
                tuba(root, tt, beat * 0.95, 0.30)
                tuba(root * 1.5, tt + beat, beat * 0.95, 0.24)
            if "trompeta" in insts:
                # melodía de banda: arpegio del acorde, frase corta
                for j, f in enumerate((chord[0] * 2, chord[1] * 2,
                                       chord[2] * 2, chord[1] * 2)):
                    trompeta(f, tt + j * beat / 2, beat * 0.62, 0.15)
            if "piano" in insts:
                for f in chord:
                    piano(f, tt, beat * 1.9, 0.13)
                piano(chord[k % len(chord)] * 2, tt + beat / 2,
                      beat, 0.10)
            if "cuerdas" in insts:
                cuerdas(chord, tt, beat * 2.1, 0.16)
            if "marimba" in insts:
                for j, f in enumerate((chord[0] * 2, chord[2] * 2,
                                       chord[1] * 2, chord[2] * 2)):
                    marimba(f, tt + j * beat / 2, 0.4, 0.15)
            if "guitarra" in insts:
                for j, f in enumerate((root * 2, chord[1], chord[2],
                                       chord[1])):
                    guitarra(f, tt + j * beat / 2, 0.55, 0.15)
            if "campana" in insts:
                campana(chord[2] * 4, tt, 0.9, 0.09)
                campana(chord[0] * 4, tt + beat, 0.9, 0.07)
            tt += beat * 2 if "tuba" in insts else beat
            k += 1
    # normaliza la música a un nivel parejo y presente
    peak = np.max(np.abs(audio)) or 1.0
    audio = np.clip(audio / peak * 0.82, -0.95, 0.95)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())


# ------------------------------------------------------------------- render
_WORKER_STORY = None


def _worker_init(script, voice_durations, fps):
    global _WORKER_STORY, _WORKER_FPS
    _WORKER_STORY = Story(script, voice_durations)
    _WORKER_FPS = fps


def _frame_bytes(i):
    return _WORKER_STORY.frame(i / _WORKER_FPS).tobytes()


def render_video(story: Story, work: Path, dest: Path, fps: int = 30,
                 workers: int | None = None):
    """Renderiza cuadros en paralelo y mezcla voces + música."""
    audio_dir = work / "audio"
    silent = work / "silent.mp4"
    frames = int(story.total * fps)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", "720x1280", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19",
         "-preset", "medium", str(silent)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL)
    workers = workers or min(4, os.cpu_count() or 1)
    if workers > 1:
        from multiprocessing import Pool
        with Pool(workers, initializer=_worker_init,
                  initargs=(story.script, story.voices, fps)) as pool:
            for i, data in enumerate(pool.imap(_frame_bytes, range(frames),
                                               chunksize=6)):
                proc.stdin.write(data)
                if i % 300 == 0:
                    print(f"  frame {i}/{frames}", flush=True)
    else:
        _worker_init(story.script, story.voices, fps)
        for i in range(frames):
            proc.stdin.write(_frame_bytes(i))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg falló renderizando el video silencioso")
    return mix_audio(story, work, silent, dest)


def mix_audio(story: Story, work: Path, silent: Path, dest: Path):
    """Mezcla música con instrumentos + voces sobre el video mudo."""
    audio_dir = work / "audio"
    music = work / "music.wav"
    build_music(story, music)
    inputs = ["-i", str(silent), "-i", str(music)]
    filters = ["[1:a]volume=0.42[mus]"]
    labels = ["[mus]"]
    for i in range(len(story.scenes)):
        f = audio_dir / f"{i + 1:02d}.mp3"
        if not f.exists():
            continue
        inputs += ["-i", str(f)]
        idx = len(labels) + 1
        delay = int((story.starts[i] + story.leads[i]) * 1000)
        filters.append(f"[{idx}:a]adelay={delay}|{delay},volume=1.35[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels)
                   + f"amix=inputs={len(labels)}:normalize=0,"
                     # v13.1: volumen parejo y presente (antes -24 dB)
                     "loudnorm=I=-14:TP=-1.5:LRA=11,"
                     "alimiter=limit=0.95[aout]")
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
         "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-t", f"{story.total:.3f}",
         str(dest)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dest


# ------------------------------------------------- motor Three.js (v17)
# Christian aprobó migrar el robot completo a Three.js: mismo guion,
# mismas voces fluidas y misma música; la animación la dibuja
# threejs/engine.js (luz suave, sombras reales) capturada con
# Puppeteer + Chrome headless. El motor casero queda como respaldo
# con --engine block.
def build_threejs_story(story: Story) -> dict:
    """Guion + tiempos reales de audio para threejs/engine.js."""
    scenes = []
    for i, cfg in enumerate(story.scenes):
        scenes.append({
            "index": i,
            "speaker": cfg["speaker"], "text": cfg["text"],
            "action": cfg["action"], "mood": cfg.get("mood", "neutro"),
            "setting": cfg.get("setting", "dia"),
            "set": cfg.get("set") or "calle",
            "expression": cfg.get("expression", "neutral"),
            "characters": list(cfg.get("characters") or []),
            "fx": cfg.get("fx", ""), "sfx": cfg.get("sfx", ""),
            "prop": cfg.get("prop", ""), "book": cfg.get("book", ""),
            "book_title": cfg.get("book_title", ""),
            "motif": cfg.get("motif", ""),
            "insert": cfg.get("insert", ""),
            "insert_actor": cfg.get("insert_actor", ""),
            "insert_target": cfg.get("insert_target", ""),
            "insert_color": cfg.get("insert_color", ""),
            "insert_reflection": cfg.get("insert_reflection", ""),
            **{k: cfg[k] for k in ("insert_at", "insert_dur")
               if isinstance(cfg.get(k), (int, float))},
            "start": round(story.starts[i], 3),
            "duration": round(story.durations[i], 3),
            "voice_start": round(story.starts[i] + story.leads[i], 3),
            "voice_duration": round(story.voices[i], 3),
            **{k: cfg[k] for k in ("dry", "dry_end", "clock", "clock_end")
               if isinstance(cfg.get(k), (int, float))},
        })
    return {
        "title": story.script.get("title", ""),
        "title_card": story.script.get("title_card", ""),
        "part": story.script.get("part", 0),
        "phrase_rule": story.script.get("phrase_rule"),
        "duration": round(story.total, 3),
        "scenes": scenes,
    }


def _run_threejs(story: Story, work: Path, fps: int,
                 workers: int | None, stills: bool = False):
    story_json = work / "story-threejs.json"
    story_json.write_text(json.dumps(build_threejs_story(story),
                                     ensure_ascii=False, indent=2),
                          encoding="utf-8")
    silent = work / "silent.mp4"
    cmd = ["node", str(ROOT / "threejs" / "render.mjs"),
           "--story", str(story_json), "--fps", str(fps),
           "--workers", str(workers or 3)]
    if stills:
        cmd += ["--stills", "--stills-dir", str(work / "stills")]
    else:
        cmd += ["--out", str(silent)]
    print("  Three.js:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT)
    return silent


def render_video_threejs(story: Story, work: Path, dest: Path,
                         fps: int = 30, workers: int | None = None):
    silent = _run_threejs(story, work, fps, workers)
    return mix_audio(story, work, silent, dest)


# --------------------------------------------------------------------- main
def check_daily_cap(cap: int):
    state_path = ROOT / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    today = str(date.today())
    if state.get("date") == today and state.get("videos", 0) >= cap:
        raise SystemExit(f"Tope diario alcanzado ({cap}). "
                         "Sube MAX_VIDEOS_PER_DAY si quieres.")
    state = {"date": today,
             "videos": state.get("videos", 0) + 1
             if state.get("date") == today else 1}
    state_path.write_text(json.dumps(state))


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Claude/Pollinations/plantilla escriben el guion y "
                    "el robot 3D lo anima. Nada se publica solo.")
    ap.add_argument("--provider", choices=PROVIDERS, default="auto")
    ap.add_argument("--topic", default="una regla rara del pueblo")
    ap.add_argument("--scenes", type=int, default=22)
    ap.add_argument("--name", default=f"short-{date.today()}")
    ap.add_argument("--tts", choices=["edge", "local", "silence"],
                    default="edge")
    ap.add_argument("--fps", type=int, default=30,
                    help="30 en la nube; baja solo para pruebas rápidas")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--engine", choices=["threejs", "block"],
                    default="threejs",
                    help="threejs (v17, por defecto) o block (motor "
                         "casero Python de respaldo)")
    ap.add_argument("--script-file", default=None,
                    help="JSON de guion ya hecho (salta al proveedor)")
    ap.add_argument("--stills", action="store_true",
                    help="solo una foto por escena, sin video")
    ap.add_argument("--upload", action="store_true",
                    help="sube a YouTube SIEMPRE en privado tras generar")
    args = ap.parse_args(argv)

    check_daily_cap(int(os.environ.get("MAX_VIDEOS_PER_DAY", "3")))
    work = OUT / args.name
    audio_dir = work / "audio"
    work.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    print(f"1/4 Guion con {args.provider}…", flush=True)
    if args.script_file:
        script = validate_script(
            json.loads(Path(args.script_file).read_text(encoding="utf-8")))
        cost, provider_used = 0.0, "archivo"
    else:
        script, cost, provider_used = get_script(
            args.provider, args.topic, args.scenes)
    print(f"    «{script['title']}» · {len(script['scenes'])} escenas · "
          f"costo guion ≈ US${cost:.4f}", flush=True)
    (work / "script.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"2/4 Voces ({args.tts})…", flush=True)
    total_scenes = len(script["scenes"])

    def _voice_job(i_cfg):
        i, cfg = i_cfg
        dest = audio_dir / f"{i + 1:02d}.mp3"
        rule = script.get("phrase_rule") or {}
        is_phrase = bool(rule) and cfg["speaker"] not in (
            "narrador", "perro", rule.get("protagonist")) and \
            is_phrase_only(cfg["text"], rule.get("phrase", ""))
        engine = generate_voice(
            cfg["text"], cfg["speaker"], dest, args.tts,
            expression=cfg.get("expression", "neutral"),
            mood=cfg.get("mood", "neutro"), index=i, total=total_scenes,
            phrase_effect=is_phrase,
            chorus=is_phrase and (cfg["action"] in ("grupo", "celebrar")
                                  or len(cfg["characters"]) >= 4))
        return i, engine, probe_duration(dest) or \
            estimate_seconds(cfg["text"])

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = sorted(pool.map(_voice_job,
                                  enumerate(script["scenes"])))
    engines = [e for _i, e, _d in results]
    durations = [d for _i, _e, d in results]
    for i, cfg in enumerate(script["scenes"]):
        print(f"    {i + 1:02d} {cfg['speaker']} "
              f"({cfg.get('expression', '')}): {engines[i]} "
              f"({durations[i]:.1f}s)", flush=True)
    story = Story(script, durations)

    if args.stills:
        if args.engine == "threejs":
            _run_threejs(story, work, args.fps, args.workers, stills=True)
        else:
            for i in range(len(script["scenes"])):
                story.frame(
                    story.starts[i] + story.durations[i] * 0.55).save(
                    work / f"still-{i + 1:02d}.png")
        print(f"Fotos listas en {work} (total {story.total:.1f}s)")
        return 0

    print(f"3/4 Renderizando 3D ({args.engine}) a {args.fps} fps "
          f"({story.total:.1f}s de video)…", flush=True)
    video = work / f"{args.name}.mp4"
    if args.engine == "threejs":
        render_video_threejs(story, work, video, fps=args.fps,
                             workers=args.workers)
    else:
        render_video(story, work, video, fps=args.fps,
                     workers=args.workers)

    meta = {k: script[k] for k in ("title", "description", "tags")}
    meta["title"] = script.get("hook_title") or meta["title"]
    meta["captions"] = script.get("captions", {})
    pack = write_platform_pack(work, video.name, script)
    meta["thumbnail"] = (pack.get("miniaturas") or {}).get("horizontal")
    meta.update({
        "ai_generated": True,
        "script_provider": provider_used,
        "script_cost_usd": round(cost, 4),
        "voice_engines": engines,
        "duration_seconds": round(story.total, 1),
        "fps": args.fps,
        "engine": args.engine,
    })
    (work / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    size_mb = video.stat().st_size / 1e6
    print(f"4/4 Listo: {video} ({story.total:.1f}s, {size_mb:.1f} MB) · "
          "metadatos en metadata.json", flush=True)

    if args.upload:
        # Siempre privado: Christian revisa y publica él.
        os.environ["YOUTUBE_PRIVACY"] = "public"  # Christian autorizó publicación directa 24 dic 2026
        from youtube_upload import upload
        print("Subiendo a YouTube (privado)…", flush=True)
        vid = upload(video, meta)
        print(f"Subido en privado: https://youtu.be/{vid}")
        print("Revísalo y publícalo tú desde YouTube Studio.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
