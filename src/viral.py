#!/usr/bin/env python3
"""v21 viral: metadatos gancho y captions multiplataforma.

El Pueblo Raro publica la misma historia en YouTube Shorts, Instagram
Reels y TikTok. Este módulo arma, sin gastar dinero ni tocar cuentas:

- título gancho (pregunta/curiosidad + emoji) por historia,
- descripción de YouTube con primera línea gancho y hashtags,
- tags ampliados,
- caption listo para Instagram Reels y caption para TikTok
  (hashtags distintos por plataforma),
- pack de publicación: video + captions .txt + captions.json en la
  carpeta de salida, para subir a mano o automatizar después.

La automatización de cada red (cuentas, tokens, revisión de apps)
está documentada en README.md, sección «Redes sociales».
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CANAL = "El Pueblo Raro"
HANDLE = "@El.PuebloRaro"

HASHTAGS_BASE = ["#ElPuebloRaro", "#HistoriasAnimadas", "#Shorts",
                 "#animacion3d", "#historiascortas"]
HASHTAGS_YOUTUBE = HASHTAGS_BASE + ["#historias", "#pueblo"]
HASHTAGS_INSTAGRAM = ["#ElPuebloRaro", "#reels", "#reelsinstagram",
                      "#historiasanimadas", "#animacion3d",
                      "#historiascortas", "#cuentos", "#parati",
                      "#viral", "#pueblo"]
HASHTAGS_TIKTOK = ["#ElPuebloRaro", "#fyp", "#parati", "#viral",
                   "#historiasanimadas", "#animacion3d",
                   "#historiascortas", "#cuentos", "#pueblo"]

# Título gancho por historia de la rotación (clave = fragmento del
# título original). Pregunta/curiosidad + emoji, máx. 100 caracteres.
HOOK_TITLES = {
    "canción": "¿Y si cada persona tuviera su propia canción? 🎵😱",
    "huellas": "¿Y si tus huellas brillaran según tu emoción? ✨👣",
    "puertas": "¿Y si las puertas de tu casa llevaran a AYER? 🚪⏰",
    "gravedad": "¿Y si la gravedad se apagara los jueves? 🌎😱",
    "perros": "¿Y si solo los perros tuvieran poderes? 🐶⚡",
    "abuela": "¿Y si tu abuela llevara 10 años dejándote pistas? 👵🔎",
    "fuente": "Pedí un deseo en la fuente… y el pueblo se secó ⛲😱",
    "sombras": "¿Y si tu sombra llegara 5 minutos tarde? 😱👤",
    "espejos": "¿Y si tu espejo mostrara el reflejo de AYER? 🪞😱",
    "árboles": "Los árboles caminan de noche… ¿a dónde van? 🌳🌙",
    "arboles": "Los árboles caminan de noche… ¿a dónde van? 🌳🌙",
}

PREGUNTA_CIERRE = "¿En tu pueblo pasaría algo así? Cuéntame en los comentarios 👇"


def hook_title(title: str) -> str:
    """Título gancho para un título de historia; genérico si es nueva."""
    low = (title or "").lower()
    for clave, gancho in HOOK_TITLES.items():
        if clave in low:
            return gancho
    limpio = re.sub(r"^en este pueblo[,\s]*", "", (title or "").strip(),
                    flags=re.I)
    if limpio:
        return f"¿Y si {limpio[0].lower()}{limpio[1:]}? 😱"[:100]
    return "¿Y si en tu pueblo pasara esto? 😱"


def _sin_hashtags(texto: str) -> str:
    return re.sub(r"#\w+", "", texto or "").strip(" \n")


def viral_description(title: str, description: str = "") -> str:
    """Descripción YouTube: gancho, resumen, pregunta y hashtags."""
    gancho = hook_title(title)
    resumen = _sin_hashtags(description) or (
        f"En {CANAL} hay una regla que nadie se atreve a romper… "
        "y Chris está a punto de descubrir por qué.")
    partes = [gancho, "", resumen, "", PREGUNTA_CIERRE, "",
              f"Historias animadas nuevas todos los días en {CANAL} 🏘️",
              " ".join(HASHTAGS_YOUTUBE)]
    return "\n".join(partes)


def viral_tags(tags=None) -> list:
    base = ["el pueblo raro", "historias animadas", "shorts",
            "animacion 3d", "historias cortas", "cuentos",
            "pueblo", "historia"]
    out = []
    for t in list(tags or []) + base:
        t = str(t).strip().lower()[:40]
        if t and t not in out:
            out.append(t)
    return out[:15]


def caption_instagram(title: str, description: str = "") -> str:
    resumen = _sin_hashtags(description)
    lineas = [hook_title(title), ""]
    if resumen:
        lineas += [resumen, ""]
    lineas += [PREGUNTA_CIERRE,
               f"Síguenos para una historia rara cada día 🏘️ {HANDLE}",
               "", " ".join(HASHTAGS_INSTAGRAM)]
    return "\n".join(lineas)


def caption_tiktok(title: str, description: str = "") -> str:
    # TikTok: corto, gancho primero, hashtags de descubrimiento.
    return (f"{hook_title(title)}\n"
            f"{PREGUNTA_CIERRE}\n"
            f"{' '.join(HASHTAGS_TIKTOK)}")


def captions(title: str, description: str = "") -> dict:
    return {
        "youtube_title": hook_title(title),
        "youtube_description": viral_description(title, description),
        "instagram_caption": caption_instagram(title, description),
        "tiktok_caption": caption_tiktok(title, description),
        "hashtags": {
            "youtube": HASHTAGS_YOUTUBE,
            "instagram": HASHTAGS_INSTAGRAM,
            "tiktok": HASHTAGS_TIKTOK,
        },
    }


def enrich_script(script: dict) -> dict:
    """Agrega metadatos virales a un guion validado (idempotente)."""
    title = script.get("title", "")
    desc = script.get("description", "")
    # Si la descripción ya es viral, no la dupliques.
    if "#ElPuebloRaro" not in desc:
        script["description"] = viral_description(title, desc)
    script["hook_title"] = hook_title(title)
    script["tags"] = viral_tags(script.get("tags"))
    script["captions"] = captions(title, desc)
    return script


def write_platform_pack(work, video_name: str, script: dict) -> dict:
    """Deja captions listos junto al video para IG/TikTok/YouTube."""
    work = Path(work)
    caps = script.get("captions") or captions(
        script.get("title", ""), script.get("description", ""))
    pack = {"video": video_name, "canal": CANAL, "handle": HANDLE,
            **caps, "tags": script.get("tags", [])}
    (work / "captions.json").write_text(
        json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "caption-instagram.txt").write_text(
        caps["instagram_caption"] + "\n", encoding="utf-8")
    (work / "caption-tiktok.txt").write_text(
        caps["tiktok_caption"] + "\n", encoding="utf-8")
    (work / "caption-youtube.txt").write_text(
        caps["youtube_title"] + "\n\n" + caps["youtube_description"] + "\n",
        encoding="utf-8")
    return pack
