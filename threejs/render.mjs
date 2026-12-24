// Renderiza el robot Three.js a MP4 silencioso, frame a frame y
// determinista: Chrome headless (Puppeteer) -> window.renderFrame(t)
// -> screenshot JPEG -> FFmpeg. La historia (guion + tiempos reales de
// audio) la escribe src/robot3d.py como JSON y se inyecta en la página.
//
// Uso:
//   node render.mjs --story ../output/<nombre>/story-threejs.json \
//        --out ../output/<nombre>/silent.mp4 --fps 30 --workers 3
//   node render.mjs --story ... --stills --stills-dir ../output/x/stills
// Sin --story usa cues.json (prueba v16, compatibilidad).
import puppeteer from 'puppeteer';
import { spawn } from 'node:child_process';
import {
  readFileSync, mkdirSync, writeFileSync, existsSync, statSync, rmSync,
} from 'node:fs';
import { createServer } from 'node:http';
import { dirname, resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const getArg = (name, def) => {
  const i = args.indexOf(name);
  return i >= 0 && args[i + 1] ? args[i + 1] : def;
};
const STILLS_ONLY = args.includes('--stills');
const RESUME = args.includes('--resume'); // salta frames ya capturados
const FPS = Number(getArg('--fps', '30'));
// 1 worker por defecto: con 2+ paginas en CPU chica (SwiftShader)
// las capturas se cuelgan; medido 24 dic 2026: 1 worker estable
// a ~580 ms/frame, 2-4 workers se atascan o dan timeout
const WORKERS = Math.max(1, Number(getArg('--workers', '1')));
const QUALITY = Number(getArg('--quality', '88'));
const storyPath = getArg('--story', null);
let story;
if (storyPath) {
  story = JSON.parse(readFileSync(resolve(process.cwd(), storyPath), 'utf8'));
} else {
  // Compatibilidad v16: cues fijos -> historia de una escena por cue.
  const cues = JSON.parse(readFileSync(resolve(here, 'cues.json'), 'utf8'));
  story = {
    title: cues.title, title_card: '', part: 0, duration: cues.duration,
    scenes: cues.cues.map((c, i) => ({
      index: i, speaker: c.speaker, text: c.text, action: 'grupo',
      mood: 'alegre', setting: 'dia', set: 'plaza_fuente', expression: 'feliz',
      characters: ['tomas', 'luna', 'abuela'], fx: '', sfx: '', prop: '', book: '',
      start: Math.max(0, c.start - 0.3), duration: c.end - c.start + 0.6,
      voice_start: c.start, voice_duration: c.end - c.start,
    })),
  };
}
const DURATION = Number(getArg('--duration', String(story.duration)));
// v18: render por pedazos (chunks) para GitHub Actions en paralelo.
// Cada job renderiza solo su rango de frames [start, end) a la misma
// resolucion/fps/calidad; el job final une los pedazos con ffmpeg.
// Sin estas banderas se renderiza la historia completa (v17).
const FRAME_START = Math.max(0, Number(getArg('--frame-start', '0')));
const FRAME_END_ARG = getArg('--frame-end', null);
const OUT = resolve(process.cwd(), getArg('--out', join(here, '../output/threejs-silent.mp4')));
const STILLS_DIR = resolve(process.cwd(), getArg('--stills-dir', join(here, '../output/threejs-stills')));
const W = 720, H = 1280;

function serveStatic() {
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.css': 'text/css' };
  const server = createServer((req, res) => {
    let path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    if (path === '/') path = '/index.html';
    const file = resolve(here, '.' + path);
    if (!file.startsWith(here) || !existsSync(file) || !statSync(file).isFile()) {
      res.writeHead(404); res.end('not found'); return;
    }
    const ext = file.slice(file.lastIndexOf('.'));
    res.writeHead(200, { 'Content-Type': types[ext] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    res.end(readFileSync(file));
  });
  return new Promise((res) => server.listen(0, '127.0.0.1', () => res({ server, port: server.address().port })));
}

async function openPage(browser, port) {
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
  await page.evaluateOnNewDocument((s) => { window.__STORY = s; }, story);
  page.on('console', (m) => { if (m.type() === 'error') console.error('[page]', m.text()); });
  page.on('pageerror', (e) => console.error('[pageerror]', e.message));
  await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: 'load', timeout: 30000 });
  await page.waitForFunction('window.__ready === true', { timeout: 30000 });
  return page;
}

async function launch() {
  const { server, port } = await serveStatic();
  const flagSets = [
    ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'],
    ['--enable-unsafe-swiftshader'],
  ];
  let lastErr;
  for (const flags of flagSets) {
    let browser;
    try {
      browser = await puppeteer.launch({
        headless: true,
        // SwiftShader con poca CPU: una captura puede tardar; el
        // timeout por defecto (180 s) tronaba con 4 workers
        protocolTimeout: 600000,
        args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu-sandbox',
          `--window-size=${W},${H}`, ...flags],
      });
      const page = await openPage(browser, port);
      const gl = await page.evaluate(() => {
        const c = document.createElement('canvas');
        const ctx = c.getContext('webgl2') || c.getContext('webgl');
        if (!ctx) return null;
        const ext = ctx.getExtension('WEBGL_debug_renderer_info');
        return ext ? ctx.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'webgl-ok';
      });
      if (!gl) throw new Error('WebGL no disponible con flags ' + flags.join(' '));
      console.log('Chrome headless OK. WebGL:', gl);
      return { browser, page, server, port };
    } catch (e) {
      if (browser) await browser.close().catch(() => {});
      lastErr = e;
      console.error('Intento fallido:', e.message);
    }
  }
  throw lastErr;
}

async function frameAt(page, t, png = false) {
  await page.evaluate((tt) => window.renderFrame(tt), t);
  let lastErr;
  for (let i = 0; i < 3; i++) {
    try {
      return png
        ? await page.screenshot({ type: 'png' })
        : await page.screenshot({ type: 'jpeg', quality: QUALITY });
    } catch (e) { lastErr = e; }
  }
  throw lastErr;
}

function runFfmpeg(argv) {
  return new Promise((res, rej) => {
    const p = spawn('ffmpeg', argv, { stdio: ['ignore', 'inherit', 'inherit'] });
    p.on('error', rej);
    p.on('close', (code) => code === 0 ? res() : rej(new Error('ffmpeg salió con código ' + code)));
  });
}

async function main() {
  const t0 = Date.now();
  const { browser, page, server, port } = await launch();
  try {
    if (STILLS_ONLY) {
      mkdirSync(STILLS_DIR, { recursive: true });
      const scenes = story.scenes || [];
      for (let i = 0; i < scenes.length; i++) {
        const cfg = scenes[i];
        const t = cfg.start + cfg.duration * 0.55;
        const buf = await frameAt(page, t, true);
        const p = resolve(STILLS_DIR, `still-${String(i + 1).padStart(2, '0')}.png`);
        writeFileSync(p, buf);
        console.log('still', p, `t=${t.toFixed(1)}s`);
      }
      console.log(JSON.stringify({ stills: scenes.length, seconds: +((Date.now() - t0) / 1000).toFixed(1) }));
      return;
    }
    mkdirSync(dirname(OUT), { recursive: true });
    const totalFrames = Math.round(DURATION * FPS);
    const frameStart = Math.min(FRAME_START, totalFrames);
    const frameEnd = FRAME_END_ARG === null
      ? totalFrames
      : Math.max(frameStart, Math.min(totalFrames, Number(FRAME_END_ARG)));
    const chunkFrames = frameEnd - frameStart;
    if (chunkFrames <= 0) throw new Error('rango de frames vacío');
    const framesDir = OUT + '.frames';
    if (!RESUME) rmSync(framesDir, { recursive: true, force: true });
    mkdirSync(framesDir, { recursive: true });
    const pages = [page];
    for (let i = 1; i < WORKERS; i++) pages.push(await openPage(browser, port));
    let done = 0;
    const renderStart = Date.now();
    await Promise.all(pages.map(async (pg, wi) => {
      for (let f = frameStart + wi; f < frameEnd; f += WORKERS) {
        const framePath = join(framesDir, `frame${String(f).padStart(6, '0')}.jpg`);
        if (RESUME && existsSync(framePath) && statSync(framePath).size > 0) {
          done++; continue;
        }
        const buf = await frameAt(pg, f / FPS);
        writeFileSync(framePath, buf);
        done++;
        if (done % 240 === 0 || done === chunkFrames) {
          const el = (Date.now() - renderStart) / 1000;
          console.log(`frame ${done}/${chunkFrames} (global ${frameStart}+)  ${el.toFixed(1)}s  ${(el * 1000 / done).toFixed(0)} ms/frame`);
        }
      }
    }));
    const captureS = (Date.now() - renderStart) / 1000;
    await runFfmpeg([
      '-y', '-loglevel', 'error', '-framerate', String(FPS),
      '-start_number', String(frameStart),
      '-i', join(framesDir, 'frame%06d.jpg'),
      '-frames:v', String(chunkFrames),
      '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20',
      '-preset', 'fast', '-movflags', '+faststart', OUT,
    ]);
    rmSync(framesDir, { recursive: true, force: true });
    const totalS = (Date.now() - renderStart) / 1000;
    console.log(JSON.stringify({
      out: OUT, duration: DURATION, fps: FPS, frames: chunkFrames,
      frameStart, frameEnd, totalFrames, workers: WORKERS,
      captureSeconds: +captureS.toFixed(1), renderSeconds: +totalS.toFixed(1),
      msPerFrame: +(totalS * 1000 / chunkFrames).toFixed(1),
    }, null, 2));
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
