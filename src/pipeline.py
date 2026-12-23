#!/usr/bin/env python3
"""Prototipo de Shorts con IA gratis / de bajo costo.

Cadena completa: idea+guion -> imágenes -> voz -> edición (FFmpeg) ->
metadatos -> subida privada a YouTube (opcional, con aprobación).

Proveedores de guion (--provider):
  claude      API de Anthropic (bajo costo, modelo Haiku por defecto).
              Requiere ANTHROPIC_API_KEY. Ojo: la suscripción de Claude
              (claude.ai) NO incluye la API; es saldo aparte.
  pollinations Texto gratis sin llave (nivel clásico, con límites).
  template    Sin IA ni internet: guion de ejemplo para probar la edición.

Imágenes (--images):
  pollinations Gratis sin llave, 1 imagen cada ~45 s por IP, con logo.
  local        Tarjetas generadas con Pillow (sin internet, para probar).

Voz: edge-tts (gratis, voces de Microsoft Edge). Si no está instalado,
se genera silencio de la duración estimada y el video lleva subtítulos.

Nada se sube solo: la subida requiere --upload y siempre entra como
privado salvo que cambies YOUTUBE_PRIVACY a propósito.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import textwrap
import time
import urllib.parse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
STATE = ROOT / "state.json"

# Precios de referencia (USD por millón de tokens), dic 2026.
CLAUDE_PRICES = {"claude-haiku-5-5": (0.10, 0.50)}


# ---------------------------------------------------------------- guion
SPEAKERS = ("narrador", "personaje_a", "personaje_b")


def script_prompt(topic: str, lang: str, scenes: int) -> str:
    return (
        f"Escribe un guion original para un YouTube Short de unos 35 segundos "
        f"en formato historia de pueblo con diálogo, sobre: {topic}. "
        f"Idioma: {lang}. Nada de copiar historias virales ni usar personajes "
        f"con copyright; inventa dos personajes propios y dales nombre: "
        f"personaje_a (voz masculina) y personaje_b (voz femenina). "
        f"Responde SOLO con JSON válido, sin markdown, con esta forma:\n"
        f'{{"title": "...", "description": "...", "tags": ["..."], '
        f'"scenes": [{{"speaker": "narrador|personaje_a|personaje_b", '
        f'"name": "nombre de quien habla, o Narrador", '
        f'"narration": "frase corta hablada", '
        f'"image_prompt": "prompt en inglés, estilo animación 3D bloque, '
        f'personajes originales consistentes, vertical", '
        f'"caption": "Nombre: frase corta"}}]}}\n'
        f"Exactamente {scenes} escenas cortas. La primera es del narrador y "
        f"engancha en 2 segundos (empieza tipo «En este pueblo…» sin copiar "
        f"frases virales); después alterna diálogo entre los dos personajes, "
        f"con el narrador solo para giros. La última cierra con un giro o "
        f"pregunta que invite a comentar. Cada frase: máximo 12 palabras. "
        f"Repite en cada image_prompt la descripción física y ropa de los "
        f"personajes para que se vean iguales en todas las escenas."
    )


def parse_script(raw: str) -> dict:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("El modelo no devolvió JSON")
    data = json.loads(raw[start : end + 1])
    if not data.get("scenes"):
        raise ValueError("JSON sin escenas")
    for s in data["scenes"]:
        speaker = str(s.get("speaker", "narrador")).strip().lower()
        aliases = {"narrator": "narrador", "a": "personaje_a",
                   "b": "personaje_b", "personaje a": "personaje_a",
                   "personaje b": "personaje_b"}
        speaker = aliases.get(speaker, speaker)
        s["speaker"] = speaker if speaker in SPEAKERS else "narrador"
        s.setdefault("name", "Narrador" if s["speaker"] == "narrador" else "Personaje")
        s.setdefault("caption", f"{s['name']}: {s['narration']}"[:70])
        s.setdefault("image_prompt", s["narration"])
    data.setdefault("title", "Historia corta")
    data.setdefault("description", "")
    data.setdefault("tags", ["shorts", "historia"])
    return data


def script_claude(topic: str, lang: str, scenes: int) -> tuple[dict, float]:
    import requests

    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("Falta ANTHROPIC_API_KEY (saldo de API, no la suscripción).")
    model = os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5")
    r = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        json={
            "model": model,
            "max_tokens": 1500,
            "messages": [{"role": "user", "content": script_prompt(topic, lang, scenes)}],
        },
        timeout=120,
    )
    r.raise_for_status()
    body = r.json()
    text = "".join(b.get("text", "") for b in body["content"] if b["type"] == "text")
    usage = body.get("usage", {})
    pin, pout = CLAUDE_PRICES.get(model, (1.0, 5.0))
    cost = usage.get("input_tokens", 0) / 1e6 * pin + usage.get("output_tokens", 0) / 1e6 * pout
    return parse_script(text), cost


def script_pollinations(topic: str, lang: str, scenes: int) -> tuple[dict, float]:
    import requests

    prompt = urllib.parse.quote(script_prompt(topic, lang, scenes))
    r = requests.get(f"https://text.pollinations.ai/{prompt}", timeout=180)
    r.raise_for_status()
    return parse_script(r.text), 0.0


def script_template(topic: str, lang: str, scenes: int) -> tuple[dict, float]:
    # Formato historia de pueblo: narrador + diálogo entre dos personajes
    # originales (Mateo, chamarra verde; Luna, gorra roja).
    look = ("3D blocky animation, original characters Mateo in a green jacket "
            "and Luna in a red cap, small Mexican town, vertical")
    base = [
        ("narrador", "Narrador",
         "En este pueblo, nadie abría la tienda después de las nueve.",
         f"{look}, closed corner store at night, single streetlight"),
        ("personaje_a", "Mateo",
         "Luna, ¿escuchaste eso? Viene de adentro.",
         f"{look}, Mateo pressing his ear to the store door, night"),
        ("personaje_b", "Luna",
         "Seguro es el gato del dueño, como siempre.",
         f"{look}, Luna shrugging with a flashlight, night"),
        ("personaje_a", "Mateo",
         "Los gatos no dicen mi nombre, Luna.",
         f"{look}, Mateo scared, stepping back from the door"),
        ("narrador", "Narrador",
         "Entonces la cortina se movió… y la luz se encendió sola.",
         f"{look}, store light turning on by itself behind a curtain"),
        ("personaje_b", "Luna",
         "¡Corre! ¡No mires atrás!",
         f"{look}, Luna pulling Mateo by the sleeve, running"),
        ("personaje_a", "Mateo",
         "¡Espera! En la ventana hay una nota con tu nombre.",
         f"{look}, handwritten note taped inside the store window"),
        ("personaje_b", "Luna",
         "Dice: «Mañana traigan la llave que escondió su abuelo».",
         f"{look}, Luna reading the note, flashlight shaking"),
        ("narrador", "Narrador",
         "¿Tú entrarías mañana… o fingirías que nunca viste nada?",
         f"{look}, both staring at the glowing store window, cliffhanger"),
    ][:scenes]
    return {
        "title": "En este pueblo nadie abría la tienda de noche",
        "description": "Historia corta original generada con IA. #shorts #historia",
        "tags": ["shorts", "historia", "animación", "pueblo"],
        "scenes": [
            {"speaker": sp, "name": nm, "narration": n, "image_prompt": p,
             "caption": f"{nm}: {n}"}
            for sp, nm, n, p in base
        ],
    }, 0.0


def script_auto(topic: str, lang: str, scenes: int) -> tuple[dict, float]:
    """Claude si hay llave de API; si no (o si falla), guion gratis.

    Así el primer video se puede probar sin meter saldo en Anthropic:
    basta subir el repo y apretar Run workflow. Cuando agregues el
    secreto ANTHROPIC_API_KEY, el robot cambia solo a Claude.
    """
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return script_claude(topic, lang, scenes)
        except Exception as e:
            print(f"  Claude falló ({e}); uso guion gratis de respaldo.")
    else:
        print("  Sin ANTHROPIC_API_KEY: uso guion gratis (Pollinations).")
    try:
        return script_pollinations(topic, lang, scenes)
    except Exception as e:
        print(f"  Pollinations falló ({e}); uso guion de respaldo.")
        return script_template(topic, lang, scenes)


PROVIDERS = {"auto": script_auto, "claude": script_claude,
             "pollinations": script_pollinations, "template": script_template}


# ---------------------------------------------------------------- imágenes
def image_pollinations(prompt: str, dest: Path, seed: int) -> bool:
    import requests

    url = ("https://image.pollinations.ai/prompt/"
           + urllib.parse.quote(prompt)
           + f"?width=576&height=1024&seed={seed}&safe=true")
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=300)
        except Exception as e:
            print(f"  Pollinations imágenes falló ({e}); uso respaldo local.")
            return False
        if r.ok and r.headers.get("content-type", "").startswith("image"):
            dest.write_bytes(r.content)
            return True
        try:
            wait = int(r.headers.get("Retry-After", "45"))
        except ValueError:
            wait = 45
        print(f"  Pollinations ocupado ({r.status_code}); espero {wait}s…")
        if attempt < 2:
            time.sleep(min(wait, 90))
    return False


def image_local(prompt: str, caption: str, dest: Path, seed: int) -> bool:
    from PIL import Image, ImageDraw, ImageFont

    rng = random.Random(seed)
    top = tuple(rng.randint(20, 90) for _ in range(3))
    bottom = tuple(rng.randint(120, 220) for _ in range(3))
    img = Image.new("RGB", (720, 1280))
    d = ImageDraw.Draw(img)
    for y in range(1280):
        t = y / 1280
        d.line([(0, y), (720, y)],
               fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    for _ in range(40):  # bloques decorativos estilo voxel
        x, y, s = rng.randint(0, 660), rng.randint(0, 1220), rng.randint(20, 70)
        c = tuple(rng.randint(60, 255) for _ in range(3))
        d.rectangle([x, y, x + s, y + s], fill=c)
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
    except OSError:
        font = ImageFont.load_default()
    lines = textwrap.wrap(caption, 22)
    d.multiline_text((360, 640), "\n".join(lines), font=font, fill="white",
                     anchor="mm", align="center", stroke_width=3, stroke_fill="black")
    img.save(dest)
    return True


# ---------------------------------------------------------------- voz
# Una voz por personaje: narrador grave, personaje_a masculina,
# personaje_b femenina. Solo voces es-MX seguras de edge-tts.
VOICE_BY_SPEAKER = {
    "narrador": ("es-MX-JorgeNeural", "-15Hz"),
    "personaje_a": ("es-MX-JorgeNeural", "+10Hz"),
    "personaje_b": ("es-MX-DaliaNeural", "+0Hz"),
}


def tts_edge(text: str, dest: Path, voice: str, pitch: str = "+0Hz") -> bool:
    try:
        subprocess.run(
            [sys.executable, "-m", "edge_tts", "--voice", voice,
             "--pitch", pitch, "--text", text, "--write-media", str(dest)],
            check=True, capture_output=True, timeout=180)
        return dest.exists() and dest.stat().st_size > 0
    except Exception as e:  # sin edge-tts o sin red
        print(f"  edge-tts no disponible ({e}); uso silencio.")
        return False


def silence(dest: Path, seconds: float) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
         "-t", f"{seconds:.2f}", "-q:a", "9", str(dest)],
        check=True, capture_output=True)


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True).stdout
    return float(out.strip())


# ---------------------------------------------------------------- edición
def ass_time(sec: float) -> str:
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def render(scenes: list[dict], work: Path, dest: Path) -> None:
    """Ken Burns por escena + subtítulos quemados + concat con FFmpeg."""
    clips, subs, t = [], [], 0.0
    for i, s in enumerate(scenes):
        dur = s["duration"]
        clip = work / f"clip{i}.mp4"
        frames = max(int(dur * 30), 30)
        vf = (
            "scale=1440:2560:force_original_aspect_ratio=increase,"
            "crop=1440:2560,"
            f"zoompan=z='min(zoom+0.0012,1.18)':d={frames}:"
            "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280:fps=30,"
            "format=yuv420p"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(s["image"]),
             "-i", str(s["audio"]), "-vf", vf, "-af", "apad",
             "-t", f"{dur:.2f}",
             "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac",
             str(clip)],
            check=True, capture_output=True)
        clips.append(clip)
        style = {"personaje_a": "VozA", "personaje_b": "VozB"}.get(
            s.get("speaker", "narrador"), "Main")
        subs.append((t, t + dur, s["caption"], style))
        t += dur

    ass = work / "subs.ass"
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 720", "PlayResY: 1280",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, "
        "BorderStyle, Outline, Alignment, MarginV",
        "Style: Main,DejaVu Sans,52,&HFFFFFF,&H000000,1,4,2,120",
        "Style: VozA,DejaVu Sans,52,&H00E5FF,&H000000,1,4,2,120",
        "Style: VozB,DejaVu Sans,52,&H00C87AFF,&H000000,1,4,2,120",
        "[Events]",
        "Format: Layer, Start, End, Style, Text",
    ]
    for a, b, text, style in subs:
        clean = text.replace("\n", " ").replace("{", "").replace("}", "")
        lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},{style},{clean}")
    ass.write_text("\n".join(lines), encoding="utf-8")

    listing = work / "concat.txt"
    listing.write_text("".join(f"file '{c.name}'\n" for c in clips))
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-vf", f"ass={ass.name}", "-c:v", "libx264", "-preset", "veryfast",
         "-c:a", "copy", str(dest)],
        check=True, capture_output=True, cwd=work)


# ---------------------------------------------------------------- guardas
def check_daily_cap(cap: int) -> None:
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    today = str(date.today())
    if state.get("date") == today and state.get("videos", 0) >= cap:
        raise SystemExit(f"Tope diario alcanzado ({cap}). Sube MAX_VIDEOS_PER_DAY si quieres.")
    state = {"date": today, "videos": state.get("videos", 0) + 1
             if state.get("date") == today else 1}
    STATE.write_text(json.dumps(state))


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--topic",
                    default="en un pueblo, una tienda que nadie abre de noche")
    ap.add_argument("--provider", choices=PROVIDERS, default="auto")
    ap.add_argument("--images", choices=["pollinations", "local"], default="pollinations")
    ap.add_argument("--lang", default="español mexicano")
    ap.add_argument("--scenes", type=int, default=9)
    ap.add_argument("--voice", default=os.environ.get("TTS_VOICE", "es-MX-JorgeNeural"))
    ap.add_argument("--upload", action="store_true",
                    help="Sube a YouTube (privado por defecto) tras generar.")
    ap.add_argument("--name", default="short")
    args = ap.parse_args()

    check_daily_cap(int(os.environ.get("MAX_VIDEOS_PER_DAY", "3")))
    work = OUT / args.name
    work.mkdir(parents=True, exist_ok=True)

    print(f"1/4 Guion con {args.provider}…")
    script, cost = PROVIDERS[args.provider](args.topic, args.lang, args.scenes)
    print(f"    «{script['title']}» · costo guion ≈ US${cost:.4f}")

    print(f"2/4 Imágenes ({args.images}) y voz…")
    for i, s in enumerate(script["scenes"]):
        img = work / f"scene{i}.jpg"
        ok = (image_pollinations(s["image_prompt"], img, seed=1000 + i)
              if args.images == "pollinations" else False)
        if not ok:
            if args.images == "pollinations":
                print("    Pollinations falló; uso tarjeta local de respaldo.")
            image_local(s["image_prompt"], s["caption"], img, seed=1000 + i)
        s["image"] = img

        audio = work / f"scene{i}.mp3"
        voice, pitch = VOICE_BY_SPEAKER.get(s.get("speaker", "narrador"),
                                           (args.voice, "+0Hz"))
        if not tts_edge(s["narration"], audio, voice, pitch):
            silence(audio, max(2.5, len(s["narration"].split()) / 2.4))
        s["audio"] = audio
        s["duration"] = duration(audio) + 0.25
        if args.images == "pollinations" and i < len(script["scenes"]) - 1:
            time.sleep(46)  # límite del nivel gratis: 1 imagen / 45 s

    print("3/4 Editando con FFmpeg…")
    video = work / f"{args.name}.mp4"
    render(script["scenes"], work, video)

    meta = {k: script[k] for k in ("title", "description", "tags")}
    meta["ai_generated"] = True
    meta["script_cost_usd"] = round(cost, 4)
    (work / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"4/4 Listo: {video} ({duration(video):.1f}s) · metadatos en metadata.json")

    if args.upload:
        sys.path.insert(0, str(Path(__file__).parent))
        from youtube_upload import upload
        print("Subiendo a YouTube (privado)…")
        vid = upload(video, meta)
        print(f"Subido en privado: https://youtu.be/{vid}")
        print("Revísalo y publícalo tú desde YouTube Studio.")


if __name__ == "__main__":
    main()
