#!/usr/bin/env python3
"""v8: Claude escribe el guion, el robot 3D lo anima solo en la nube.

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

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from block3d import (Camera, Character, Monster, Scene, build_forest,  # noqa: E402
                     build_town, clamp, draw_caption, draw_character,
                     draw_flowers, draw_monster, lerp, render, smooth, vlerp)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
VOICE_LEAD = 0.25

# ------------------------------------------------------------------ reparto
# Personajes permitidos en el guion. El narrador no tiene cuerpo.
CHARACTERS = ("mateo", "luna", "pedro", "rosa", "luis", "tomas",
              "sofia", "nico", "nene")
SPEAKERS = ("narrador",) + CHARACTERS
DISPLAY = {"narrador": "Narrador", "mateo": "Mateo", "luna": "Luna",
           "pedro": "Don Pedro", "rosa": "Doña Rosa", "luis": "Luis",
           "tomas": "Tomás", "sofia": "Sofía", "nico": "Nico",
           "nene": "El nene"}

# Biblioteca de acciones que el guion puede pedir. Cualquier otra
# cosa cae a "hablar" (segura).
ACTIONS = ("caminar", "saludar", "hablar", "grupo", "senalar", "huir",
           "proteger", "caer", "celebrar", "tienda", "bosque",
           "llegar", "despedida", "atardecer")
MOODS = ("alegre", "triste", "tenso", "esperanza", "neutro")
SETTINGS = ("dia", "atardecer", "noche", "tormenta")
SKY = {"dia": "day", "atardecer": "sunset", "noche": "dusk",
       "tormenta": "storm"}

# edge-tts solo tiene dos voces es-MX seguras (Jorge y Dalia); cada
# personaje se distingue con tono (pitch) y velocidad (rate).
EDGE_VOICES = {
    "narrador": ("es-MX-JorgeNeural", "-12Hz", "-5%"),
    "mateo": ("es-MX-JorgeNeural", "+2Hz", "-3%"),
    "pedro": ("es-MX-JorgeNeural", "-25Hz", "-12%"),
    "luis": ("es-MX-JorgeNeural", "+14Hz", "+4%"),
    "tomas": ("es-MX-DaliaNeural", "+38Hz", "+10%"),
    "nico": ("es-MX-DaliaNeural", "+30Hz", "+8%"),
    "nene": ("es-MX-DaliaNeural", "+55Hz", "+12%"),
    "rosa": ("es-MX-DaliaNeural", "-5Hz", "-4%"),
    "luna": ("es-MX-DaliaNeural", "+28Hz", "+6%"),
    "sofia": ("es-MX-DaliaNeural", "+45Hz", "+10%"),
}
# Voces del tts local de Muse (solo demos locales, no la nube).
LOCAL_VOICES = {
    "narrador": "avocado_v2:vdc_5723_es_mx",
    "pedro": "avocado_v2:vdc_13210_es_mx",
    "rosa": "avocado_v2:MAI_01_es_mx",
    "luis": "avocado_v2:vdc_12430_es_mx",
    "nico": "avocado_v2:vdc_NOID15_es_mx",
    "tomas": "avocado_v2:vdc_NOID15_es_mx",
    "nene": "avocado_v2:vdc_11859_es_mx",
    "luna": "avocado_v2:vdc_11859_es_mx",
    "sofia": "avocado_v2:vdc_11859_es_mx",
    "mateo": "avocado_v2:MAI_03_es_mx",
}


def cast():
    """Personajes reutilizables, mismos diseños que las demos."""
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


# ------------------------------------------------------------------- guion
def script_prompt(topic: str, scenes: int = 14) -> str:
    return (
        "Escribe un guion ORIGINAL para un YouTube Short vertical de "
        "historia de pueblo animada con personajes de bloques. "
        f"Tema o regla rara: {topic}. Idioma: español mexicano sencillo.\n"
        "Nada de copiar historias virales ni personajes/marcas con "
        "copyright (nada de Roblox). Solo estos personajes del pueblo: "
        "mateo (el chico alto y bueno), luna (niña), pedro (don Pedro, "
        "viejo sabio), rosa (doña Rosa), luis (el de la tienda), tomas "
        "y sofia (niños), nico (niño nuevo), nene (bebé), y narrador.\n"
        "Responde SOLO con JSON válido, sin markdown, con esta forma:\n"
        '{"title": "...", "description": "...", "tags": ["..."], '
        '"scenes": [{"speaker": "narrador", "text": "frase hablada", '
        '"action": "caminar", "mood": "alegre", "setting": "dia", '
        '"characters": ["mateo", "luna"]}]}\n'
        f"Exactamente {scenes} escenas. Cada frase: 4 a 14 palabras "
        "(total hablado ~55-65 segundos). La primera escena es del "
        "narrador con gancho fuerte tipo «En este pueblo...» sin copiar "
        "frases virales. Desarrollo con diálogo entre personajes, un "
        "giro emotivo o gracioso, y la ÚLTIMA escena es del narrador "
        "con una pregunta para comentarios. "
        f"action solo puede ser: {', '.join(ACTIONS)}. "
        f"mood solo: {', '.join(MOODS)}. setting solo: "
        f"{', '.join(SETTINGS)} (empieza de dia y cierra en atardecer). "
        "characters: 1 a 5 personajes que salen en pantalla en esa "
        "escena (incluye a quien habla si no es el narrador). "
        "Varía acciones y personajes; no repitas la misma acción más "
        "de 3 veces seguidas."
    )


_ALIASES = {
    "narrator": "narrador", "don pedro": "pedro", "doña rosa": "rosa",
    "dona rosa": "rosa", "tomás": "tomas", "sofía": "sofia",
    "señalar": "senalar", "apuntar": "senalar", "correr": "huir",
    "escapar": "huir", "fiesta": "celebrar", "abrazo": "celebrar",
    "day": "dia", "día": "dia", "sunset": "atardecer",
    "dusk": "atardecer", "night": "noche", "storm": "tormenta",
    "happy": "alegre", "sad": "triste", "tense": "tenso",
    "hopeful": "esperanza", "neutral": "neutro",
}


def _clean(value, allowed, default):
    v = str(value or "").strip().lower()
    v = _ALIASES.get(v, v)
    return v if v in allowed else default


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
        speaker = _clean(raw.get("speaker"), SPEAKERS, "narrador")
        chars = []
        for c in raw.get("characters") or []:
            c = _clean(c, CHARACTERS, None)
            if c and c not in chars:
                chars.append(c)
        if speaker != "narrador" and speaker not in chars:
            chars.insert(0, speaker)
        if not chars:
            chars = ["mateo", "luna"]
        scenes.append({
            "speaker": speaker,
            "text": text[:160],
            "action": _clean(raw.get("action"), ACTIONS, "hablar"),
            "mood": _clean(raw.get("mood"), MOODS, "neutro"),
            "setting": _clean(raw.get("setting"), SETTINGS, "dia"),
            "characters": chars[:5],
        })
    if len(scenes) < 8:
        raise ValueError(f"guion demasiado corto: {len(scenes)} escenas")
    scenes = scenes[:16]
    # cierre con pregunta para comentarios, sí o sí
    if "?" not in scenes[-1]["text"]:
        scenes.append({
            "speaker": "narrador",
            "text": "¿En tu pueblo pasaría algo así? Cuéntame en los comentarios.",
            "action": "atardecer", "mood": "esperanza",
            "setting": "atardecer",
            "characters": ["mateo", "luna", "pedro", "rosa"],
        })
    title = str(data.get("title") or "En este pueblo...").strip()[:100]
    return {
        "title": title,
        "description": str(data.get("description") or
                           "Historia corta original del pueblo. #shorts #historia"),
        "tags": [str(t)[:40] for t in (data.get("tags") or
                                       ["shorts", "historia", "pueblo"])][:10],
        "scenes": scenes,
    }


def parse_script(raw: str) -> dict:
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("el modelo no devolvió JSON")
    return validate_script(json.loads(raw[start:end + 1]))


CLAUDE_PRICES = {"claude-haiku-5-5": (0.10, 0.50)}  # USD/M tokens, dic 2026


def script_claude(topic: str, scenes: int = 14):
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


def script_pollinations(topic: str, scenes: int = 14):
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


def _s(speaker, text, action, mood, setting, characters):
    return {"speaker": speaker, "text": text, "action": action,
            "mood": mood, "setting": setting, "characters": characters}


TEMPLATE_STORIES = [
    {
        "title": "En este pueblo nadie miraba el cielo los martes",
        "description": "Historia corta original del pueblo. #shorts #historia",
        "tags": ["shorts", "historia", "pueblo", "animación"],
        "scenes": [
            _s("narrador", "En este pueblo nadie miraba el cielo los martes. Nadie.",
               "caminar", "neutro", "dia", ["mateo", "luna", "pedro"]),
            _s("nico", "¿Por qué todos caminan mirando el suelo?",
               "hablar", "neutro", "dia", ["nico", "luna"]),
            _s("luna", "Shh. Los martes el cielo devuelve las miradas.",
               "senalar", "tenso", "dia", ["luna", "nico"]),
            _s("narrador", "Nico no hizo caso. Levantó la cabeza... y sonrió.",
               "grupo", "tenso", "dia", ["nico", "pedro", "rosa", "luis"]),
            _s("pedro", "¡Ay, mijo! Ahora el cielo ya sabe tu nombre.",
               "hablar", "tenso", "dia", ["pedro", "nico"]),
            _s("narrador", "Esa noche, las nubes formaron una flecha sobre su casa.",
               "bosque", "triste", "noche", ["nico", "mateo"]),
            _s("nico", "Mateo, ¿y si el cielo solo quiere un amigo?",
               "hablar", "esperanza", "noche", ["nico", "mateo"]),
            _s("mateo", "Entonces mañana saludamos todos juntos, sin miedo.",
               "proteger", "esperanza", "noche", ["mateo", "nico", "luna"]),
            _s("narrador", "El martes siguiente, todo el pueblo miró hacia arriba.",
               "grupo", "esperanza", "dia",
               ["mateo", "luna", "pedro", "rosa", "nico"]),
            _s("rosa", "¡Miren! ¡Las nubes están saludando de vuelta!",
               "senalar", "alegre", "dia", ["rosa", "pedro", "sofia"]),
            _s("luis", "Cuarenta años mirando el suelo... por nada.",
               "hablar", "alegre", "dia", ["luis", "tomas"]),
            _s("narrador", "Desde entonces, los martes son el día de mirar el cielo.",
               "celebrar", "alegre", "atardecer",
               ["mateo", "luna", "nico", "rosa", "pedro"]),
            _s("nico", "¿Ven? Solo estaba esperando que alguien saludara.",
               "saludar", "alegre", "atardecer", ["nico", "luna", "mateo"]),
            _s("narrador", "¿Tú qué regla rara romperías en tu pueblo?",
               "atardecer", "esperanza", "atardecer",
               ["mateo", "luna", "pedro", "rosa"]),
        ],
    },
    {
        "title": "En este pueblo el pan se pagaba con recuerdos",
        "description": "Historia corta original del pueblo. #shorts #historia",
        "tags": ["shorts", "historia", "pueblo", "animación"],
        "scenes": [
            _s("narrador", "En este pueblo, el pan no se pagaba con dinero. Se pagaba con recuerdos.",
               "tienda", "neutro", "dia", ["luis", "rosa", "luna"]),
            _s("luis", "Un bolillo, doña Rosa. ¿Qué recuerdo me deja hoy?",
               "tienda", "alegre", "dia", ["luis", "rosa"]),
            _s("rosa", "El día que mi esposo me regaló la primera flor.",
               "hablar", "triste", "dia", ["rosa", "luis"]),
            _s("narrador", "Cada recuerdo quedaba guardado en un frasco de la tienda.",
               "tienda", "neutro", "dia", ["luis", "mateo", "luna"]),
            _s("luna", "Luis, ¿por qué tu frasco está vacío?",
               "senalar", "triste", "dia", ["luna", "luis"]),
            _s("luis", "Porque yo nunca tuve tiempo de hacer recuerdos, Luna.",
               "hablar", "triste", "atardecer", ["luis", "luna"]),
            _s("narrador", "Esa tarde, el pueblo entero llegó a la tienda sin comprar nada.",
               "llegar", "esperanza", "atardecer",
               ["mateo", "pedro", "rosa", "sofia"]),
            _s("pedro", "Hoy pagamos nosotros, Luis. Trajimos recuerdos para ti.",
               "grupo", "esperanza", "atardecer", ["pedro", "luis", "mateo"]),
            _s("rosa", "Este es del día que abriste la tienda, ¿te acuerdas?",
               "hablar", "alegre", "atardecer", ["rosa", "luis"]),
            _s("tomas", "¡Y este es de cuando me curaste la rodilla!",
               "celebrar", "alegre", "atardecer", ["tomas", "luis", "sofia"]),
            _s("narrador", "Al caer el sol, el frasco de Luis ya no cabía de recuerdos.",
               "grupo", "esperanza", "atardecer",
               ["luis", "mateo", "luna", "rosa", "pedro"]),
            _s("luis", "Resulta que sí tenía recuerdos... solo estaban en ustedes.",
               "hablar", "esperanza", "atardecer", ["luis", "luna", "mateo"]),
            _s("narrador", "¿Qué recuerdo dejarías tú por un pan calientito?",
               "atardecer", "esperanza", "atardecer",
               ["mateo", "luna", "luis", "rosa"]),
        ],
    },
    {
        "title": "En este pueblo las sombras llegaban tarde",
        "description": "Historia corta original del pueblo. #shorts #historia",
        "tags": ["shorts", "historia", "pueblo", "animación"],
        "scenes": [
            _s("narrador", "En este pueblo, las sombras siempre llegaban cinco minutos tarde.",
               "caminar", "neutro", "dia", ["mateo", "tomas", "sofia"]),
            _s("sofia", "¡Mira, Tomás! Tu sombra todavía viene en la esquina.",
               "senalar", "alegre", "dia", ["sofia", "tomas"]),
            _s("tomas", "Es que mi sombra se distrae con todo.",
               "hablar", "alegre", "dia", ["tomas", "sofia", "luna"]),
            _s("narrador", "Pero un día, la sombra de Mateo no llegó. Ni tarde, ni nunca.",
               "grupo", "tenso", "dia", ["mateo", "pedro", "rosa"]),
            _s("pedro", "Sin sombra no hay camino de regreso, mijo.",
               "hablar", "tenso", "dia", ["pedro", "mateo"]),
            _s("mateo", "Entonces voy a buscarla antes de que oscurezca.",
               "bosque", "tenso", "atardecer", ["mateo", "luna"]),
            _s("luna", "¡Ahí! Está sentada junto al árbol viejo, llorando.",
               "senalar", "triste", "atardecer", ["luna", "mateo"]),
            _s("narrador", "La sombra estaba cansada de cargar los miedos de Mateo.",
               "hablar", "triste", "atardecer", ["mateo", "luna"]),
            _s("mateo", "Perdóname. Desde hoy los cargamos entre los dos.",
               "proteger", "esperanza", "atardecer", ["mateo", "luna"]),
            _s("narrador", "La sombra se levantó, se sacudió el polvo... y volvió a sus pies.",
               "celebrar", "esperanza", "atardecer",
               ["mateo", "luna", "tomas", "sofia"]),
            _s("rosa", "¡Volvió! Y llegó puntual por primera vez.",
               "saludar", "alegre", "atardecer", ["rosa", "pedro", "mateo"]),
            _s("narrador", "Dicen que ahora la sombra de Mateo camina un paso adelante.",
               "despedida", "esperanza", "atardecer", ["mateo", "luna"]),
            _s("narrador", "¿Tu sombra también llega tarde, o solo la mía?",
               "atardecer", "esperanza", "atardecer",
               ["mateo", "luna", "pedro", "rosa"]),
        ],
    },
]


def script_template(topic: str = "", scenes: int = 14, today=None):
    """Plantilla local: rota 3 historias por día (y por tema si hay)."""
    day = (today or date.today()).timetuple().tm_yday
    if topic:
        day += int(hashlib.sha256(topic.encode()).hexdigest()[:4], 16)
    story = json.loads(json.dumps(
        TEMPLATE_STORIES[day % len(TEMPLATE_STORIES)]))
    return validate_script(story), 0.0


def script_auto(topic: str, scenes: int = 14):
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


def get_script(provider: str, topic: str, scenes: int = 14):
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
def edge_tts_command(text: str, speaker: str, out_path: Path):
    voice, pitch, rate = EDGE_VOICES.get(speaker, EDGE_VOICES["narrador"])
    # pitch/rate con "=" porque los negativos empiezan con "-"
    return [sys.executable, "-m", "edge_tts", "--voice", voice,
            f"--pitch={pitch}", f"--rate={rate}", "--text", text,
            "--write-media", str(out_path)]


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
    return max(1.6, len(text.split()) / 2.55)


def make_silence(dest: Path, seconds: float):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
         "-t", f"{seconds:.2f}", "-q:a", "9", str(dest)],
        check=True, capture_output=True)


def generate_voice(text: str, speaker: str, dest: Path, engine: str) -> str:
    """Genera una línea; devuelve qué motor sonó ('edge'|'local'|'silence').

    Nunca truena: si edge-tts falla (red, SSL, lo que sea), la línea
    sale con silencio de la duración estimada y subtítulos.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    if engine == "edge":
        for _ in range(2):
            try:
                r = subprocess.run(edge_tts_command(text, speaker, dest),
                                   capture_output=True, text=True,
                                   timeout=120)
                if (r.returncode == 0 and dest.exists()
                        and dest.stat().st_size > 0):
                    return "edge"
            except Exception:
                pass
            dest.unlink(missing_ok=True)
        print(f"  edge-tts falló en {dest.name} ({speaker}); "
              "silencio + subtítulos.")
    elif engine == "local":
        tts = Path("/opt/hatch/bin/tts")
        if tts.exists():
            try:
                subprocess.run(
                    [str(tts), "speak", "--voice",
                     LOCAL_VOICES.get(speaker, LOCAL_VOICES["narrador"]),
                     "--language", "es", "--output", str(dest),
                     "--text-stdin"],
                    input=text.encode(), check=True, capture_output=True,
                    timeout=180)
                if dest.exists() and dest.stat().st_size > 0:
                    return "local"
            except Exception as e:
                print(f"  tts local falló en {dest.name} ({e}); silencio.")
                dest.unlink(missing_ok=True)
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
    hero_name = speaker if speaker in c else names[0]
    others = [n for n in names if n != hero_name][:4]
    hero = c[hero_name]
    smile = SMILE.get(scene_cfg["mood"], 0.55)
    action = scene_cfg["action"]
    people = []
    extra = lambda: None  # noqa: E731
    cam_side = 1 if index % 2 == 0 else -1

    # reparto base: héroe al centro, resto en semicírculo
    _place(hero, 0, 6.4, yaw=math.pi, smile=smile)
    for name, (x, z, yaw) in zip(others, RING):
        _place(c[name], x, z, yaw=math.pi + yaw, smile=smile,
               bounce=abs(math.sin(t * 6 + x * 2)) * 0.05)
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
        _place(hero, 2.6, 7.6, yaw=math.pi + 0.7, smile=smile,
               arm_r=1.35, arm_r_side=0.25)
        for i, name in enumerate(others[:2]):
            _place(c[name], 0.9 - i * 1.9, 6.1 + i * 0.4,
                   yaw=math.pi - 0.55 + i * 0.3, smile=smile,
                   arm_l=1.2, arm_l_side=0.25)
        cam = Camera(vlerp((-1.8, 2.9, 0.2), (-1.4, 2.7, 1.2), smooth(p)),
                     (1.6, 2.0, 7.4))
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
    elif action == "grupo":
        for name in others:
            c[name].bounce = abs(math.sin(t * 6.5 + c[name].pos[0] * 2)) * 0.09
        hero.bounce = abs(math.sin(t * 6)) * 0.07
        hero.arm_l = 0.9
        hero.arm_r = 0.9
        cam = Camera(vlerp((2.7 * cam_side, 3.2, -1.6),
                           (2.3 * cam_side, 3.0, -0.3), smooth(p)),
                     (0, 2.0, 6.6))
    else:  # hablar (y cualquier acción desconocida)
        hero.arm_r = 0.85 + math.sin(t * 5.5) * 0.25
        hero.arm_r_side = 0.3
        hero.head_tilt = math.sin(t * 2.2) * 0.14
        hero.bounce = abs(math.sin(t * 5)) * 0.05
        cam = Camera(vlerp((2.0 * cam_side, 2.7, -0.9),
                           (1.6 * cam_side, 2.55, 0.2), smooth(p)),
                     (0, 2.0, 6.3))
    # encuadre según estatura: niños más cerca, Mateo más lejos
    k = clamp(hero.height / 2.7, 0.72, 1.35)
    cam = Camera(cam.target + (cam.pos - cam.target) * k, cam.target)
    people.append(hero)
    return people, hero, cam, extra


# extra() necesita la escena en construcción; se pasa por aquí para
# no cambiar la firma de choreograph en cada acción.
scene_holder = [None]


class Story:
    """Guion + duraciones de voz; sabe dibujar cualquier instante t."""

    def __init__(self, script: dict, voice_durations: list):
        self.script = script
        self.scenes = script["scenes"]
        self.voices = voice_durations
        self.durations = [VOICE_LEAD + v + 0.45 for v in voice_durations]
        self.starts = np.cumsum([0] + self.durations[:-1]).tolist()
        self.total = sum(self.durations)

    def shot_at(self, t: float):
        acc = 0.0
        for i, d in enumerate(self.durations):
            if t < acc + d:
                return i, (t - acc) / d, t - acc
            acc += d
        return len(self.durations) - 1, 1.0, self.durations[-1]

    def frame(self, t: float):
        i, p, local = self.shot_at(t)
        cfg = self.scenes[i]
        scene = Scene()
        scene_holder[0] = scene
        build_town(scene, t)
        build_forest(scene, z=25.0)
        if cfg["action"] in ("huir", "proteger") and \
                cfg["mood"] == "tenso":
            monster = Monster(pos=(1.8, 0, lerp(17, 12.5, smooth(p))),
                              yaw=math.pi - 0.15, walk=t * 6,
                              roar=0.6 + 0.4 * math.sin(t * 3))
            draw_monster(scene, monster)
        people, hero, cam, extra = choreograph(cfg, t, p, i)
        # boca del que habla mientras suena su voz
        if cfg["speaker"] != "narrador" and \
                VOICE_LEAD <= local <= VOICE_LEAD + self.voices[i]:
            hero.talk = clamp(0.55 + 0.45 * math.sin(t * 17.0)
                              * math.sin(t * 6.3 + 1.0))
        for ch in people:
            draw_character(scene, ch)
        extra()
        img = render(scene, cam, mood=SKY.get(cfg["setting"], "day"))
        cap_p = clamp((local - VOICE_LEAD) / max(self.voices[i], 0.1))
        return draw_caption(img, cfg["text"], cap_p)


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


def build_music(story: Story, path: Path):
    sr = 44100
    n = int(story.total * sr)
    audio = np.zeros(n)

    def chord(freqs, start, dur, vol, decay=1.8):
        i0, i1 = int(start * sr), min(n, int((start + dur) * sr))
        if i0 >= n:
            return
        tt = np.arange(i1 - i0) / sr
        env = np.exp(-tt * decay) * np.minimum(1, tt * 30)
        sig = sum(np.sin(2 * np.pi * f * tt)
                  + 0.35 * np.sin(4 * np.pi * f * tt)
                  for f in freqs) / len(freqs)
        audio[i0:i1] += vol * env * sig

    for i, cfg in enumerate(story.scenes):
        mood = cfg["mood"]
        progression = CHORDS.get(mood, CHORDS["neutro"])
        beat = BEAT.get(mood, 1.15)
        start = story.starts[i]
        end = start + story.durations[i]
        k, tt = 0, start
        while tt < end:
            chord(progression[k % len(progression)], tt, beat * 1.9,
                  0.15, decay=1.4 if mood == "triste" else 1.9)
            tt += beat
            k += 1
    audio = np.clip(audio, -0.95, 0.95)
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

    music = work / "music.wav"
    build_music(story, music)
    inputs = ["-i", str(silent), "-i", str(music)]
    filters = ["[1:a]volume=0.55[mus]"]
    labels = ["[mus]"]
    for i in range(len(story.scenes)):
        f = audio_dir / f"{i + 1:02d}.mp3"
        if not f.exists():
            continue
        inputs += ["-i", str(f)]
        idx = len(labels) + 1
        delay = int((story.starts[i] + VOICE_LEAD) * 1000)
        filters.append(f"[{idx}:a]adelay={delay}|{delay},volume=1.15[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels)
                   + f"amix=inputs={len(labels)}:normalize=0,"
                     "alimiter=limit=0.95[aout]")
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
         "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "160k", "-t", f"{story.total:.3f}",
         str(dest)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dest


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
    ap.add_argument("--scenes", type=int, default=14)
    ap.add_argument("--name", default=f"short-{date.today()}")
    ap.add_argument("--tts", choices=["edge", "local", "silence"],
                    default="edge")
    ap.add_argument("--fps", type=int, default=30,
                    help="30 en la nube; baja solo para pruebas rápidas")
    ap.add_argument("--workers", type=int, default=None)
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
    durations, engines = [], []
    for i, cfg in enumerate(script["scenes"]):
        dest = audio_dir / f"{i + 1:02d}.mp3"
        engine = generate_voice(cfg["text"], cfg["speaker"], dest, args.tts)
        engines.append(engine)
        durations.append(probe_duration(dest) or estimate_seconds(cfg["text"]))
        print(f"    {i + 1:02d} {cfg['speaker']}: {engine} "
              f"({durations[-1]:.1f}s)", flush=True)
    story = Story(script, durations)

    if args.stills:
        for i in range(len(script["scenes"])):
            story.frame(story.starts[i] + story.durations[i] * 0.55).save(
                work / f"still-{i + 1:02d}.png")
        print(f"Fotos listas en {work} (total {story.total:.1f}s)")
        return 0

    print(f"3/4 Renderizando 3D a {args.fps} fps "
          f"({story.total:.1f}s de video)…", flush=True)
    video = work / f"{args.name}.mp4"
    render_video(story, work, video, fps=args.fps, workers=args.workers)

    meta = {k: script[k] for k in ("title", "description", "tags")}
    meta.update({
        "ai_generated": True,
        "script_provider": provider_used,
        "script_cost_usd": round(cost, 4),
        "voice_engines": engines,
        "duration_seconds": round(story.total, 1),
        "fps": args.fps,
    })
    (work / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    size_mb = video.stat().st_size / 1e6
    print(f"4/4 Listo: {video} ({story.total:.1f}s, {size_mb:.1f} MB) · "
          "metadatos en metadata.json", flush=True)

    if args.upload:
        # Siempre privado: Christian revisa y publica él.
        os.environ["YOUTUBE_PRIVACY"] = "private"
        from youtube_upload import upload
        print("Subiendo a YouTube (privado)…", flush=True)
        vid = upload(video, meta)
        print(f"Subido en privado: https://youtu.be/{vid}")
        print("Revísalo y publícalo tú desde YouTube Studio.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
