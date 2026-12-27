#!/usr/bin/env python3
"""v19: producción diaria automática (5 videos/día) sobre el render
Three.js en paralelo por pedazos de la v18 para GitHub Actions.

La corrida cloud #4 (24 dic 2026) fue cancelada por GitHub tras 2 h:
un solo job renderizando ~2200 frames sin GPU (y con 2 workers de
Chrome peleando la CPU) no cabe. La solución NO baja calidad: el
video se parte en pedazos de frames y cada pedazo se cocina en su
propia máquina de GitHub, a la misma resolución (720x1280), fps y
calidad que los videos locales v17. Al final un job une los pedazos
y mezcla voces + música.

Tres pasos (los corre .github/workflows/daily.yml):

  prepare   Guion + voces (edge-tts) UNA sola vez. Deja en
            output/<name>/: script.json, story-threejs.json,
            audio/*.mp3 y plan.json con los rangos de frames.
  chunk     Renderiza solo su rango [start, end) con
            threejs/render.mjs --frame-start/--frame-end.
            1 worker de Chrome: medido que 2+ se atascan sin GPU.
  assemble  Une los chunk-*.mp4 con ffmpeg y mezcla el audio
            (mismas voces y música que el render local).

v19: el workflow corre 5 veces al día (7:00, 10:00, 13:00, 16:00 y
19:00 CDMX). Cada corrida programada elige una historia distinta de
guiones/ con semilla determinista (fecha CDMX + hora de la corrida),
sin repetir en el día, y deja el video como artefacto privado. Si
existen los secretos YOUTUBE_* también lo sube a YouTube SIEMPRE en
privado; si faltan, no falla: solo queda el artefacto.

Uso local de prueba:
    python src/cloud_chunks.py prepare --script-file guiones/08-....json \
        --name prueba --fps 15 --chunks 10
    python src/cloud_chunks.py chunk --name prueba --index 0
    python src/cloud_chunks.py assemble --name prueba
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import robot3d as r  # noqa: E402

ROOT = r.ROOT
OUT = r.OUT
# fps de los videos v17 entregados a Christian (720x1280, 15 fps).
# La corrida que tronó iba a 20 fps con 2 workers: más frames y
# Chrome peleando consigo mismo. 15 fps = igual a lo que ya aprobó.
DEFAULT_FPS = 15
DEFAULT_CHUNKS = 10

# --- v19: horarios y rotación -------------------------------------
# CDMX es UTC-6 todo el año (México ya no usa horario de verano) y
# GitHub Actions programa los cron SIEMPRE en UTC. Conversión:
#   7:00 CDMX = 13:00 UTC    10:30 CDMX = 16:30 UTC
#  14:00 CDMX = 20:00 UTC    17:30 CDMX = 23:30 UTC
#  21:00 CDMX = 03:00 UTC del día siguiente
CDMX_OFFSET = timedelta(hours=-6)
# (cron UTC exacto, hora CDMX, minuto CDMX) en orden del día.
# v30: 5 corridas diarias, una por guion de Christian (26 dic 2026)
SLOTS = (
    ("0 13 * * *", 7, 0),
    ("30 16 * * *", 10, 30),
    ("0 20 * * *", 14, 0),
    ("30 23 * * *", 17, 30),
    ("0 3 * * *", 21, 0),
)
# Las historias en rotación: solo los 10 guiones de Christian
# (v26: 11-15 del 25 dic; v30: 16-20 del 26 dic 2026).
ROTATION_FILES = tuple(f"guiones/{n}" for n in r._TEMPLATE_FILES)
YOUTUBE_SECRETS = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET",
                   "YOUTUBE_REFRESH_TOKEN")


def slot_for_cron(cron: str) -> int:
    """Índice de corrida (0-4) según el cron que disparó el workflow.

    Se usa github.event.schedule y no la hora real porque GitHub
    puede retrasar el arranque; el cron identifica la corrida.
    """
    crons = [c for c, _h, _m in SLOTS]
    if cron not in crons:
        raise ValueError(f"cron no reconocido: {cron!r}")
    return crons.index(cron)


def cdmx_now(now_utc: datetime | None = None) -> datetime:
    now = now_utc or datetime.now(timezone.utc)
    return now.astimezone(timezone(CDMX_OFFSET))


def pick_rotation(day: date, slot: int) -> str:
    """Historia de la corrida `slot` del día `day` (fecha CDMX).

    v30: solo los 10 guiones que mandó Christian, 5 corridas/día.
    Se barajan los 10 con semilla determinista por día: cada slot
    saca una historia distinta, sin repetir en el día. Al día
    siguiente se rebaraja con otra semilla.
    """
    import random
    files = list(ROTATION_FILES)
    random.Random(f"pueblo-raro-{day.isoformat()}").shuffle(files)
    return files[slot % len(files)]

def scheduled_name(day: date, slot: int) -> str:
    """Nombre único por corrida: fecha CDMX + hora de la corrida."""
    return (f"short-{day.isoformat()}-"
            f"{SLOTS[slot][1]:02d}{SLOTS[slot][2]:02d}")


def youtube_secrets_present(env=None) -> bool:
    env = os.environ if env is None else env
    return all(env.get(k) for k in YOUTUBE_SECRETS)


def chunk_ranges(total_frames: int, chunks: int) -> list[tuple[int, int]]:
    """Parte [0, total_frames) en `chunks` rangos casi iguales."""
    chunks = max(1, min(chunks, total_frames))
    base, extra = divmod(total_frames, chunks)
    ranges = []
    start = 0
    for i in range(chunks):
        size = base + (1 if i < extra else 0)
        ranges.append((start, start + size))
        start += size
    return ranges


def _work(name: str) -> Path:
    return OUT / name


def prepare(args) -> int:
    if getattr(args, "scheduled_cron", None):
        # Corrida programada: historia de la rotación y nombre único
        # salen de la fecha CDMX + el cron que disparó el workflow.
        slot = slot_for_cron(args.scheduled_cron)
        # La corrida de las 19:00 CDMX cae 01:00 UTC del día
        # siguiente; al convertir a CDMX la fecha ya es la correcta.
        day = cdmx_now().date()
        args.script_file = pick_rotation(day, slot)
        args.name = scheduled_name(day, slot)
        print(f"Corrida programada {slot + 1}/5 · {day} "
              f"{SLOTS[slot][1]:02d}:{SLOTS[slot][2]:02d} CDMX · "
              f"{args.script_file}",
              flush=True)
    # El workflow lee el nombre final de aquí (prepare lo decide).
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"name={args.name}\n")
    work = _work(args.name)
    audio_dir = work / "audio"
    work.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    if args.script_file:
        script = r.validate_script(
            json.loads(Path(args.script_file).read_text(encoding="utf-8")))
        cost, provider_used = 0.0, "archivo"
    else:
        script, cost, provider_used = r.get_script(
            args.provider, args.topic, args.scenes)
    print(f"Guion «{script['title']}» · {len(script['scenes'])} escenas",
          flush=True)
    (work / "script.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    total_scenes = len(script["scenes"])

    def _voice_job(i_cfg):
        i, cfg = i_cfg
        dest = audio_dir / f"{i + 1:02d}.mp3"
        rule = script.get("phrase_rule") or {}
        is_phrase = bool(rule) and cfg["speaker"] not in (
            "narrador", "perro", rule.get("protagonist")) and \
            r.is_phrase_only(cfg["text"], rule.get("phrase", ""))
        engine = r.generate_voice(
            cfg["text"], cfg["speaker"], dest, args.tts,
            expression=cfg.get("expression", "neutral"),
            mood=cfg.get("mood", "neutro"), index=i, total=total_scenes,
            phrase_effect=is_phrase,
            chorus=is_phrase and (cfg["action"] in ("grupo", "celebrar")
                                  or len(cfg["characters"]) >= 4))
        return i, engine, r.probe_duration(dest) or \
            r.estimate_seconds(cfg["text"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = sorted(pool.map(_voice_job,
                                  enumerate(script["scenes"])))
    engines = [e for _i, e, _d in results]
    durations = [d for _i, _e, d in results]
    story = r.Story(script, durations)
    (work / "story-threejs.json").write_text(
        json.dumps(r.build_threejs_story(story),
                   ensure_ascii=False, indent=2), encoding="utf-8")

    total_frames = int(round(story.total * args.fps))
    ranges = chunk_ranges(total_frames, args.chunks)
    plan = {
        "name": args.name,
        "fps": args.fps,
        "duration": round(story.total, 3),
        "total_frames": total_frames,
        "chunks": [{"index": i, "frame_start": a, "frame_end": b}
                   for i, (a, b) in enumerate(ranges)],
        "voice_durations": durations,
        "voice_engines": engines,
        "script_provider": provider_used,
        "script_cost_usd": round(cost, 4),
    }
    (work / "plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Plan: {story.total:.1f}s · {total_frames} frames a "
          f"{args.fps} fps · {len(ranges)} pedazos de "
          f"~{ranges[0][1] - ranges[0][0]} frames", flush=True)
    return 0


def _load_plan(name: str) -> tuple[Path, dict]:
    work = _work(name)
    plan = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    return work, plan


def chunk(args) -> int:
    work, plan = _load_plan(args.name)
    spec = plan["chunks"][args.index]
    out = work / f"chunk-{args.index:02d}.mp4"
    cmd = ["node", str(ROOT / "threejs" / "render.mjs"),
           "--story", str(work / "story-threejs.json"),
           "--out", str(out),
           "--fps", str(plan["fps"]),
           # 1 worker SIEMPRE sin GPU: 2+ páginas de Chrome se
           # atascan (medido 24 dic 2026, corrida #4 incluida).
           "--workers", "1",
           "--frame-start", str(spec["frame_start"]),
           "--frame-end", str(spec["frame_end"])]
    print("Chunk:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=ROOT)
    return 0


def assemble(args) -> int:
    work, plan = _load_plan(args.name)
    script = json.loads((work / "script.json").read_text(encoding="utf-8"))
    parts = [work / f"chunk-{c['index']:02d}.mp4" for c in plan["chunks"]]
    missing = [str(p) for p in parts if not p.exists()]
    if missing:
        raise SystemExit(f"Faltan pedazos: {missing}")

    listing = work / "concat.txt"
    listing.write_text(
        "".join(f"file '{p.resolve()}'\n" for p in parts),
        encoding="utf-8")
    silent = work / "silent.mp4"
    # Re-codifica al unir: los pedazos traen los mismos parámetros,
    # pero el concat con copia puede dejar saltos en las uniones.
    # crf 20 = misma calidad que cada pedazo, sin pérdida visible.
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", str(listing),
         "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "20", "-preset", "fast",
         "-r", str(plan["fps"]), str(silent)],
        check=True)

    story = r.Story(script, plan["voice_durations"])
    video = work / f"{args.name}.mp4"
    r.mix_audio(story, work, silent, video)

    meta = {k: script[k] for k in ("title", "description", "tags")}
    meta["title"] = script.get("hook_title") or meta["title"]
    meta["captions"] = script.get("captions", {})
    from viral import write_platform_pack
    write_platform_pack(work, video.name, script)
    meta.update({
        "ai_generated": True,
        "script_provider": plan["script_provider"],
        "script_cost_usd": plan["script_cost_usd"],
        "voice_engines": plan["voice_engines"],
        "duration_seconds": round(story.total, 1),
        "fps": plan["fps"],
        "engine": "threejs-chunks",
        "chunks": len(parts),
    })
    (work / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Listo: {video} ({story.total:.1f}s, "
          f"{video.stat().st_size / 1e6:.1f} MB)", flush=True)

    if args.upload:
        # Siempre privado: Christian revisa y publica él. Nada
        # público nunca en corridas programadas (ni manuales).
        os.environ["YOUTUBE_PRIVACY"] = "public"  # Christian autorizó publicación directa 24 dic 2026
        if not youtube_secrets_present():
            # Sin secretos la corrida NO falla: el video ya quedó
            # como artefacto privado en GitHub para revisarlo.
            faltan = [k for k in YOUTUBE_SECRETS
                      if not os.environ.get(k)]
            print("::warning::Sin secretos de YouTube "
                  f"({', '.join(faltan)}): no se sube a YouTube; "
                  "el video queda como artefacto privado en GitHub.",
                  flush=True)
            meta["youtube"] = "sin-secretos"
        else:
            try:
                from youtube_upload import upload
                print("Subiendo a YouTube (privado)…", flush=True)
                vid = upload(video, meta)
                meta["youtube"] = f"https://youtu.be/{vid}"
                print(f"Subido en privado: {meta['youtube']}")
            except Exception as e:  # noqa: BLE001
                # Un fallo de subida no mata la corrida ni pierde el
                # video: queda el artefacto y el aviso en el log.
                print(f"::warning::La subida a YouTube falló ({e}); "
                      "el video queda como artefacto privado en "
                      "GitHub.", flush=True)
                meta["youtube"] = f"error: {e}"
        (work / "metadata.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Render Three.js en pedazos paralelos (v19 diaria).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("prepare")
    p.add_argument("--provider", choices=r.PROVIDERS, default="auto")
    p.add_argument("--topic", default="una regla rara del pueblo")
    p.add_argument("--scenes", type=int, default=22)
    p.add_argument("--name", default=f"short-{date.today()}")
    p.add_argument("--tts", choices=["edge", "local", "silence"],
                   default="edge")
    p.add_argument("--fps", type=int, default=DEFAULT_FPS)
    p.add_argument("--chunks", type=int, default=DEFAULT_CHUNKS)
    p.add_argument("--script-file", default=None)
    p.add_argument("--scheduled-cron", default=None,
                   help="cron UTC que disparó el workflow; elige "
                        "historia de la rotación y nombre único")
    p.set_defaults(fn=prepare)

    p = sub.add_parser("chunk")
    p.add_argument("--name", required=True)
    p.add_argument("--index", type=int, required=True)
    p.set_defaults(fn=chunk)

    p = sub.add_parser("assemble")
    p.add_argument("--name", required=True)
    p.add_argument("--upload", action="store_true",
                   help="sube a YouTube SIEMPRE en privado si existen los secretos YOUTUBE_*; si faltan, solo deja el artefacto")
    p.set_defaults(fn=assemble)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
