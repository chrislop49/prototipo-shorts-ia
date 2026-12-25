import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from block3d import Character, Dog, Scene, draw_character, draw_dog  # noqa: E402
from robot3d import (ACTIONS, CHARACTERS, EDGE_VOICES, EXPRESSIONS,  # noqa: E402
                     MOODS, SETTINGS, SPEAKERS, TEMPLATE_STORIES, Story,
                     choreograph, edge_tts_command, estimate_seconds,
                     infer_expression, parse_script, script_prompt,
                     script_template, validate_script)

ROOT = Path(__file__).parent.parent


def _scene(**kw):
    base = {"speaker": "narrador", "text": "En este pueblo pasaba algo raro.",
            "action": "caminar", "mood": "neutro", "setting": "dia",
            "characters": ["mateo", "luna"]}
    base.update(kw)
    return base


def test_parse_json_con_markdown_y_reparaciones():
    raw = "```json\n" + json.dumps({
        "title": "Prueba",
        "scenes": [_scene(speaker="Don Pedro", action="señalar",
                          mood="happy", setting="sunset",
                          characters=["pedro", "inventado", "luna"])]
        + [_scene(text=f"Escena número {i} del pueblo.") for i in range(9)]
    }) + "\n```"
    script = parse_script(raw)
    first = script["scenes"][0]
    assert first["speaker"] == "pedro"
    assert first["action"] == "senalar"
    assert first["mood"] == "alegre"
    assert first["setting"] == "atardecer"
    assert first["characters"] == ["pedro", "luna"]
    # sin pregunta de cierre en el guion: se agrega sola
    assert "?" in script["scenes"][-1]["text"]


def test_accion_y_personaje_invalidos_caen_a_seguros():
    script = validate_script({"scenes": [
        _scene(speaker="batman", action="bailar_breakdance", characters=["superman"],
               text=f"Escena distinta número {i} del pueblo.")
        for i in range(9)]})
    scene = script["scenes"][0]
    assert scene["speaker"] == "narrador"
    assert scene["action"] == "hablar"
    assert scene["characters"] == ["mateo", "luna"]


def test_guion_corto_truena():
    try:
        validate_script({"scenes": [_scene(), _scene()]})
    except ValueError:
        return
    raise AssertionError("un guion de 2 escenas no debe pasar")


def test_plantillas_validas_y_rotan():
    assert len(TEMPLATE_STORIES) >= 3
    titles = set()
    for story in TEMPLATE_STORIES:
        valid = validate_script(json.loads(json.dumps(story)))
        titles.add(valid["title"])
        assert 20 <= len(valid["scenes"]) <= 28
        for scene in valid["scenes"]:
            assert scene["speaker"] in SPEAKERS
            assert scene["action"] in ACTIONS
            assert scene["mood"] in MOODS
            assert scene["setting"] in SETTINGS
            assert all(c in CHARACTERS for c in scene["characters"])
    assert len(titles) == len(TEMPLATE_STORIES)
    a, _ = script_template("tema uno")
    b, _ = script_template("tema uno")
    assert a["title"] == b["title"]  # mismo tema, misma historia


def test_prompt_pide_exactamente_el_json():
    prompt = script_prompt("una regla rara", scenes=14)
    for word in ("nico", "maestra", "alcalde", "chofer", "abuela",
                 "narrador", "caminar", "atardecer",
                 "characters", "SOLO con JSON", "14 escenas",
                 "COHERENCIA", "porque", "expression", "preguntando",
                 "balbucea", "FANTASÍA", "perro",
                 "rescatar", "magia", "aburrido", "EJEMPLOS", "GIRO",
                 "CLÍMAX", "REMATE", "prop", "sepia",
                 "PROHIBIDO «todos dicen X»", "set", "escuela",
                 "bus_interior", "mercado", "calle_colores", "cocina",
                 "motif", "cancion", "campana", "bocina"):
        assert word in prompt


def test_todos_los_speakers_tienen_voz_edge():
    for speaker in SPEAKERS:
        assert speaker in EDGE_VOICES
    cmd = edge_tts_command("¡Hola pueblo!", "pedro", Path("01.mp3"))
    assert cmd[1:3] == ["-m", "edge_tts"]
    assert "--pitch=-28Hz" in cmd
    assert cmd[-2:] == ["--write-media", "01.mp3"]
    assert estimate_seconds("una dos tres cuatro cinco") > 1.5


def test_coreografia_todas_las_acciones():
    for action in ACTIONS:
        cfg = _scene(speaker="mateo", action=action, mood="tenso",
                     characters=["mateo", "luna", "pedro", "rosa"])
        people, hero, cam, _extra = choreograph(cfg, t=2.0, p=0.5, index=1)
        assert hero in people
        assert len(people) >= 3
        assert cam is not None


def test_story_dibuja_cuadro():
    script, _ = script_template()
    story = Story(script, [3.0] * len(script["scenes"]))
    img = story.frame(story.total / 2)
    assert img.size == (720, 1280)
    assert story.total > 40


def test_workflow_corre_el_robot_3d():
    workflow = (ROOT / ".github" / "workflows" / "daily.yml").read_text(
        encoding="utf-8")
    assert "src/cloud_chunks.py" in workflow  # v18: pedazos paralelos
    assert "ANTHROPIC_API_KEY" in workflow
    assert "upload-artifact" in workflow
    assert "retention-days: 14" in workflow
    assert "pipeline.py" not in workflow  # ya no imágenes con zoom


def test_voces_edge_variadas_por_personaje():
    voces = {v[0] for v in EDGE_VOICES.values()}
    assert len(voces) >= 5  # mezcla es-MX / es-ES / es-US
    combos = set(EDGE_VOICES.values())
    assert len(combos) == len(EDGE_VOICES)  # nadie suena igual a otro


def test_expresiones_inferidas_y_validadas():
    assert infer_expression("huir", "tenso") == "miedo"
    assert infer_expression("celebrar", "alegre") == "riendo"
    assert infer_expression("proteger", "tenso") == "enojado"
    assert infer_expression("despedida", "triste") == "triste"
    assert infer_expression("hablar", "neutro", "¿Por qué?", "nico") \
        == "preguntando"
    script = validate_script({"scenes": [
        _scene(text=f"Frase única número {i} del pueblo.",
               expression="angry" if i == 0 else "inventada")
        for i in range(9)]})
    assert script["scenes"][0]["expression"] == "enojado"
    assert all(sc["expression"] in EXPRESSIONS
               for sc in script["scenes"])


def test_guion_repetido_o_bebe_hablando_truena():
    for scenes in (
            [_scene() for _ in range(9)],
            [_scene(speaker="nene",
                    text=f"Yo puedo tomar leche y reír fuerte {i}.",
                    characters=["nene"]) for i in range(9)]):
        try:
            validate_script({"scenes": scenes})
        except ValueError:
            continue
        raise AssertionError("ese guion incoherente no debe pasar")


def test_cara_con_cada_expresion_dibuja():
    for expr in EXPRESSIONS:
        scene = Scene()
        ch = Character(pos=(0, 0, 6), expression=expr, talk=0.5)
        draw_character(scene, ch)
        assert len(scene.faces) > 40
    # compatibilidad demos viejas: sin expression, manda smile
    scene = Scene()
    draw_character(scene, Character(pos=(0, 0, 6), smile=-1,
                                    eyes_closed=True))
    assert len(scene.faces) > 40


def test_coreografia_asigna_expresiones():
    cfg = _scene(speaker="luis", action="proteger", mood="tenso",
                 text="¡Yo los protejo!", characters=["luis", "nico"])
    people, hero, _cam, _extra = choreograph(cfg, t=1.0, p=0.5, index=0)
    assert hero.expression == "enojado"
    assert any(p.expression == "miedo" for p in people if p is not hero)


def test_plantillas_locas_de_fantasia():
    titles = " ".join(t["title"] for t in TEMPLATE_STORIES)
    assert len(TEMPLATE_STORIES) == 10  # v18: + sombras/espejos/árboles
    assert "NENE MALO" not in titles  # v13: fuera frase única
    assert "HUSS" not in titles
    assert "canción" in titles and "perros" in titles
    assert "huellas" in titles and "puertas" in titles
    assert "gravedad" in titles
    for story in TEMPLATE_STORIES:
        valid = validate_script(json.loads(json.dumps(story)))
        assert not valid.get("phrase_rule")
        assert len(valid["scenes"]) >= 20
        sets = {sc["set"] for sc in valid["scenes"]}
        if "fuente de la plaza" in valid["title"]:
            # v15: todo pasa en la plaza; los ejemplos rotan dentro
            assert sets == {"plaza_fuente"}
        elif any(k in valid["title"] for k in
                 ("sombras", "espejos", "árboles")):
            # v18: historias de un solo lugar/regla; variedad menor
            # pero real (casa, plaza, bosque, mercado...)
            assert len(sets) >= 3, (valid["title"], sets)
        else:
            assert len(sets) >= 6, (valid["title"], sets)
            assert {"escuela", "autobus", "mercado"} <= sets
        motifs = {sc["motif"] for sc in valid["scenes"] if sc["motif"]}
        assert len(motifs) >= 4, (valid["title"], motifs)
    dog_story = [t for t in TEMPLATE_STORIES if "perros" in t["title"]][0]
    actions = {sc["action"] for sc in dog_story["scenes"]}
    assert "rescatar" in actions and "magia" in actions
    assert any("perro" in sc["characters"] for sc in dog_story["scenes"])

def test_perro_solo_ladra_y_se_dibuja():
    try:
        validate_script({"scenes": [
            _scene(speaker="perro",
                   text=f"Yo soy un perro que habla como humano {i}.",
                   characters=["perro"]) for i in range(9)]})
    except ValueError:
        pass
    else:
        raise AssertionError("el perro no debe hablar como humano")
    scene = Scene()
    draw_dog(scene, Dog(pos=(0, 0, 6), fly=0.8, power=1.0, bark=0.9,
                        walk=1.0, wag=2.0))
    assert len(scene.faces) > 60
    assert scene.lines  # rayos de poder


def test_accesorios_avatar_dibujan():
    for acc in ("wings", "backpack", "cape", "crown", "glasses",
                "headphones", "scarf"):
        scene = Scene()
        draw_character(scene, Character(pos=(0, 0, 6), accessory=acc,
                                        hat="spiky", flap=1.0,
                                        expression="riendo"))
        assert len(scene.faces) > 60, acc
    scene = Scene()
    draw_character(scene, Character(pos=(0, 0, 6), hat="mohawk",
                                    hair=(60, 225, 235)))
    assert len(scene.faces) > 40


def test_coreografia_con_perro_y_rescate():
    for action in ACTIONS:
        cfg = _scene(speaker="perro", text="¡Guau guau!", action=action,
                     mood="tenso", characters=["perro", "tomas", "luna"])
        people, hero, cam, _extra = choreograph(cfg, t=2.0, p=0.5, index=1)
        assert hero in people
        assert any(isinstance(x, Dog) for x in people), action
    cfg = _scene(speaker="narrador", action="rescatar", mood="tenso",
                 characters=["perro", "tomas"])
    people, _hero, _cam, _extra = choreograph(cfg, t=2.0, p=0.5, index=0)
    dog = [x for x in people if isinstance(x, Dog)][0]
    assert dog.fly > 0.3 and dog.power == 1.0


def test_sets_interior_nieve_sepia_y_letrero():
    from robot3d import draw_sign
    for setting in ("interior", "nieve", "sepia"):
        script = validate_script({"scenes": [
            _scene(text=f"Frase única número {i} del pueblo.",
                   setting=setting, prop="¡HUSS!" if i == 0 else "")
            for i in range(9)]})
        assert script["scenes"][0]["setting"] == setting
        story = Story(script, [3.0] * len(script["scenes"]))
        assert story.frame(1.0).size == (720, 1280)
    assert script["scenes"][0]["prop"] == "¡HUSS!"
    img = draw_sign(story.frame(1.0), "¡GRACIAS, TOBY!", 0.5)
    assert img.size == (720, 1280)


def test_corte_de_camara_a_mitad_de_escena():
    cfg = _scene(speaker="mateo", action="hablar", mood="neutro",
                 characters=["mateo", "luna"])
    _p1, _h1, cam1, _e1 = choreograph(cfg, t=1.0, p=0.25, index=0)
    _p2, _h2, cam2, _e2 = choreograph(cfg, t=2.0, p=0.75, index=0)
    # segundo plano: la cámara cambió de lado/distancia (corte)
    assert abs(cam1.pos[0] - cam2.pos[0]) > 0.5


def test_historia_perros_larga_con_capas():
    dog = [t for t in TEMPLATE_STORIES if "perros" in t["title"]][0]
    assert len(dog["scenes"]) >= 20
    settings = {sc["setting"] for sc in dog["scenes"]}
    assert {"sepia", "tormenta", "atardecer"} <= settings
    assert any(sc.get("prop") for sc in dog["scenes"])


def test_regla_estricta_frase_unica_y_libro():
    from robot3d import is_phrase_only, styled_phrase
    assert is_phrase_only("¡Nene malo, nene malo!", "¡Nene malo!")
    assert not is_phrase_only("¡Nene malo! ¡Pasen!", "¡Nene malo!")
    assert styled_phrase("¡Nene malo!", "enojado") == "¡NENE MALO!"
    assert styled_phrase("¡Nene malo!", "triste") == "Nene malo..."
    assert styled_phrase("¡Nene malo!", "preguntando") == "¿Nene malo...?"
    # el modelo mete palabras extra: se reparan a solo la frase
    scenes = [
        _scene(speaker="narrador",
               text="En este pueblo nadie decía otra cosa que NENE MALO, excepto Nico."),
        _scene(speaker="luis", text="¡Nene malo! ¡Pasen, pasen!",
               characters=["luis", "nico"], expression="riendo"),
        _scene(speaker="pedro", text="Porque el bebé solo decía eso.",
               characters=["pedro", "nico"], expression="feliz"),
        _scene(speaker="nico", text="¿Por qué todos dicen lo mismo?",
               characters=["nico", "luna"], expression="preguntando"),
        _scene(speaker="nico", text="Un libro del pueblo. A ver qué dice.",
               action="leer", characters=["nico", "luna"],
               book="El bebé más querido solo decía dos palabras."),
    ] + [_scene(speaker="rosa", text="¡Nene malo!",
                characters=["rosa", "nico"], expression="riendo")
         for _ in range(5)]
    script = validate_script({
        "title": "Nadie decía otra cosa que NENE MALO, excepto yo",
        "phrase_rule": {"phrase": "¡Nene malo!", "protagonist": "nico"},
        "_legacy_phrase_ok": True,
        "scenes": scenes})
    assert script["phrase_rule"]["protagonist"] == "nico"
    for sc in script["scenes"]:
        if sc["speaker"] not in ("narrador", "nico"):
            assert is_phrase_only(sc["text"], "¡Nene malo!"), sc
    libro = [sc for sc in script["scenes"] if sc["action"] == "leer"]
    assert libro and "bebé" in libro[0]["book"]
    # v13: un guion nuevo de «todos dicen» truena y cae a plantilla
    try:
        validate_script({
            "title": "Todos decían HUSS HUSS HUSS, excepto yo",
            "scenes": scenes})
    except ValueError:
        pass
    else:
        raise AssertionError("«todos dicen» debe estar prohibido en v13")


def test_plantillas_sin_frase_unica_en_rotacion():
    for story in TEMPLATE_STORIES:
        valid = validate_script(json.loads(json.dumps(story)))
        assert not valid.get("phrase_rule"), valid["title"]
        assert "todos dicen" not in valid["title"].lower()
        assert "nadie decía otra cosa" not in valid["title"].lower()

def test_voz_emocion_pausas_y_arco_narrador():
    from robot3d import (EMOTION_PROSODY, narrator_arc, split_pauses)
    segs = split_pauses("En este pueblo... nadie decía nada, ¿verdad? ¡Sí!")
    assert [p for _t, p in segs] == [0.35, 0.08, 0.16, 0.0]  # v16 pausas naturales
    enojado = edge_tts_command("¡NENE MALO!", "pedro", Path("01.mp3"),
                               "enojado")
    triste = edge_tts_command("Nene malo...", "pedro", Path("01.mp3"),
                              "triste")
    assert enojado != triste
    assert "--volume=+18%" in enojado
    assert "--volume=-12%" in triste
    # narrador: gancho misterioso lento, clímax rápido, cierre tierno
    inicio = narrator_arc(0, 20, "neutro", "neutral")
    climax = narrator_arc(15, 20, "tenso", "miedo")
    cierre = narrator_arc(19, 20, "esperanza", "feliz")
    assert inicio[1] < 0 < climax[1]
    assert cierre[1] < climax[1]
    assert set(EMOTION_PROSODY) == set(EXPRESSIONS)


def test_libro_se_dibuja_y_accion_leer():
    from block3d import draw_book_page
    from PIL import Image
    img = draw_book_page(Image.new("RGB", (720, 1280), (120, 180, 240)),
                         "El libro del pueblo",
                         "El bebé solo decía dos palabras: nene malo.", 0.5)
    assert img.size == (720, 1280)
    cfg = _scene(speaker="nico", action="leer", mood="esperanza",
                 text="A ver qué dice el libro.",
                 characters=["nico", "luna"],
                 book="El bebé solo decía dos palabras.")
    script = validate_script({"scenes": [cfg] + [
        _scene(text=f"Frase distinta número {i} del pueblo.")
        for i in range(8)]})
    assert script["scenes"][0]["action"] == "leer"
    story = Story(script, [3.0] * len(script["scenes"]))
    assert story.frame(1.5).size == (720, 1280)
    people, hero, cam, _e = choreograph(
        script["scenes"][0], t=1.0, p=0.5, index=0)
    assert hero in people and cam is not None


def test_frase_regla_como_efecto_y_pop():
    from robot3d import PHRASE_EFFECT, draw_phrase_pop
    from PIL import Image
    assert set(PHRASE_EFFECT) == set(EXPRESSIONS)
    # v12 re-medido: fundamental fijo ~278-365 Hz (los picos de
    # 760-920 Hz de la referencia son armónicos), eco mínimo.
    assert all(260 <= v[0] <= 380 for v in PHRASE_EFFECT.values())
    assert PHRASE_EFFECT["riendo"][0] > PHRASE_EFFECT["enojado"][0]
    assert PHRASE_EFFECT["triste"][1] > PHRASE_EFFECT["riendo"][1]
    assert all(v[1] <= 90 for v in PHRASE_EFFECT.values())
    img = draw_phrase_pop(Image.new("RGB", (720, 1280), (90, 160, 240)),
                          "¡NENE MALO!", 0.4, "enojado")
    assert img.size == (720, 1280)
    # fuera de la ventana de la voz no se dibuja nada
    base = Image.new("RGB", (720, 1280), (90, 160, 240))
    assert draw_phrase_pop(base.copy(), "¡Nene malo!", 0.0).tobytes() \
        == base.tobytes()


def test_v12_tomas_variadas_y_detalle_personajes():
    cfg = _scene(speaker="mateo", action="hablar", mood="neutro",
                 characters=["mateo", "luna", "rosa"])
    shots = []
    for index in range(4):
        for p in (0.25, 0.75):
            _people, _hero, cam, _e = choreograph(
                cfg, t=1.0 + index, p=p, index=index)
            shots.append(cam.shot)
    assert shots[0] == "cenital"
    assert len(set(shots)) >= 6
    assert {"primer_plano", "general", "contrapicado", "lateral"} <= set(shots)
    scene = Scene()
    draw_character(scene, Character(
        pos=(0, 0, 6), hat="animal", cap=(245, 95, 130),
        pattern="checks", pattern_color=(255, 255, 255),
        freckles=True, earrings=True, eyelashes=True,
        scarf_color=(245, 70, 90), expression="riendo"))
    assert len(scene.faces) > 110


def test_v13_sets_motivos_y_roles():
    from robot3d import MOTIFS, SETS, cast
    for name in ("escuela", "salon", "autobus", "bus_interior",
                 "mercado", "calle_colores", "cocina"):
        assert name in SETS
        script = validate_script({"scenes": [
            _scene(text=f"Frase distinta número {i} del pueblo.",
                   set=name, motif="cancion" if i == 0 else "campana")
            for i in range(9)]})
        assert script["scenes"][0]["set"] == name
        assert script["scenes"][0]["motif"] == "cancion"
        story = Story(script, [3.0] * len(script["scenes"]))
        assert story.frame(1.2).size == (720, 1280), name
    # set inferido por el texto si el guion no lo trae
    script = validate_script({"scenes": [
        _scene(text="La maestra nos espera en la escuela mañana.")
    ] + [_scene(text=f"Otra frase distinta número {i}.")
         for i in range(8)]})
    assert script["scenes"][0]["set"] == "escuela"
    # roles nuevos con cuerpo, accesorio firma y voz
    reparto = cast()
    for role in ("maestra", "alcalde", "chofer", "abuela"):
        assert role in reparto and role in CHARACTERS
        scene = Scene()
        draw_character(scene, reparto[role])
        assert len(scene.faces) > 60, role
    assert reparto["alcalde"].sash is not None
    assert reparto["nico"].hat == "fedora"
    assert reparto["nico"].accessory == "glasses"
    assert set(MOTIFS) >= {"cancion", "campana", "bocina", "puerta",
                           "ladrido", "brillo", "reloj", "golpe"}


def test_v13_musica_con_motivo_y_cancion_personal(tmp_path=None):
    import tempfile
    from robot3d import CHARACTER_THEMES, build_music
    assert len(set(map(tuple, CHARACTER_THEMES.values()))) >= 10
    script, _ = script_template()
    # la plantilla que rote: forzar la de la canción
    cancion = [t for t in TEMPLATE_STORIES if "canción" in t["title"]][0]
    script = validate_script(json.loads(json.dumps(cancion)))
    story = Story(script, [3.0] * len(script["scenes"]))
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "music.wav"
        build_music(story, out)
        assert out.stat().st_size > 100_000


def test_v131_voz_normal_e_instrumentos():
    # Christian: ni muy lenta ni x2, conversación normal con emoción
    from robot3d import (CHARACTER_INSTRUMENTS, EMOTION_PROSODY,
                         LOCAL_EMOTION, scene_instruments, target_wpm)
    for speaker in ("narrador", "nico", "abuela"):
        for expr in EXPRESSIONS:
            assert 135 <= target_wpm(speaker, expr) <= 180
    # la emoción mueve el ritmo poco, nunca lo duplica
    assert all(abs(v[1]) <= 15 for v in EMOTION_PROSODY.values())
    assert all(60 <= v[0] <= 95 for v in LOCAL_EMOTION.values())
    # instrumentos según escena
    banda = scene_instruments({"text": "Llegó el festival con "
                               "tambores y trompetas.", "mood": "alegre",
                               "set": "plaza", "speaker": "narrador"})
    assert "tambor" in banda and "trompeta" in banda
    assert scene_instruments({"text": "La abuela contó la historia.",
                              "mood": "triste", "set": "cocina",
                              "speaker": "abuela"}) == ("piano",)
    assert "marimba" in scene_instruments(
        {"text": "En el salón.", "mood": "alegre", "set": "salon",
         "speaker": "maestra"})
    assert scene_instruments({"text": "De noche en el bosque.",
                              "mood": "tenso", "set": "bosque",
                              "speaker": "narrador"}) == ("cuerdas", "tambor")
    assert CHARACTER_INSTRUMENTS["alcalde"] == "trompeta"
    assert CHARACTER_INSTRUMENTS["chofer"] == "tambor"
    assert CHARACTER_INSTRUMENTS["abuela"] == "piano"


def test_v14_voz_natural_y_formato_serie():
    from robot3d import (EDGE_VOICES, EMOTION_PROSODY, LOCAL_EMOTION,
                         VOICE_PITCH_TARGET, draw_sfx_text,
                         draw_title_card)
    # ardilla fuera: pitch objetivo humano y extras de emoción chicos
    assert VOICE_PITCH_TARGET["narrador"] <= 135
    assert max(VOICE_PITCH_TARGET.values()) <= 265
    assert all(abs(v[0]) <= 9 for v in EMOTION_PROSODY.values())
    assert all(0.92 <= v[1] <= 1.04 for v in LOCAL_EMOTION.values())
    for _voice, pitch, _rate in EDGE_VOICES.values():
        assert -36 <= int(pitch.replace("Hz", "")) <= 24
    # formato serie: tarjeta, parte, sfx, split y libreta validados
    serie = [t for t in TEMPLATE_STORIES if t.get("title_card")][0]
    script = validate_script(json.loads(json.dumps(serie)))
    assert script["part"] == 1 and "ABUELA" in script["title_card"]
    assert any(sc["sfx"] for sc in script["scenes"])
    assert all("split" not in sc for sc in script["scenes"])  # reel normal
    assert any(sc["book"] and sc["book_title"]
               for sc in script["scenes"])
    # segunda persona y cliffhanger con pregunta a comentarios
    texts = " ".join(sc["text"] for sc in script["scenes"]).lower()
    assert "se te cae" in texts and "tu abuela" in texts
    assert "?" in script["scenes"][-1]["text"]
    # overlays dibujan; sin pantalla dividida (reel normal)
    story = Story(script, [3.0] * len(script["scenes"]))
    img = story.frame(story.starts[0] + 1.5)  # gancho con tarjeta
    assert img.size == (720, 1280)
    img = draw_title_card(img, script["title_card"], 1)
    img = draw_sfx_text(img, "¡PAF!", 0.4)
    assert img.size == (720, 1280)


def test_v15_fuente_voces_y_paef():
    from robot3d import (EDGE_VOICES, FXS, LOCAL_VOICES, MOTIFS,
                         SETS, Story, extract_onomatopoeias,
                         spoken_text)
    # PI EI EF fuera: la onomatopeya nunca llega al TTS
    clean, sfx = extract_onomatopoeias(
        "Se le caen los libros. ¡PAF!", "")
    assert "PAF" not in clean.upper() and sfx == "¡PAF!"
    assert spoken_text("¡PLOP! Cayó al agua. ¡BOOM!") == "Cayó al agua."
    # varias voces de verdad: combinaciones únicas en edge y local
    assert len(set(EDGE_VOICES.values())) == len(EDGE_VOICES)
    assert len(set(LOCAL_VOICES.values())) == len(LOCAL_VOICES)
    assert "fuente" in EDGE_VOICES and "fuente" in LOCAL_VOICES
    assert "panadero" in EDGE_VOICES and "panadero" in LOCAL_VOICES
    # plaza de la fuente: set, fx y motivos de agua
    assert "plaza_fuente" in SETS
    assert {"moneda", "corazon", "seca", "lluvia", "arcoiris",
            "paraguas"} <= set(FXS)
    assert {"agua", "moneda", "lluvia"} <= set(MOTIFS)
    fuente = [t for t in TEMPLATE_STORIES
              if "fuente de la plaza" in t["title"]][0]
    script = validate_script(json.loads(json.dumps(fuente)))
    assert script["part"] == 0  # reel normal, sin Parte 1
    speakers = {sc["speaker"] for sc in script["scenes"]}
    assert {"fuente", "panadero", "abuela", "maestra", "alcalde",
            "chris", "luna"} <= speakers  # v20: Chris es el main
    assert all(sc["set"] == "plaza_fuente" for sc in script["scenes"])
    assert {sc["fx"] for sc in script["scenes"]} >= {
        "moneda", "corazon", "seca", "lluvia", "arcoiris", "paraguas"}
    assert all("PAF" not in sc["text"].upper()
               for sc in script["scenes"])
    assert any(sc["sfx"] == "¡PLOP!" for sc in script["scenes"])
    story = Story(script, [3.0] * len(script["scenes"]))
    for i in (0, 12, 18, 20):
        img = story.frame(story.starts[i] + 1.5)
        assert img.size == (720, 1280)


def test_v16_habla_fluida_linea_completa():
    """Christian: «habla muy robótico, entrecortado». La línea se
    genera completa de una sola vez, sin silencios insertados."""
    import inspect
    import robot3d
    src = inspect.getsource(robot3d.generate_voice)
    assert "split_pauses" not in src
    assert "make_silence(sil" not in src
    assert all(v <= 0.35 for v in robot3d.PAUSES.values())
    prompt = robot3d.script_prompt("una regla rara", 20)
    assert "Habla NATURAL" in prompt and "entrecortados" in prompt


def test_v17_fuente_cadena_causa_efecto():
    """Christian: la historia de la fuente era incoherente. Cadena
    cerrada: regla -> ejemplos que cierran -> alcalde grita ->
    deseo dormido -> fuente pierde agua + reloj en casi las cinco
    -> Chris y Luna coinciden -> confiesan -> fuente despierta."""
    import json as _json
    from pathlib import Path as _Path
    from robot3d import Story, build_threejs_story
    guion = _json.loads((_Path(__file__).parent.parent / "guiones" /
                         "07-fuente-de-la-plaza.json").read_text(
                             encoding="utf-8"))
    fuente = [t for t in TEMPLATE_STORIES
              if "fuente de la plaza" in t["title"]][0]
    # plantilla y guion sincronizados, sin duplicado viejo
    assert [s["text"] for s in fuente["scenes"]] == \
        [s["text"] for s in guion["scenes"]]
    script = validate_script(_json.loads(_json.dumps(guion)))
    scenes = script["scenes"]
    assert len(scenes) <= 28
    assert sum(len(s["text"].split()) for s in scenes) <= 220
    texts = [s["text"] for s in scenes]
    def idx(fragment):
        return next(i for i, t in enumerate(texts) if fragment in t)
    # orden de la cadena
    assert idx("deseo en secreto") < idx("se duerme")
    assert idx("llueva tantito") < idx("llovió sobre su trigo")
    assert idx("flores amanezcan") < idx("Amanecieron abiertas")
    assert idx("¡Escuchen todos!") < idx("su deseo se durmió")
    assert idx("su deseo se durmió") < idx("casi las cinco")
    assert idx("casi las cinco") < idx("llegaron juntos")
    assert idx("llegaron juntos") < idx("junto a ella")
    assert idx("junto a él") < idx("en mi corazón")
    assert idx("me quedé seca") < idx("Frente a frente")
    assert idx("Frente a frente") < idx("mi deseo eras tú")
    assert idx("Ya no es secreto") < idx("desperté")
    assert idx("desperté") < idx("paraguas chiquito")
    assert idx("arcoíris") < idx("reloj anda otra vez")
    assert "?" in texts[-1]  # cierre a comentarios
    # ritual de la moneda: los cinco piden quietos con aire antes
    # de la voz (lanzar -> girar -> salpicar -> cara en primer plano)
    coin = [s for s in scenes if s["fx"] == "moneda"]
    assert [s["speaker"] for s in coin] == [
        "panadero", "abuela", "alcalde", "chris", "luna"]
    assert all(s.get("voice_lead", 0) >= 1.5 for s in coin)
    # en secreto de verdad: solos, sin decir el nombre del otro;
    # el alcalde, en cambio, grita frente a todos
    for s in coin:
        if s["speaker"] in ("panadero", "abuela", "chris", "luna"):
            assert s["characters"] == [s["speaker"]]
    assert len(coin[2]["characters"]) >= 4
    assert "Luna" not in coin[3]["text"]
    assert "Chris" not in coin[4]["text"]
    # sequía gradual por el deseo roto y reloj casi cinco -> cinco
    story = Story(script, [3.0] * len(scenes))
    three = build_threejs_story(story)
    assert story.leads[3] >= 1.5
    assert three["scenes"][3]["voice_start"] - \
        three["scenes"][3]["start"] >= 1.5
    drys = [s.get("dry", 0) for s in three["scenes"]]
    assert max(drys) == 1.0 and drys[-1] == 0.0
    clocks = [s["clock"] for s in three["scenes"] if "clock" in s]
    assert any(4.9 < c < 5.0 for c in clocks)  # casi las cinco
    assert clocks[-1] >= 5.0


def test_v17_guiones_rotacion_coherentes_y_con_fx():
    """Los 5 demos v17: guiones validos, >=~90 s estimados por
    palabras, fx visual de la regla y sfx fuera del texto hablado."""
    import json as _json
    from pathlib import Path as _Path
    from robot3d import FXS
    root = _Path(__file__).parent.parent / "guiones"
    demos = {
        "01-cancion-personal.json": "cancion",
        "02-huellas-que-brillan.json": "huellas",
        "03-puertas-a-ayer.json": "puerta",
        "05-perros-con-poderes.json": None,
        "07-fuente-de-la-plaza.json": "moneda",
    }
    for name, fx in demos.items():
        guion = _json.loads((root / name).read_text(encoding="utf-8"))
        script = validate_script(_json.loads(_json.dumps(guion)))
        scenes = script["scenes"]
        words = sum(len(s["text"].split()) for s in scenes)
        # ~150 ppm + aire por escena (+ voice_lead del ritual):
        # debe pasar de 1:30; los renders reales dieron 98-107 s
        lead = sum(max(0.0, s.get("voice_lead", 0.25) - 0.25)
                   for s in scenes)
        assert words / 2.5 + len(scenes) * 0.5 + lead >= 92, name
        assert "?" in scenes[-1]["text"], name
        if fx == "cancion":
            assert sum(s["motif"] == "cancion" for s in scenes) >= 8
        elif fx:
            assert sum(s["fx"] == fx for s in scenes) >= 5, name
        for s in scenes:
            assert s["fx"] in FXS
            if s["sfx"]:
                assert s["sfx"].strip("¡!") not in s["text"].upper()
    # huellas: el rastro se ve en todas las escenas y Luis tiene
    # setup (hambre) antes del remate
    huellas = validate_script(_json.loads(
        (root / "02-huellas-que-brillan.json").read_text(encoding="utf-8")))
    assert all(s["fx"] == "huellas" for s in huellas["scenes"])
    texts = [s["text"] for s in huellas["scenes"]]
    assert next(i for i, t in enumerate(texts) if "no desayuné" in t) < \
        next(i for i, t in enumerate(texts) if "Era hambre" in t)
    # fuente: el reloj avanza continuo hacia las cinco, sin saltos
    fuente = _json.loads(
        (root / "07-fuente-de-la-plaza.json").read_text(encoding="utf-8"))
    clocks = [s["clock"] for s in fuente["scenes"] if "clock" in s]
    assert clocks == sorted(clocks) and clocks[0] > 4.0


def test_v20_chris_main_en_todas_las_historias():
    """Christian 24 dic 2026: personaje MAIN suyo en todas las
    historias. Pelo CAFE (no oscuro), lentes grandes, chamarra de
    mezclilla, playera gris, pantalon negro roto holgado, guitarra;
    sin orejas de perro."""
    from robot3d import (CHARACTERS, DISPLAY, EDGE_VOICES, LOCAL_VOICES,
                         TEMPLATE_STORIES, cast, script_prompt)
    assert CHARACTERS[0] == "chris" and DISPLAY["chris"] == "Chris"
    assert "chris" in EDGE_VOICES and "chris" in LOCAL_VOICES
    assert cast()["chris"].hair == (107, 68, 35)  # cafe
    assert cast()["chris"].pants == (23, 24, 28)  # negro
    assert "chris (PROTAGONISTA FIJO" in script_prompt("una regla rara")
    for story in TEMPLATE_STORIES:
        speakers = [sc["speaker"] for sc in story["scenes"]]
        assert "chris" in speakers, story["title"]
    engine = (ROOT / "threejs" / "engine.js").read_text(encoding="utf-8")
    assert "hair: 0x6b4423" in engine  # pelo cafe en Three.js
    assert "guitar: 1" in engine and "ripped: 1" in engine
    assert "baggy: 1" in engine and "jacket: 0xa8c4d4" in engine
    # diseno final: SIN barba, mandibula en V, guitarra negra
    assert "sharpJaw: 1" in engine and "beardMain" not in engine
    assert "0x1c1c22" in engine


def test_v21_metadatos_virales_y_captions(tmp_path):
    """v21: titulo gancho, hashtags, captions IG/TikTok y pack."""
    from viral import (captions, enrich_script, hook_title,
                       write_platform_pack)
    assert hook_title("En este pueblo las sombras llegan cinco "
                      "minutos tarde").startswith("¿Y si tu sombra")
    assert "😱" in hook_title("En este pueblo pasaba algo nuevo")
    for f in sorted((ROOT / "guiones").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        assert d["hook_title"] and len(d["hook_title"]) <= 100, f.name
        assert "#ElPuebloRaro" in d["description"], f.name
        assert "#fyp" in d["captions"]["tiktok_caption"], f.name
        assert "#reels" in d["captions"]["instagram_caption"], f.name
        assert "el pueblo raro" in d["tags"], f.name
    script = enrich_script({"title": "En este pueblo los espejos "
                            "guardan el reflejo de ayer",
                            "description": "Algo pasa. #shorts",
                            "tags": ["espejos"]})
    otra = enrich_script(dict(script))
    assert otra["description"].count("#ElPuebloRaro") == 1  # idempotente
    pack = write_platform_pack(tmp_path, "video.mp4", script)
    assert pack["video"] == "video.mp4"
    for nombre in ("captions.json", "caption-instagram.txt",
                   "caption-tiktok.txt", "caption-youtube.txt"):
        assert (tmp_path / nombre).exists(), nombre
    valid = validate_script({"title": "En este pueblo la gravedad "
                             "se apagaba los jueves",
                             "scenes": [_scene(text=f"Escena {i} de la gravedad rara.") for i in range(10)]})
    assert valid["hook_title"].startswith("¿Y si la gravedad")
    assert "#ElPuebloRaro" in valid["description"]
    assert captions(valid["title"])["hashtags"]["tiktok"]


def test_flotar_es_accion_valida_y_volar_alias():
    script = validate_script({"scenes": [
        _scene(speaker="chris", action="volar", characters=["chris", "nene"],
               text=f"Chris flota en el aire escena {i} del pueblo.")
        for i in range(9)]})
    assert script["scenes"][0]["action"] == "flotar"
