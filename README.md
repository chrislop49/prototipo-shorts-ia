# Prototipo de Shorts con IA gratis / de bajo costo

Genera un Short vertical completo en la nube: **Claude escribe el guion →
Pollinations genera las imágenes gratis → edge-tts pone las voces gratis →
FFmpeg edita con zoom y subtítulos → (opcional) sube a YouTube en privado**
para que tú lo revises y lo publiques. Nada se publica solo.

## Formato: historia de pueblo con diálogo (v3)

Como los Shorts de «en este pueblo…», pero con personajes propios:

- **9 escenas cortitas**: el narrador abre con el gancho, dos personajes
  originales hablan entre sí y el cierre deja una pregunta para comentarios.
- **Tres voces gratis** (edge-tts): narrador grave, personaje A masculina y
  personaje B femenina. Los subtítulos cambian de color según quién habla.
- El guion repite la ropa/descripción de los personajes en cada imagen para
  que se vean consistentes. Aun así son imágenes fijas con zoom, no clips de
  video generados como los de Higgsfield/Krea: eso es lo que lo mantiene
  casi gratis. Si luego quieres clips reales, se cambia el paso de imágenes
  por una API de video y el costo sube a US$1–4 por Short.
- 9 imágenes gratis de Pollinations tardan ~7–8 minutos por la fila gratuita
  (1 cada ~45 s). El workflow aguanta hasta 30 minutos.

## Robot 3D tipo bloque (v4/v5): animación de verdad, gratis

`src/block3d.py` es un motor 3D de software propio (Python + NumPy + Pillow,
sin Blender ni GPU): pueblo, personajes articulados de cajas que caminan,
corren, saludan, señalan, se caen y se quedan acostados, un monstruo con
cuernos y garras, bosque, flores, estatua memorial, cielos de día/tormenta/
atardecer y cámara en movimiento. Subtítulos palabra por palabra.

- `python src/demo3d.py` — demo v1 (18 s): Mateo baja el globo de Luna.
- `python src/demo3d_v2.py` — demo v2.1 (~60 s): historia larga con 7
  personajes; el pueblo teme a Mateo por ser alto, aparece un monstruo,
  Mateo lucha con él, muere salvándolos y le hacen una estatua.
  `python src/demo3d_v2.py stills` genera una foto por escena para revisar.
  Las voces van en `output/3d-v2/audio/NN.mp3` (una línea por archivo);
  sin ellas el video sale con música sintetizada y subtítulos.
  Sale en `output/3d-v21/demo-robot-3d-v21.mp4` (no sobrescribe la v2).
  La v2.1 pule la v2 sin cambiar la historia: corrige el piso que
  desaparecía (winding invertido en caja/techo/cilindro: se descartaba
  la cara superior del pasto/calle y se dibujaba la trasera; además la
  cámara pasaba dentro de la copa de un árbol en la escena de la
  estatua y una cuña verde tapaba la calle), recorta los polígonos a
  pantalla antes de dibujarlos, acorta los silencios entre líneas
  (de 71.2 s a 60.3 s, reutilizando las mismas voces) y mueve la boca
  del personaje que habla.

## Robot 3D v7: "Nene malo" + arreglos de piso y caras

- `python src/demo_nene_malo.py` — historia nueva (~58 s): en el pueblo
  nadie dice hola, todos dicen "nene malo" para todo (comprar pan,
  pedir perdón, enamorarse). Un niño nuevo, Nico, pregunta por qué:
  era lo único que decía el bebé más querido del pueblo antes de
  mudarse lejos, y el pueblo lo siguió diciendo para que, si volvía,
  supiera que era su casa. Al final vuelve, ya alto: "Volví a casa".
  Voces en `output/nene-malo/audio/NN.mp3`
  (`python src/demo_nene_malo.py voices` las genera con el tts de Muse;
  `python src/demo_nene_malo.py stills` revisa una foto por escena).
  Renderiza en paralelo con varios núcleos.
- Arreglos del motor tras la v2.1 (Christian reportó que el piso
  seguía desapareciendo y que a algunos personajes se les borraban
  ojos/boca): el orden del pintor usa la profundidad MEDIA de cada
  cara. La cara frontal de la cabeza le ganaba al ojo lejano cuando el
  personaje estaba de lado y lo tapaba; y las caras enormes del piso
  (pasto 60x60) se ordenaban mal contra calle/banqueta por tramos.
  Ahora `Scene.box/add_face` aceptan `bias` de profundidad: rasgos de
  la cara, ventanas, delantales y demás calcomanías se dibujan encima
  (bias negativo), las capas del piso y las nubes debajo (positivo);
  el piso va en teselas cortas a lo largo de la calle y sin pasto bajo
  la calle/banqueta; ojos/boca salen más de la cara y la boca va
  siempre sobre la barba, no solo al hablar.

El guion automático ya se conectó con la biblioteca de acciones
(ver v8 abajo).

## Robot 3D v11: frase única estricta, libro y voces con emoción

Feedback de Christian tras la v10 («muyy bien estan», pero...):

- **Regla estricta de frase única:** si la historia es «nadie dice
  otra cosa más que ¡NENE MALO!, excepto yo» (o HUSS HUSS HUSS),
  TODO el pueblo dice únicamente esa frase, ninguna otra palabra;
  solo Nico (el protagonista) y el narrador hablan normal. La
  validación repara cualquier palabra extra que meta el modelo y
  la sustituye por la frase con la emoción de la escena. La
  explicación del porqué va en un **libro del pueblo** que Nico
  encuentra y lee (acción `leer`, campo `book`): libro grande
  abierto en pantalla, páginas legibles que se pasan, y el
  narrador lee la página en voz alta.
- **La frase suena como EFECTO, no plana:** tonito distintivo de
  criatura (pitch marcado), eco corto y golpe musical (campanita
  alegre, grave enojado, eco largo triste), coro de voces cuando
  lo dice el pueblo entero, y el texto de la frase flota grande
  sobre la cabeza con pop y ecos fantasma, como en las
  referencias. Post-proceso con FFmpeg sobre edge-tts o el TTS
  local, así que funciona igual en la nube y en la demo.
- **Voces con emoción y puntuación:** cada línea se actúa según
  su expresión (pitch/rate/volumen: enojado grave y rápido,
  triste lento y quedito, sorprendido agudo...), el narrador
  tiene arco (misterio lento → clímax rápido → cierre tierno) y
  la línea se parte por signos con silencios reales: coma corta,
  punto larga, «...» de suspenso. Los subtítulos siguen ese
  ritmo.

## Robot 3D v10: más estilo avatar y historias LOCAS de fantasía

Christian pidió más estilo tipo avatar de bloques y nada de historias
normales/aburridas (la de ordenar la tienda salió). La v10:

- **Diseño más avatar**: proporciones clásicas de avatar de bloques,
  colores saturados, manos tipo garra, emblema y studs de juguete en
  el pecho/hombros, y accesorios vistosos por personaje: Luna con
  alas rosas y pelo de picos fucsia, Sofía con mohawk turquesa y
  capa morada, Rosa con corona, Nico con audífonos, Tomás con gafas,
  Mateo con mochila, don Pedro con bufanda. Diseño original, sin
  logos ni personajes de marcas ajenas.
- **Toby, el perro héroe**: perro cuadrúpedo de bloques con capa
  roja, collar con emblema, cola que se mueve, lengua fuera y
  poderes (estrellitas y rayos de luz). Acciones nuevas `rescatar`
  (vuela y salva a alguien) y `magia` (brillos mágicos). Toby solo
  ladra «¡Guau guau!», nunca habla como humano.
- **Historias locas de fantasía**: el prompt ahora exige una regla
  imposible (palabras mágicas que todos repiten, animales con
  poderes, objetos que hablan, gravedad rara...) y prohíbe lo
  cotidiano/aburrido, manteniendo la coherencia interna de la v9:
  la regla loca tiene su lógica «porque...» y el final la resuelve.
- **Plantillas nuevas** con las ideas de Christian: «nadie decía
  otra palabra que NENE MALO», «todos decían HUSS HUSS HUSS, excepto
  yo» y «solo los perros tenían poderes» (la demo v10, 22 escenas),
  además de las 3 de fantasía anteriores. Música con arpegio de
  campanitas.
- **Ritmo y estilo tipo referencia de Christian** (inspirado, sin
  copiar personajes ni historias): ropa detallada (corbata, banda
  diagonal, chaleco con bolsillo, delantal a cuadros, bigotes,
  fedora), pueblo más detallado (adoquín, cercas blancas, fuente,
  torre del reloj, puesto de mercado), sets nuevos «interior»
  (sala con sofá, mesa, cuadro y lámpara), «nieve» y «sepia»
  (flashback), letrero-prop grande con la frase clave de la regla,
  primeros planos emocionales, ángulos bajos de rescate y CORTE de
  cámara a mitad de cada escena: cambio de toma cada ~2 segundos,
  40+ tomas por video. El prompt pide historias largas con capas
  (18 escenas: ejemplos en cadena, intentos fallidos, giro con
  objeto, clímax, remate cómico) y diálogos cortos.

## Robot 3D v9: historias con sentido, expresiones y voces distintas

Tras la primera corrida en la nube, la v9 ataca el feedback:

- **Historias con sentido**: el prompt exige que la regla del pueblo
  tenga una razón clara («porque...»), causa-efecto escena a escena,
  nada que aparezca de la nada, el bebé solo balbucea, y el final
  resuelve la regla. La validación rechaza guiones con escenas
  repetidas, frases eternas o un bebé hablando como adulto (eso
  dispara el reintento de reparación o la plantilla de respaldo).
- **Expresiones faciales**: neutral, feliz, enojado, triste,
  sorprendido, preguntando (con «?» flotante), riendo y miedo, con
  cejas en ángulo, lágrimas, gota de sudor y boca según emoción. El
  guion trae `expression` por escena; si falta, se infiere de la
  acción (huir=miedo, proteger=enojado, celebrar=riendo...).
- **Voces más distintas**: mezcla edge-tts es-MX, es-ES y es-US con
  pitch/rate únicos por personaje (10 combinaciones, ninguna repetida).
- **Diseño más tipo avatar de bloques**: cabeza grande y cuadrada,
  torso rectangular con franja de color, brazos/piernas de bloque
  gruesos, cara plana expresiva. Diseño original, sin marcas ajenas.
- 4ª historia de plantilla: «En este pueblo la tienda cerraba los
  lunes», que luce todas las expresiones con causa y efecto claros.

## Robot 3D v8: Claude escribe, el robot anima solo en la nube 🪨

Cavernícola simple: **Claude inventa una historia nueva del pueblo, el
robot 3D la anima solo en GitHub, y tú bajas el video. Nada se
publica solo.**

La cadena (`src/robot3d.py`, la que corre el workflow):

1. **Guion**: si está el secreto `ANTHROPIC_API_KEY`, Claude API
   escribe el guion en JSON (historia «En este pueblo...», 14 escenas,
   personajes y acciones solo de la lista permitida). Si no hay llave
   o Claude falla, prueba Pollinations gratis; si también falla, usa
   una de 3 historias de plantilla que rotan por día. **Sin llave
   igual sale video**, solo que con historias repetidas o gratis.
2. **Voces**: edge-tts gratis, una voz/tono distinto por personaje
   (narrador, Mateo, Luna, don Pedro, doña Rosa, Luis, niños). Si una
   línea falla, sale con silencio y subtítulos; la corrida no muere.
3. **Animación**: el motor `src/block3d.py` coreografía cada escena
   según su acción (caminar, saludar, señalar, huir, proteger, caer,
   celebrar, tienda, bosque, llegar, despedida, atardecer...),
   bocas en movimiento, subtítulos palabra por palabra y música
   sintetizada según el ánimo de la escena. 720x1280 a 30 fps.
4. **Entrega**: el video y `metadata.json` quedan como artefacto por
   14 días. Subida a YouTube solo si marcas `upload` al correr el
   workflow, y **siempre en privado** para que lo revises tú.

Las 2 historias hechas a mano (`nene-malo`, `heroe`) siguen en
`src/cloud_render.py` por si quieres renderizarlas tal cual:
`python src/cloud_render.py --story nene-malo`.

Tiempo estimado en la nube (runner de GitHub, 4 núcleos): guion
segundos, voces ~1 min, render de ~60 s a 30 fps unos **4-8 minutos**
(estimación; la primera corrida real dice el tiempo de verdad). El
workflow aguanta hasta 45 minutos.

Piedra por piedra, para pedir un video tú mismo:

1. 🪨 Entra a tu repo en GitHub y aprieta la pestaña **Actions**.
2. 🪨 A la izquierda aprieta **Short diario (privado)**.
3. 🪨 Aprieta **Run workflow**, escribe un tema o regla rara si
   quieres (o déjalo así), NO marques upload todavía, botón verde.
4. 🪨 Espera la palomita verde ✅ (varios minutos, es normal).
5. 🪨 Aprieta la corrida, baja a **Artifacts** y descarga `short-3d`.
   Adentro, en `output/`, va el `.mp4` y `metadata.json`.

Además corre solo diario a las 9:00 a. m. CDMX (15:00 UTC).

### Qué falta conectar (cuando quieras)

- **Llave de Claude** (opcional, recomendado): saldo de API en
  console.anthropic.com (la suscripción de claude.ai no incluye la
  API; cada guion cuesta como US$0.001), crear la API key y guardarla
  en tu repo en **Settings → Secrets and variables → Actions** como
  `ANTHROPIC_API_KEY`. Nunca la pegues en chat, fotos ni commits.
- **YouTube** (opcional): secretos `YOUTUBE_CLIENT_ID`,
  `YOUTUBE_CLIENT_SECRET` y `YOUTUBE_REFRESH_TOKEN` (ver sección
  YouTube abajo). Sin eso, no marques `upload`.

## Costos reales por video

| Pieza | Servicio | Costo |
|---|---|---|
| Guion | Claude Haiku 5.5 (API) | ~US$0.001 (US$0.10/US$0.50 por millón de tokens) |
| Imágenes | Pollinations nivel clásico | Gratis, 1 cada ~45 s por IP, con logo, máx. 768 px de área |
| Voz | edge-tts | Gratis |
| Edición | FFmpeg en GitHub Actions | Gratis en repos públicos; minutos incluidos en privados |
| Subida | YouTube Data API | Gratis (100 subidas/día por proyecto) |

Total típico: **menos de 1 centavo de dólar por video**. El precio de eso:
las imágenes son fijas con zoom (no video generado como Krea), Pollinations
gratis es lento y puede fallar (hay respaldo local), y la calidad depende
del guion. Si luego quieres clips de video de verdad, se cambia el paso de
imágenes por una API de video (Krea/fal) y el costo sube a US$1–4 por Short.

> Ojo: la **suscripción de Claude (claude.ai) no incluye la API**. Para el
> guion necesitas saldo de API en console.anthropic.com, o usa
> `--provider pollinations` para guion gratis sin llave (peor calidad).

## Robot 3D v12: cámara, detalle y frase recreada

- Repertorio de tomas por mitad de escena: cenital, primer plano,
  plano medio, general, contrapicado, lateral y seguimiento, con
  dolly/paneo/zoom suaves dentro de cada plano.
- Personajes con ropa a rayas/cuadros, bufandas, gorro con carita,
  pecas, pestañas, aretes, bolsillo en delantal y suela de zapato.
- Pueblo con dos puestos de mercado, letreros, globos, piedras,
  arbustos, ventanas con luz y macetas; interior con repisa, tazas,
  frutero, diploma, celular y micrófono. Luz más suave y viñeta.
- Subtítulos en mayúsculas con palabras clave en cian/amarillo/rosa.
- Frase-regla recreada con voz propia (nunca el audio del creador de
  referencia): fundamental fijo ~278-365 Hz según emoción, duración
  ~1.1 s por frase, brillo de bocina, eco mínimo y coro pegado.

## Probarlo en tu compu

```bash
pip install -r requirements.txt   # + FFmpeg instalado
# Sin gastar nada y sin internet (guion de ejemplo + tarjetas locales):
python src/pipeline.py --provider template --images local --name demo
# Con Claude + imágenes gratis (tarda ~5 min por el límite de Pollinations):
export ANTHROPIC_API_KEY=...      # nunca la pegues en un chat
python src/pipeline.py --provider claude --images pollinations \
  --topic "el alumno nuevo era el hijo del director" --name short1
```

El video queda en `output/<nombre>/<nombre>.mp4` con `metadata.json`
(título, descripción, etiquetas y costo del guion).

## Correrlo solo en la nube (GitHub Actions, gratis)

Desde la v8 esto es el robot 3D con guion automático (ver la sección
v8 arriba, piedra por piedra): sube esta carpeta a un repo de GitHub
(público = minutos gratis), aprieta **Actions → Short diario
(privado) → Run workflow** y descarga el artefacto. Sin llave de
Claude igual funciona (Pollinations gratis o plantilla). El workflow
`.github/workflows/daily.yml` también corre solo diario 9:00 a. m.
CDMX y deja el video como artefacto por 14 días.

## Conectar YouTube (una sola vez)

1. En Google Cloud crea un proyecto y activa **YouTube Data API v3**.
2. Configura la pantalla de consentimiento OAuth y crea un cliente OAuth
   (tipo escritorio o web) con el alcance `youtube.upload`.
3. Autoriza con la cuenta dueña del canal pidiendo acceso *offline* para
   obtener el **refresh token**; guárdalo como secreto junto al client ID
   y secret. Nunca lo compartas.
4. **Importante:** mientras la app OAuth esté en modo *Testing*, el refresh
   token caduca a los 7 días. Para que corra solo de verdad hay que
   publicar/verificar la app en Google.
5. La subida entra como **privada** y marcada como contenido generado con
   IA. Tú la revisas y la publicas desde YouTube Studio.

## Reglas para no matar el canal

- YouTube no prohíbe la IA, pero niega monetización a canales que se ven
  producidos en masa con la misma plantilla. Varía temas, personajes y
  estructura; aporta algo tuyo.
- Nada de copiar historias virales ni usar personajes/música con copyright
  (incluido “estilo Roblox” con assets del juego). Personajes propios.
- Declara el contenido como generado con IA cuando YouTube lo pida y
  marca bien si es contenido para niños.
- Revisa cada video antes de publicar: la automatización propone, tú decides.
- `MAX_VIDEOS_PER_DAY` pone un tope diario para que un error no gaste saldo.

## Estructura

- `src/robot3d.py` — v8: guion Claude/Pollinations/plantilla → robot 3D.
- `src/cloud_render.py` — renderiza las 2 historias fijas con edge-tts.
- `src/block3d.py` — motor 3D de software (pueblo, personajes, monstruo).
- `src/demo_nene_malo.py` / `src/demo3d_v2.py` — las 2 historias 3D.
- `src/pipeline.py` — pipeline viejo de imágenes (ya no corre en la nube).
- `src/youtube_upload.py` — subida privada con OAuth (aún sin conectar).
- `.github/workflows/daily.yml` — corrida diaria en la nube (v8, robot 3D).
- `tests/` — pruebas rápidas sin internet: `python -m pytest tests/`

## Robot 3D v13: sin «todos dicen», escenarios y motivo sonoro

Christian pidió salir de las historias de frase única («mejor esas
historias de todos dicen algo no»). La v13 reanaliza referencias
estilo GELO (regla imposible, protagonista nuevo que no entiende,
ejemplos en cadena por escenarios, giro emotivo, remate cómico) sin
copiar personajes, historias ni audio.

- **5 historias nuevas en rotación** (22-25 escenas): cada persona
  tiene su propia canción; las huellas brillan según la emoción;
  las puertas llevan a ayer; la gravedad se apaga los jueves; solo
  los perros tienen poderes. Las de NENE MALO/HUSS quedaron en
  `guiones/archivo-frase-unica/` y ya no rotan; el prompt prohíbe
  «todos dicen X» y la validación rechaza guiones nuevos así.
- **Escenario por escena (`set`)**: calle, plaza, escuela (pasillo
  con casilleros), salon (pizarrón y pupitres), autobus (parada con
  autobús amarillo), bus_interior (asientos y tubos), mercado
  (puestos con toldo a rayas y banderines), calle_colores (casas de
  colores con ventanas abiertas y vecinos), cocina (estufa, refri,
  mesa puesta), interior y bosque. Si el guion no trae `set`, se
  infiere del texto.
- **Motivo sonoro (`motif`)**: cancion (4 notas propias por
  personaje), campana, bocina, puerta, ladrido, brillo, reloj y
  golpe, sintetizados sobre la música de fondo por mood.
- **Roles nuevos**: maestra con lentes, alcalde con banda y
  sombrero, chofer con gorra, abuela con bufanda; Nico es el
  protagonista firma con traje turquesa, sombrero y lentes.
- Demo: `python src/robot3d.py --script-file
  guiones/01-cancion-personal.json --tts local --name demo-v13`.

## v13.1: voz normal e instrumentos por escena

Christian: la v13 «suena muy rápido, como en por dos» y pidió
tambores/trompetas según el video, con voz normal (ni lenta ni
rápida) y toda la emoción.

- **Voz a conversación normal (~150-175 ppm)**: el TTS local a
  velocidad 100 ya hablaba a ~215 ppm y la emoción lo subía más.
  Bases más bajas (edge y local), emoción mueve el ritmo máximo
  ±15%, pausas naturales de puntuación y, como garantía,
  `normalize_voice_tempo()` mide cada línea y la estira al
  objetivo sin cambiar el tono. La escena se alarga lo que la
  voz necesite; subtítulos y tomas quedan sincronizados.
- **Instrumentos sintetizados por escena**
  (`scene_instruments()`): banda pueblerina (tambor bombo/caja/
  platillo + trompetas + tuba) en festival/mercado/alcalde,
  marimba en escuela, tambor+guitarra en autobús, piano en
  abuela/cocina/tristeza, cuerdas en tensión/noche, guitarra en
  la calle tranquila, campanas en magia. La canción personal de
  cada personaje suena con su instrumento: trompeta el alcalde,
  tambor el chofer, piano la abuela, marimba la maestra.
- **Volumen parejo**: mezcla con loudnorm (antes -24 dB medio).

## v14: voz sin ardilla y formato reel normal por partes

Christian: la v13.1 «suena como ardilla» y pidió estudiar dos
videos (GELO: reel de pueblo seguido, escena a escena; Hannah:
pregunta gancho, segunda persona, libreta y «Part 1») y remató:
«HAZLO NORMAL COMO REEL» y «NOOOO PANTALLA DIVIDIDA NO».

- **Ardilla fuera**: pitch objetivo natural humano por personaje
  (`VOICE_PITCH_TARGET`: narrador ~122 Hz grave-cálido, adultos
  108-190, niños 215-260), medido por autocorrelación con
  corrección de octava y corregido sin cambiar duración
  (`normalize_voice_pitch()`). La emoción ya no sube el pitch:
  extras de ±9 Hz máximo en edge y factor 0.94-1.03 en local;
  intención y ritmo ±15% se quedan. Velocidad normal como
  hablando (~150-170 ppm) igual que v13.1.
- **Formato reel normal**: vertical 9:16 pantalla completa,
  historia seguida escena a escena, SIN pantalla dividida.
  Tarjeta de título con la pregunta gancho solo como apertura
  (primera escena, palabras clave en rojo) y «Parte 1» solo en
  el cierre con cliffhanger; nada fijo encima todo el video.
- **Segunda persona y serie**: prompt y plantilla con narrador
  que te habla a ti («Se te cae el lápiz...»), ejemplos
  cotidianos en cadena, revelación con libreta/diario
  (`book` + `book_title`), efectos de texto `sfx`
  (¡PAF! ¡PLOP! ¡BOOM!) y cliffhanger + pregunta a comentarios.
- **Historia nueva en rotación** (6 en total):
  `guiones/06-abuela-pistas-secretas.json` — «¿Y si tu abuela
  llevara 10 años dejándote pistas en secreto?», Parte 1.
- Subtítulos amarillos con contorno y expresiones faciales más
  marcadas (cejas/ojos/boca más grandes).

## v15: la fuente de la plaza narra (prueba de estilo) + PI EI EF fuera

Christian pidió replicar el estilo GELO «exacto exactito» como
prueba privada, arreglar el «PI EI EF» y poner varias voces.
Se replica estructura y ritmo (narrador-objeto en primera
persona, ejemplos en cadena, giro emotivo, cierre tierno) con
guion, nombres y diálogos propios; sin copiar texto ni audio de
la referencia y sin publicar nada.

- **PI EI EF fuera**: las onomatopeyas (¡PAF! ¡PLOP! ¡BOOM!) se
  sacan del texto hablado (`extract_onomatopoeias()` en
  validación y `spoken_text()` en `generate_voice()`, defensa en
  profundidad) y quedan solo como texto grande en pantalla +
  golpe sintetizado en `build_music()`. La voz jamás las deletrea.
- **Varias voces de verdad**: combinaciones únicas por personaje
  en edge-tts (es-MX/es-ES/es-US con pitch/rate propios) y en el
  TTS local (17 voces distintas; antes varios compartían).
  Nuevos: la **fuente** (grave y cálida, con eco de agua suave
  `apply_water_echo()`) y **don Beto el panadero**. Pitch natural
  sin ardilla y velocidad normal como hablando se quedan.
- **Set `plaza_fuente`**: fuente personaje central con sombrero
  rojo y lentes grandes, pila con peces y monedas, canales de
  agua, torre del reloj, casas de colores, puestos, farolas y
  árboles. Campo `fx` por escena: `moneda`, `corazon` (corazón
  de monedas), `seca`, `lluvia`, `arcoiris`, `paraguas`.
  Motivos nuevos: `agua`, `moneda`, `lluvia`.
- **Historia nueva en rotación** (7 en total):
  `guiones/07-fuente-de-la-plaza.json` — «Soy la fuente de la
  plaza y guardo los deseos del pueblo», 22 escenas, reel normal
  sin «Parte 1» (`part: 0`).

## v16: habla fluida + prueba Three.js

- **Habla fluida (feedback: «habla muy robótico, entrecortado»):** la
  causa era partir cada línea por puntuación y pegar silencios de
  0.28–0.65 s entre pedazos, encima de la pausa propia del TTS
  (huecos internos medidos de 0.6–0.9 s). Ahora cada línea se genera
  completa de una sola vez, con entonación continua, recorte suave de
  silencios internos largos (máx. 0.30 s; 0.45 s con suspenso «...»)
  y normalización de tempo acotada. El prompt pide habla natural con
  muletillas ligeras («pues», «mira», «¿sabes?»), nada de telegramas.
- **Three.js (`threejs/`):** prueba de la plaza de la fuente con motor
  3D real (luz suave, sombras, agua animada), renderizada con
  Node.js + Chrome headless + FFmpeg. Ver `threejs/README.md` para
  correrla local y en GitHub Actions (gratis).

## v17: motor Three.js genérico + 5 demos de 1:30 o más

El robot completo migró a Three.js: `threejs/engine.js` consume el
mismo guion JSON (con tiempos reales de audio que inyecta
`src/robot3d.py`) y dibuja cualquier historia de forma determinista
—sets (calle, plaza, plaza_fuente, escuela, salón, autobús e
interior, mercado, calle de colores, cocina, interior, bosque),
personajes con expresiones, subtítulos palabra a palabra, tomas
cerca/lejos que rotan cada ~2.3 s y efectos visuales por escena
(`fx`: moneda, corazón, seca, lluvia, arcoíris, paraguas,
huellas brillantes según la emoción, puertas azul/verde de
ayer/hoy; notas musicales cuando el motivo es `cancion`; Toby
vuela en `magia`/`rescatar`). El motor casero de Python queda de
respaldo con `--engine block`.

```bash
# Demo local (voces locales, sin gastar): 15 fps para que el
# render por software (SwiftShader, sin GPU) no tarde de más.
# En GitHub Actions el workflow usa 20 fps.
MAX_VIDEOS_PER_DAY=99 python src/robot3d.py --engine threejs \
  --script-file guiones/07-fuente-de-la-plaza.json \
  --tts local --fps 15 --workers 1 --name demo-fuente-corregida
```

Demos v17 revisadas fotograma a fotograma (contact sheets) y por
medición de audio: fuente de la plaza, canción personal, perros
con poderes, puertas a ayer y huellas que brillan; todas de
1:30 o más, con voces distintas por personaje y efectos de
sonido sintetizados (motivos + onomatopeyas `sfx` fuera de la
voz). La cadena de la fuente quedó causa-efecto: el alcalde grita
su deseo y rompe el secreto → la fuente pierde agua y el reloj se
queda en casi las cinco → Tomás y Luna coinciden → confiesan →
la fuente despierta, lluvia, paraguas y arcoíris. El ritual de la
moneda: quien pide se queda quieto, la cámara sigue la moneda
girando, salpica en la pila y recién entonces primer plano de la
cara mientras dice el deseo (`voice_lead`).

Las plantillas de respaldo (`script_template`) ya no son copias
pegadas en el código: se cargan de `guiones/*.json`, una sola
fuente de verdad. Nada se publica solo: la subida a YouTube sigue
siendo privada y solo con `--upload` explícito.

## v18: render en pedazos paralelos en GitHub

La corrida #4 (24 dic 2026) fue cancelada por GitHub tras 2 h: un solo
job renderizando Three.js sin GPU (y con 2 workers de Chrome peleando
la CPU) no cabe. La v18 parte el video en 10 pedazos de frames que se
cocinan en paralelo, cada uno en su propia máquina, a la misma calidad
que los videos locales (720x1280, 15 fps). `src/cloud_chunks.py` hace
`prepare` (guion + voces + plan), `chunk` (un pedazo, 1 worker) y
`assemble` (une y mezcla voces + música). La corrida manual #6
(24 dic 2026, historia de las sombras) salió en 3 min 41 s y Christian
la aprobó, así que la v19 enciende la producción diaria.

## v19: El Pueblo Raro, 5 videos diarios en privado

El canal de destino es **El Pueblo Raro** (canal nuevo de historias,
nunca el canal personal). El workflow corre solo **5 veces al día**.
GitHub programa en UTC y CDMX es UTC-6 todo el año:

| CDMX | UTC (cron) |
|---|---|
| 07:00 | `0 13 * * *` |
| 10:00 | `0 16 * * *` |
| 13:00 | `0 19 * * *` |
| 16:00 | `0 22 * * *` |
| 19:00 | `0 1 * * *` (día siguiente en UTC) |

GitHub puede arrancar unos minutos tarde; la historia y el nombre se
eligen por el cron que disparó la corrida, no por la hora real.

- **Historia distinta en cada corrida:** se barajan las 10 historias de
  `guiones/` con la fecha CDMX como semilla y cada hora toma una
  posición distinta: las 5 del día nunca se repiten y el orden cambia
  diario. Nombre único por corrida: `short-AAAA-MM-DD-HH00`.
- **Siempre privado, nunca público:** cada corrida programada intenta
  subir a El Pueblo Raro con privacidad `private` fija en el código.
  Christian revisa en YouTube Studio y publica él, si quiere.
- **Sin secretos no falla:** si faltan `YOUTUBE_CLIENT_ID`,
  `YOUTUBE_CLIENT_SECRET` o `YOUTUBE_REFRESH_TOKEN`, la corrida deja
  aviso en el log y el video queda como artefacto privado de GitHub
  (`short-3d-short-AAAA-MM-DD-HH00`, 14 días). Si la subida falla por
  otra causa, igual: artefacto + aviso, la corrida no se pierde.
- **Costo:** el repo es público, así que los minutos de Actions son
  gratis. Estimación con la corrida #6 (3 min 41 s de pared, 12 jobs):
  ~25 job-minutos por video, ~125 al día. La cuota gratuita de YouTube
  Data API (10 000 unidades/día; cada subida cuesta ~1 600) alcanza
  para las 5 subidas diarias.

### Cómo revisar los videos

1. 🪨 Con secretos puestos: entra a **YouTube Studio** con la cuenta de
   **El Pueblo Raro** → **Contenido**. Ahí aparecen en **Privado**;
   míralos y cambia la visibilidad solo de los que apruebes.
2. 🪨 Sin secretos: en GitHub, pestaña **Actions** → la corrida de la
   hora que quieras → **Artifacts** → descarga `short-3d-...`. Adentro
   van el `.mp4`, `metadata.json` y `script.json`.

### Secretos OAuth de El Pueblo Raro, piedra por piedra

Esto se hace una sola vez, en computadora. **Nunca pegues las llaves en
chat, fotos ni commits**: se copian directo de Google a GitHub.

1. 🪨 Crea primero el canal **El Pueblo Raro** en YouTube (canal nuevo
   en tu cuenta de Google, no el personal).
2. 🪨 En [Google Cloud Console](https://console.cloud.google.com/) crea
   un proyecto (p. ej. `el-pueblo-raro`) y activa **YouTube Data API v3**
   en **APIs y servicios → Biblioteca**.
3. 🪨 En **APIs y servicios → Pantalla de consentimiento OAuth** elige
   **Externo**, pon nombre a la app y tu correo; agrega el alcance
   `https://www.googleapis.com/auth/youtube.upload` y agrégate como
   usuario de prueba.
4. 🪨 En **Credenciales → Crear credenciales → ID de cliente OAuth**,
   tipo **Aplicación de escritorio**. Guarda el **Client ID** y el
   **Client Secret** solo para el paso 6.
5. 🪨 Para el **refresh token**: abre
   [OAuth 2.0 Playground](https://developers.google.com/oauthplayground),
   en el engrane marca **Use your own OAuth credentials** y pega ahí tu
   Client ID y Secret; en el paso 1 escribe el alcance
   `https://www.googleapis.com/auth/youtube.upload` y autoriza. **Al
   elegir cuenta/canal, elige El Pueblo Raro**, no tu canal personal.
   En el paso 2 aprieta **Exchange authorization code for tokens** y
   copia el **Refresh token**.
6. 🪨 En GitHub: repo → **Settings → Secrets and variables → Actions →
   New repository secret**. Crea los tres, uno por uno, pegando cada
   valor directo: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` y
   `YOUTUBE_REFRESH_TOKEN`.
7. 🪨 Prueba: **Actions → Run workflow** con un guion y `upload`
   marcado. Debe aparecer un video **privado** en El Pueblo Raro. Si
   aparece en otro canal, borra los secretos y repite el paso 5
   eligiendo el canal correcto.

Ojo: mientras la pantalla de consentimiento esté en modo **Testing**,
el refresh token caduca a los **7 días** y las subidas empiezan a
fallar (los videos siguen quedando como artefacto). Para que corra solo
de verdad hay que publicar la app en la pantalla de consentimiento;
Google puede pedir verificación por el alcance de subida.

## v21 viral: metadatos y redes sociales

Cada video sale con **título gancho** («¿Y si tu sombra llegara 5
minutos tarde? 😱»), descripción con primera línea gancho, pregunta a
comentarios y hashtags (`#ElPuebloRaro #HistoriasAnimadas #Shorts
#fyp #parati #animacion3d #historiascortas`), tags de búsqueda y un
**pack de publicación** junto al video en el artefacto:
`captions.json`, `caption-youtube.txt`, `caption-instagram.txt` y
`caption-tiktok.txt` (hashtags distintos por plataforma). El código
vive en `src/viral.py`; los 10 guiones ya traen `hook_title` y
`captions`, y la generación nueva los arma sola.

### Qué falta para automatizar cada red

- **YouTube Shorts:** ya automatizado (privado, Christian publica).
  Falta publicar la app OAuth para que el refresh token no caduque a
  los 7 días en modo Testing.
- **Instagram Reels:** falta crear la cuenta **@elpuebloraro** (o el
  handle libre más cercano) como cuenta profesional/creador vinculada
  a una página de Facebook, crear una app en Meta for Developers con
  el permiso `instagram_content_publish`, pasar la revisión de la app
  de Meta y guardar el token de larga duración como secreto
  `INSTAGRAM_ACCESS_TOKEN` (+ `INSTAGRAM_USER_ID`). La API publica
  Reels desde una URL pública del video, así que hace falta hospedar
  el `.mp4` en un enlace público temporal. Mientras tanto: descargar
  el artefacto y subir a mano pegando `caption-instagram.txt`.
- **TikTok:** falta crear la cuenta **@elpuebloraro**, registrar una
  app en TikTok for Developers con el producto Content Posting API
  (alcance `video.publish`), pasar la auditoría de TikTok (sin
  auditoría solo publica en privado/borrador para la propia cuenta) y
  guardar `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` y el refresh
  token como secretos. Mientras tanto: subir a mano pegando
  `caption-tiktok.txt`.
- **Otras redes (opcional):** Facebook Reels sale casi gratis de la
  misma app de Meta que Instagram; X/Twitter no vale la pena para
  video vertical sin pagar API.

Regla de la casa: nada se publica solo en ninguna red; todo nace en
privado/borrador y Christian aprueba antes de hacerlo público.
