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
