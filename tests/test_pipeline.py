import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from pipeline import (  # noqa: E402
    VOICE_BY_SPEAKER, parse_script, script_template, ass_time)


def test_parse_script_con_markdown():
    raw = '```json\n{"title":"T","scenes":[{"narration":"Hola."}]}\n```'
    data = parse_script(raw)
    assert data["title"] == "T"
    assert data["scenes"][0]["caption"] == "Narrador: Hola."
    assert data["scenes"][0]["speaker"] == "narrador"


def test_template_sin_internet():
    script, cost = script_template("tema", "español", 6)
    assert len(script["scenes"]) == 6
    assert cost == 0.0


def test_ass_time():
    assert ass_time(65.5) == "0:01:05.50"


def test_formato_pueblo_dialogo_dos_voces():
    script, cost = script_template("tema", "español", 9)
    speakers = [s["speaker"] for s in script["scenes"]]
    assert speakers[0] == "narrador"
    assert "personaje_a" in speakers and "personaje_b" in speakers
    assert cost == 0.0
    # Cada personaje tiene su propia voz.
    assert VOICE_BY_SPEAKER["personaje_a"] != VOICE_BY_SPEAKER["personaje_b"]


def test_parse_script_normaliza_speaker():
    raw = ('{"title":"T","scenes":[{"speaker":"B","name":"Luna",'
           '"narration":"¡Corre!"}]}')
    data = parse_script(raw)
    assert data["scenes"][0]["speaker"] == "personaje_b"
    assert data["scenes"][0]["caption"].startswith("Luna:")
