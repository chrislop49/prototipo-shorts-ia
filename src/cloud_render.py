#!/usr/bin/env python3
"""v8: renderiza las historias 3D en la nube (GitHub Actions), gratis.

Uso:
    python src/cloud_render.py --story auto        # rota por día del año
    python src/cloud_render.py --story nene-malo
    python src/cloud_render.py --story heroe
    python src/cloud_render.py --story auto --dry-run   # solo imprime comandos

Sin llaves de API y sin subir nada a YouTube: genera las voces con
edge-tts (gratis), renderiza el video 3D y lo deja en output/ para
que el workflow lo guarde como artefacto descargable.

Ojo con el orden: los módulos de historia calculan la duración de
cada escena AL IMPORTARSE, midiendo los mp3 de voz que ya existan.
Por eso aquí NO se importa el módulo: se lee su lista SHOTS con ast
(sin ejecutarlo), se generan primero todos los mp3 y al final se
corre el script de la historia como subproceso, ya con voces.
"""
import argparse
import ast
import datetime
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"

STORIES = {
    "nene-malo": {
        "script": SRC / "demo_nene_malo.py",
        "audio": ROOT / "output" / "nene-malo" / "audio",
        "final": ROOT / "output" / "nene-malo" / "demo-nene-malo.mp4",
    },
    "heroe": {
        "script": SRC / "demo3d_v2.py",
        "audio": ROOT / "output" / "3d-v2" / "audio",
        "final": ROOT / "output" / "3d-v21" / "demo-robot-3d-v21.mp4",
    },
}
# Orden de rotación de --story auto (día del año par/impar).
ROTATION = ["nene-malo", "heroe"]

# v9: mezcla es-MX/es-ES/es-US, igual que robot3d.py, para que
# cada personaje se distinga. (voz, pitch, rate)
VOICE_BY_SPEAKER = {
    "narrador": ("es-MX-JorgeNeural", "-14Hz", "-6%"),
    "pedro": ("es-ES-AlvaroNeural", "-28Hz", "-14%"),   # don Pedro, viejo y grave
    "mateo": ("es-US-AlonsoNeural", "+0Hz", "-2%"),     # el alto, suave
    "luis": ("es-MX-JorgeNeural", "+16Hz", "+6%"),      # el de la tienda
    "nico": ("es-MX-DaliaNeural", "+34Hz", "+10%"),     # niño nuevo
    "nene": ("es-US-PalomaNeural", "+60Hz", "+15%"),    # el bebé
    "rosa": ("es-ES-ElviraNeural", "-8Hz", "-5%"),      # doña Rosa
    "luna": ("es-MX-DaliaNeural", "+24Hz", "+5%"),      # niña
    "tomas": ("es-US-PalomaNeural", "+35Hz", "+12%"),
    "sofia": ("es-ES-ElviraNeural", "+42Hz", "+12%"),
}


def pick_story(name, today=None):
    """'auto' rota entre las dos historias según el día del año."""
    if name != "auto":
        return name
    today = today or datetime.date.today()
    return ROTATION[today.timetuple().tm_yday % len(ROTATION)]


def parse_shots(script_path):
    """Lee SHOTS (y SPEAKERS si existe) del fuente SIN importarlo.

    Devuelve [(texto, speaker), ...] en orden. Soporta los dos
    formatos: tuplas de 4 (texto, pausa, cielo, speaker) como en
    demo_nene_malo.py, y tuplas de 3 (texto, pausa, cielo) con un
    diccionario SPEAKERS {índice: speaker} como en demo3d_v2.py
    (las líneas sin speaker son del narrador).
    """
    tree = ast.parse(Path(script_path).read_text(encoding="utf-8"))
    shots = None
    speakers = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        if target.id == "SHOTS":
            shots = ast.literal_eval(node.value)
        elif target.id == "SPEAKERS":
            speakers = ast.literal_eval(node.value)
    if not shots:
        raise SystemExit(f"ERROR: no encontré SHOTS en {script_path}")
    lines = []
    for i, shot in enumerate(shots):
        text = shot[0]
        if len(shot) >= 4:
            speaker = shot[3]
        else:
            speaker = speakers.get(i, "narrador")
        lines.append((text, speaker))
    return lines


def edge_tts_command(text, speaker, out_path):
    voice, pitch, rate = VOICE_BY_SPEAKER.get(
        speaker, VOICE_BY_SPEAKER["narrador"])
    # pitch/rate con "=" porque los valores negativos empiezan con "-"
    # y argparse de edge-tts los confundiría con otra opción.
    return [sys.executable, "-m", "edge_tts",
            "--voice", voice,
            f"--pitch={pitch}",
            f"--rate={rate}",
            "--text", text,
            "--write-media", str(out_path)]


def generate_one(text, speaker, out_path):
    """Genera un mp3 con edge-tts; reintenta una vez y si no, truena."""
    cmd = edge_tts_command(text, speaker, out_path)
    for intento in (1, 2):
        result = subprocess.run(cmd, capture_output=True, text=True)
        if (result.returncode == 0 and out_path.exists()
                and out_path.stat().st_size > 0):
            return
        print(f"  edge-tts falló (intento {intento}/2) en {out_path.name}: "
              f"{(result.stderr or result.stdout).strip()[-300:]}",
              file=sys.stderr, flush=True)
        out_path.unlink(missing_ok=True)  # que no quede un mp3 corrupto
    raise SystemExit(
        f"ERROR: no pude generar la voz {out_path.name} "
        f"({speaker}: {text!r}). Sin voces no hay video; revisa la red "
        f"o que edge-tts esté instalado (pip install -r requirements.txt).")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Renderiza una historia 3D con voces edge-tts gratis "
                    "(pensado para GitHub Actions; sin llaves, sin YouTube).")
    parser.add_argument("--story", choices=["auto", *STORIES], default="auto",
                        help="historia a renderizar; auto rota por día del año")
    parser.add_argument("--reuse-voices", action="store_true",
                        help="no regenerar los mp3 que ya existan "
                             "(en la nube el checkout es nuevo, da igual)")
    parser.add_argument("--voices-only", action="store_true",
                        help="solo generar las voces, sin renderizar")
    parser.add_argument("--dry-run", action="store_true",
                        help="imprimir los comandos sin ejecutar nada")
    args = parser.parse_args(argv)

    story = pick_story(args.story)
    cfg = STORIES[story]
    lines = parse_shots(cfg["script"])
    print(f"Historia: {story} ({len(lines)} líneas) -> {cfg['final']}",
          flush=True)

    voice_jobs = []
    for i, (text, speaker) in enumerate(lines):
        out = cfg["audio"] / f"{i + 1:02d}.mp3"
        voice_jobs.append((text, speaker, out))

    if args.dry_run:
        for text, speaker, out in voice_jobs:
            if args.reuse_voices and out.exists() and out.stat().st_size > 0:
                print(f"# reusar {out.name} ({speaker})")
                continue
            print(shlex.join(edge_tts_command(text, speaker, out)))
        if not args.voices_only:
            print(shlex.join([sys.executable, str(cfg["script"])]))
        print("# dry-run: no se ejecutó nada")
        return 0

    cfg["audio"].mkdir(parents=True, exist_ok=True)
    for text, speaker, out in voice_jobs:
        if args.reuse_voices and out.exists() and out.stat().st_size > 0:
            print(f"voz {out.name} ({speaker}): reusada", flush=True)
            continue
        print(f"voz {out.name} ({speaker}): {text}", flush=True)
        generate_one(text, speaker, out)

    # Todas las voces deben existir ANTES de que el script de la
    # historia se importe y mida duraciones.
    faltan = [out.name for _, _, out in voice_jobs
              if not out.exists() or out.stat().st_size == 0]
    if faltan:
        raise SystemExit(f"ERROR: faltan voces {faltan}; no renderizo.")

    if args.voices_only:
        print(f"Voces listas en {cfg['audio']} (sin renderizar).")
        return 0

    print(f"Renderizando {cfg['script'].name} ...", flush=True)
    subprocess.run([sys.executable, str(cfg["script"])],
                   cwd=ROOT, check=True)
    final = cfg["final"]
    if not final.exists() or final.stat().st_size == 0:
        raise SystemExit(f"ERROR: el render terminó pero no existe {final}")
    print(f"Listo: {final} ({final.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
