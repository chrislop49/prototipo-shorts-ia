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

1. Sube esta carpeta a un repo de GitHub (público = minutos gratis).
2. **Para la primera prueba no necesitas ningún secreto ni saldo:**
   aprieta **Run workflow** y el guion sale gratis (Pollinations).
   Cuando quieras guiones con Claude, en **Settings → Secrets and
   variables → Actions** crea el secreto `ANTHROPIC_API_KEY` y el robot
   cambia solo a Claude en la siguiente corrida.
3. El workflow `.github/workflows/daily.yml` corre diario 9:00 a. m. CDMX
   y deja el video como artefacto descargable. Con el botón
   **Run workflow** puedes pedir uno al momento y elegir si se sube.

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

- `src/pipeline.py` — guion, imágenes, voz, edición y guardas de costo.
- `src/youtube_upload.py` — subida privada con OAuth.
- `.github/workflows/daily.yml` — corrida diaria en la nube.
- `tests/` — pruebas rápidas sin internet: `python -m pytest tests/`
