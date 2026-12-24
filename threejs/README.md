# Robot de Shorts en Three.js — motor genérico v17

Motor 3D del robot de Shorts: `engine.js` dibuja cualquier guion
JSON de `../guiones/` (sets, personajes, expresiones, subtítulos,
tomas cerca/lejos y `fx` por escena) y `render.mjs` lo captura
frame a frame con **Node.js + Chrome headless + FFmpeg**. Sin GPU:
WebGL corre por software (SwiftShader), por eso las demos locales
se renderizan a **15 fps** y el workflow de Actions a 20 fps.
`scene.js` + `cues.json` quedan como la prueba v16 original de la
plaza de la fuente (compatibilidad sin `--story`).

## Archivos

| Archivo | Qué es |
|---|---|
| `index.html` | Lienzo 720×1280 + overlay de subtítulos/título (se captura en el frame) |
| `engine.js` | Motor genérico v17: sets, elenco, cámara, subtítulos y `window.renderFrame(t)` determinista |
| `scene.js` | Prueba v16 de la plaza de la fuente (compatibilidad) |
| `cues.json` | Tiempos de la prueba v16 (solo sin `--story`); en v17 los tiempos reales de audio vienen en el JSON que escribe `src/robot3d.py` |
| `render.mjs` | Abre la escena en Chrome headless, captura frame a frame (720×1280, 30 fps) y lo pasa por stdin a FFmpeg |
| `package.json` | Dependencias: `three` + `puppeteer` (descarga su propio Chrome) |

Salida: `../output/demo-v16/threejs-silent.mp4` (silencioso; las voces se
mezclan después con los tiempos de `cues.json`) y stills en
`../output/demo-v16/stills/`.

## Correr local

Requisitos: Node 20+ y FFmpeg en el PATH.

```bash
cd threejs
npm install          # instala three + puppeteer (y su Chrome, ~170 MB, en ~/.cache/puppeteer)
npm run stills       # solo stills de revisión (rápido, para iterar la escena)
npm run render       # video completo silencioso
node render.mjs --story ../output/<nombre>/story-threejs.json --out /ruta/salida.mp4 --fps 15 --workers 1
```

Para ver la escena en un navegador normal hay que servirla por HTTP (los
módulos ES no cargan desde `file://` por CORS): `python3 -m http.server 8000`
dentro de `threejs/` y abrir `http://localhost:8000`. Usa los cues de
respaldo embebidos en `scene.js` si no se inyecta `cues.json`. El importmap
apunta a `./node_modules/three/...`, así que `npm install` es necesario antes.
`render.mjs` ya levanta su propio servidor estático local, no hay que hacer
nada extra para renderizar.

### Cómo funciona el render determinista

Nada depende del reloj real ni de `requestAnimationFrame`. `render.mjs` llama
`window.renderFrame(t)` con `t = frame / fps`, la escena coloca cámara,
personajes, agua, chorros, peces y subtítulos según `t`, y Puppeteer captura
un PNG que va directo al stdin de FFmpeg (`image2pipe` → libx264). El mismo
`t` siempre produce el mismo frame: se puede re-renderizar un tramo o sacar
stills exactos sin drift.

Flags de Chrome usados (con reintentos en `render.mjs`):
`--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader
--no-sandbox --disable-dev-shm-usage`.

## En GitHub Actions (gratis)

El runner `ubuntu-latest` ya trae Chrome y FFmpeg; Puppeteer puede usar su
propio Chrome descargado en `npm ci`/`npm install` (queda cacheable). Ejemplo
de job (no creado todavía; nada se ha subido a GitHub):

```yaml
name: render-threejs
on: workflow_dispatch
jobs:
  render:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm, cache-dependency-path: threejs/package-lock.json }
      - name: FFmpeg (ya viene en el runner; esto lo asegura)
        run: ffmpeg -version || (sudo apt-get update && sudo apt-get install -y ffmpeg)
      - name: Instalar dependencias
        working-directory: threejs
        run: npm ci
      - name: Renderizar
        working-directory: threejs
        run: node render.mjs
      - uses: actions/upload-artifact@v4
        with:
          name: demo-v16
          path: output/demo-v16/
```

Notas: el render por software en el runner (2 vCPU en repos públicos) será
más lento que en local; si el tiempo aprieta, bajar a 24 fps o renderizar en
tramos por toma y concatenar. `node_modules/` no va en el repo (ver
`.gitignore`); `package-lock.json` sí, para `npm ci`.

## Qué falta para migrar el robot completo

Esta prueba es **una escena escrita a mano**. Para reemplazar el motor Python
haría falta, en orden:

1. **Coreografía por guion JSON**: que `scene.js` lea el mismo formato de
   guion que hoy consume `robot3d.py` (escenas con speaker/text/action/mood/
   characters/expression/set/motif/fx) y genere tomas, posiciones y acciones
   automáticamente, en vez de la línea de tiempo fija de esta demo. Es el
   trabajo grande: biblioteca de acciones (caminar, saludar, señalar, caer,
   celebrar, huir…) con pivotes articulados, como ya existen en Python.
2. **Sets reutilizables**: plaza (esta), calle del pueblo, interior, bosque,
   atardecer/tormenta (cielo, luz y niebla por `setting`), props por escena
   (moneda, corazón, paraguas, libro…) y motivos (agua, reloj, arcoíris…).
3. **Personajes y expresiones**: elenco completo con accesorios (ya hay 5:
   Tomás, Luna, abuela, alcalde, panadero) y caras por expresión
   (feliz/triste/sorprendido/miedo/riendo): ojos/boca intercambiables y boca
   que se mueve al hablar, sincronizada con el cue activo.
4. **Voces y subtítulos del pipeline Python (reutilizables tal cual)**:
   edge-tts por línea, mezcla con música y SFX en FFmpeg, y subtítulos
   palabra por palabra. Aquí los subtítulos ya salen dibujados en el frame
   desde `cues.json`; la mezcla de audio solo necesita start/end por línea.
   Si se quiere subtítulo quemado con el mismo estilo, conviene que el
   generador de cues salga de las duraciones reales del TTS (como hace hoy
   el pipeline Python) y se inyecte a la escena antes de renderizar.
5. **Cámara automática**: reglas de encuadre por acción (primer plano al que
   habla, seguimiento al que camina, general de grupo, contrapicado) con
   easing y cortes, generalizando las 5 tomas fijas de esta prueba.
6. **Integración**: un solo comando/workflow que haga guion → voces → cues →
   render Three.js → mezcla → artefacto privado para aprobación de Christian
   (nada se publica solo, igual que ahora).

## Limitaciones honestas de esta prueba

- WebGL por software (SwiftShader): correcto pero lento comparado con GPU.
  Medido en esta VM (1.5 CPU compartidas): ~600–990 ms/frame según la toma;
  el render completo de este clip (28.8 s, 864 frames) tardó 781 s
  (~13 min, 904 ms/frame total incluyendo FFmpeg).
  Ya va optimizado para CPU: materiales Lambert (no Standard), sin MSAA,
  mapa de sombras 1024 refrescado cada 2 frames, piezas chicas sin sombra y
  captura JPEG q92 para el video (PNG solo en stills). Renderizar en
  paralelo con varias páginas de Chrome **no** ayuda aquí: satura
  SwiftShader y la captura hace timeout. Si hiciera falta acelerar, bajar la
  resolución interna del canvas a 0.8× (576×1024 escalado a 720×1280, los
  subtítulos HTML quedan nítidos) recorta ~24% del tiempo a cambio de un
  3D algo más suave. En un runner de GitHub Actions (2 vCPU) espera tiempos
  del mismo orden: un Short de 60 s tomaría ~25+ min de job, dentro del
  límite gratuito pero no instantáneo.
- Los personajes son bloques con accesorios, no modelos esculpidos; la mejora
  frente al motor casero viene de luz/sombras/materiales/cámara, no de
  geometría compleja.
- Subtítulos en overlay HTML: se ven nítidos, pero el resaltado palabra por
  palabra es lineal dentro del cue; con voces reales conviene alimentar
  tiempos por palabra o aceptar la aproximación.

## v17: motor genérico + fuente corregida

`engine.js` ya es el motor genérico (consume el guion JSON con tiempos
reales que inyecta `src/robot3d.py --engine threejs`); `scene.js`/`cues.json`
quedan como la prueba v16. La historia de la fuente
(`guiones/07-fuente-de-la-plaza.json`, sincronizada con la plantilla de
`robot3d.py`) se reescribió con cadena causa-efecto cerrada y el **ritual de
la moneda**: quien pide se queda quieto frente a la fuente, lanza la moneda
desde su mano, la cámara la sigue girando en primer plano, salpica en la pila
y recién entonces agranda a su cara mientras dice el deseo. Para eso el
guion usa campos opcionales por escena: `voice_lead` (aire antes de la voz),
`dry`/`dry_end` (sequía gradual de la fuente) y `clock`/`clock_end` (hora
del reloj de la torre, p. ej. 4.92 = casi las cinco parado).
