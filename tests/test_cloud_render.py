import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from cloud_render import (  # noqa: E402
    STORIES, VOICE_BY_SPEAKER, edge_tts_command, parse_shots, pick_story)


def test_parse_nene_malo_speakers_en_tupla():
    lines = parse_shots(STORIES["nene-malo"]["script"])
    assert len(lines) == 15
    assert lines[0][1] == "narrador"
    assert lines[1] == ("¡Nene malo!", "pedro")
    assert lines[8][1] == "nene"
    assert lines[13][1] == "mateo"


def test_parse_heroe_speakers_en_diccionario():
    lines = parse_shots(STORIES["heroe"]["script"])
    assert len(lines) == 15
    assert lines[0][1] == "narrador"      # sin entrada en SPEAKERS
    assert lines[2][1] == "pedro"
    assert lines[3][1] == "luna"
    assert lines[5][1] == "rosa"
    assert lines[7][1] == "mateo"


def test_todos_los_speakers_tienen_voz():
    for cfg in STORIES.values():
        for _, speaker in parse_shots(cfg["script"]):
            assert speaker in VOICE_BY_SPEAKER


def test_auto_rota_por_dia_del_ano():
    par = pick_story("auto", datetime.date(2026, 1, 2))    # día 2
    impar = pick_story("auto", datetime.date(2026, 1, 3))  # día 3
    assert {par, impar} == {"nene-malo", "heroe"}
    assert pick_story("heroe") == "heroe"


def test_comando_edge_tts():
    cmd = edge_tts_command("¡Nene malo!", "pedro", Path("01.mp3"))
    assert cmd[1:3] == ["-m", "edge_tts"]
    assert "--voice" in cmd and "es-ES-AlvaroNeural" in cmd
    assert "--pitch=-28Hz" in cmd
    assert cmd[-2:] == ["--write-media", "01.mp3"]


# --- v18: render en pedazos paralelos ---
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from cloud_chunks import chunk_ranges  # noqa: E402
ROOT = Path(__file__).resolve().parent.parent


def test_chunk_ranges_cover_all_frames():
    for total, chunks in [(1602, 10), (100, 10), (7, 10), (1, 10)]:
        ranges = chunk_ranges(total, chunks)
        assert ranges[0][0] == 0
        assert ranges[-1][1] == total
        for (a, b), (c, _d) in zip(ranges, ranges[1:]):
            assert a < b and b == c  # sin huecos ni traslapes


def test_chunk_ranges_balanced():
    ranges = chunk_ranges(1602, 10)
    sizes = [b - a for a, b in ranges]
    assert len(ranges) == 10
    assert max(sizes) - min(sizes) <= 1


def test_new_scripts_validate_and_no_phrase_rule():
    import json as _json
    import robot3d as _r
    for fn in ("08-sombras-tarde", "09-espejos-de-ayer",
               "10-arboles-que-caminan"):
        data = _json.loads((ROOT / "guiones" / f"{fn}.json")
                           .read_text(encoding="utf-8"))
        script = _r.validate_script(data)
        assert len(script["scenes"]) >= 22
        assert not script["phrase_rule"]
        assert "?" in script["scenes"][-1]["text"]
