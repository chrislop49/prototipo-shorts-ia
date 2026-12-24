// La fuente de la plaza — escena Three.js v16 (prueba vs motor casero de cajas).
// Todo es determinista: window.renderFrame(t) dibuja el instante t (segundos)
// sin depender del reloj real, para capturar frame a frame con Puppeteer.
import * as THREE from 'three';

export const DURATION = 28.8;
const FALLBACK_CUES = [
  { start: 0.3, end: 4.7, speaker: 'fuente', text: 'Soy la fuente de la plaza. Guardo todos los deseos del pueblo.', keyword: 'deseos' },
  { start: 5.1, end: 9.5, speaker: 'fuente', text: 'La regla: tiras una moneda y me cuentas tu deseo en secreto.', keyword: 'secreto' },
  { start: 9.9, end: 14.3, speaker: 'tomas', text: 'Fuente... quiero caminar con ella sin que me tiemblen las manos.', keyword: 'caminar' },
  { start: 14.7, end: 19.1, speaker: 'alcalde', text: '¡Pido lo mismo de siempre! ¡Que el reloj nunca se atrase!', keyword: 'reloj' },
  { start: 19.5, end: 23.9, speaker: 'luna', text: '¡El mío también eras tú! ¡Mira, la fuente está despertando!', keyword: 'despertando' },
  { start: 24.3, end: 28.5, speaker: 'fuente', text: 'Ahora vienen juntos a las cinco. ¿Qué deseo me contarías?', keyword: 'deseo' },
];
const CUES = (window.__CUES && window.__CUES.cues) || FALLBACK_CUES;
const SPEAKER_LABEL = { fuente: 'La fuente', tomas: 'Tomás', luna: 'Luna', alcalde: 'El alcalde', abuela: 'La abuela' };
const SPEAKER_COLOR = { fuente: '#7fe3ff', tomas: '#ffd94d', luna: '#ff9ed2', alcalde: '#ffb26b', abuela: '#b8f0a0' };

// ---------- utilidades ----------
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const smooth = (x) => { x = clamp01(x); return x * x * (3 - 2 * x); };
const lerp = (a, b, k) => a + (b - a) * k;
// RNG con semilla: la escena se ve igual en cada render.
let seed = 1234567;
const rand = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

function canvasTexture(w, h, draw, repeat) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  if (repeat) { tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(repeat[0], repeat[1]); }
  tex.anisotropy = 4;
  return tex;
}
const mat = (color, opts = {}) => {
  const { roughness, metalness, ...rest } = opts; // Lambert no usa roughness/metalness
  return new THREE.MeshLambertMaterial({ color, ...rest });
};
function mesh(geo, material, x = 0, y = 0, z = 0, shadow = true) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z);
  if (shadow) { m.castShadow = true; m.receiveShadow = true; }
  return m;
}
const box = (w, h, d, material, x, y, z) => mesh(new THREE.BoxGeometry(w, h, d), material, x, y, z);
const cyl = (rt, rb, h, material, x, y, z, seg = 20) => mesh(new THREE.CylinderGeometry(rt, rb, h, seg), material, x, y, z);
const sph = (r, material, x, y, z, seg = 20) => mesh(new THREE.SphereGeometry(r, seg, Math.max(10, seg * 0.7 | 0)), material, x, y, z);

// ---------- renderer / escena / luz ----------
const renderer = new THREE.WebGLRenderer({ antialias: false });
renderer.setSize(720, 1280);
renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
document.getElementById('app').appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0xbfe3f2, 42, 95);
const camera = new THREE.PerspectiveCamera(55, 720 / 1280, 0.1, 200);

scene.add(new THREE.HemisphereLight(0xcfeaff, 0x8a9a6a, 0.95));
const sun = new THREE.DirectionalLight(0xfff2d8, 2.4);
sun.position.set(14, 22, 10);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
sun.shadow.camera.left = -24; sun.shadow.camera.right = 24;
sun.shadow.camera.top = 24; sun.shadow.camera.bottom = -24;
sun.shadow.camera.near = 2; sun.shadow.camera.far = 60;
sun.shadow.bias = -0.0004;
scene.add(sun);
const fill = new THREE.DirectionalLight(0xbfe0ff, 0.35);
fill.position.set(-10, 8, -6); scene.add(fill);

// Cielo con gradiente (esfera interior con shader simple)
const sky = new THREE.Mesh(
  new THREE.SphereGeometry(90, 24, 16),
  new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: new THREE.Color(0x3d9be9) }, mid: { value: new THREE.Color(0x9fd8f5) }, bot: { value: new THREE.Color(0xeaf7ff) } },
    vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `varying vec3 vP; uniform vec3 top; uniform vec3 mid; uniform vec3 bot;
      void main(){ float h = normalize(vP).y;
        vec3 c = h > 0.18 ? mix(mid, top, smoothstep(0.18, 0.75, h)) : mix(bot, mid, smoothstep(-0.08, 0.18, h));
        gl_FragColor = vec4(c, 1.0); }`,
  }));
scene.add(sky);

// Nubes de esferas aplastadas
const clouds = [];
const cloudMat = mat(0xffffff, { roughness: 1, flatShading: true });
for (let i = 0; i < 7; i++) {
  const g = new THREE.Group();
  const n = 3 + (rand() * 3 | 0);
  for (let j = 0; j < n; j++) {
    const s = sph(1 + rand() * 1.3, cloudMat, j * 1.5 - n * 0.7, rand() * 0.5, rand() * 0.8, 12);
    s.scale.y = 0.55; s.castShadow = false; g.add(s);
  }
  g.position.set(-34 + rand() * 68, 17 + rand() * 9, -38 + rand() * 22);
  scene.add(g); clouds.push(g);
}

// ---------- suelo: pasto + adoquín procedural ----------
const grassTex = canvasTexture(256, 256, (ctx, w, h) => {
  ctx.fillStyle = '#69b455'; ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < 2600; i++) {
    ctx.fillStyle = ['#5da34a', '#78c262', '#63ac4e'][i % 3];
    ctx.fillRect(rand() * w, rand() * h, 3, 6);
  }
}, [18, 18]);
const grass = mesh(new THREE.CircleGeometry(60, 40), mat(0xffffff, { map: grassTex }), 0, -0.02, 0, false);
grass.rotation.x = -Math.PI / 2; grass.receiveShadow = true; scene.add(grass);

const cobbleTex = canvasTexture(512, 512, (ctx, w, h) => {
  ctx.fillStyle = '#8d8578'; ctx.fillRect(0, 0, w, h);
  const cell = 64;
  for (let y = 0; y < h / cell; y++) for (let x = 0; x < w / cell; x++) {
    const tones = ['#cbb99b', '#bfab8b', '#d6c4a4', '#c4b294', '#b7a37f'];
    ctx.fillStyle = tones[(rand() * tones.length) | 0];
    const jx = (rand() - 0.5) * 6, jy = (rand() - 0.5) * 6;
    ctx.beginPath();
    ctx.ellipse(x * cell + cell / 2 + jx, y * cell + cell / 2 + jy, cell * 0.44, cell * 0.38, rand() * 0.6 - 0.3, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.beginPath();
    ctx.ellipse(x * cell + cell / 2 + jx - 6, y * cell + cell / 2 + jy - 7, cell * 0.26, cell * 0.16, -0.4, 0, Math.PI * 2);
    ctx.fill();
  }
}, [7, 7]);
const plaza = mesh(new THREE.CircleGeometry(15.5, 48), mat(0xffffff, { map: cobbleTex, roughness: 0.95 }), 0, 0, 0, false);
plaza.rotation.x = -Math.PI / 2; plaza.receiveShadow = true; scene.add(plaza);
// Anillo decorativo alrededor de la fuente
const ring = mesh(new THREE.RingGeometry(4.1, 4.55, 48), mat(0xb5563c, { roughness: 0.9 }), 0, 0.012, 0, false);
ring.rotation.x = -Math.PI / 2; ring.receiveShadow = true; scene.add(ring);
const ring2 = mesh(new THREE.RingGeometry(8.6, 8.85, 48), mat(0x7d9bb3, { roughness: 0.9 }), 0, 0.012, 0, false);
ring2.rotation.x = -Math.PI / 2; ring2.receiveShadow = true; scene.add(ring2);

// ---------- LA FUENTE (personaje central) ----------
const fountain = new THREE.Group(); scene.add(fountain);
const stone = mat(0xd9e2e6, { roughness: 0.7 });
const stoneDark = mat(0xaebfc6, { roughness: 0.8 });
const teal = mat(0x2e8b9a, { roughness: 0.55 });

// Pila: pared cilíndrica hueca (anillo extruido con dos cilindros + borde torus)
const basinWall = mesh(new THREE.CylinderGeometry(3.35, 3.55, 0.95, 36, 1, true),
  mat(0xd9e2e6, { roughness: 0.7, side: THREE.DoubleSide }), 0, 0.48, 0);
fountain.add(basinWall);
const basinFloor = mesh(new THREE.CircleGeometry(3.4, 36), mat(0x1d6e82, { roughness: 0.6 }), 0, 0.55, 0, false);
basinFloor.rotation.x = -Math.PI / 2; fountain.add(basinFloor);
const basinRim = mesh(new THREE.TorusGeometry(3.32, 0.22, 12, 40), stoneDark, 0, 0.98, 0);
basinRim.rotation.x = Math.PI / 2; fountain.add(basinRim);
const basinBase = cyl(3.8, 4.0, 0.28, stoneDark, 0, 0.14, 0, 36); fountain.add(basinBase);
// Azulejos de colores en la pared de la pila
for (let i = 0; i < 24; i++) {
  const a = (i / 24) * Math.PI * 2;
  const tile = box(0.62, 0.5, 0.08, mat([0x2e8b9a, 0xf2b134, 0xe4572e, 0x4a7fc9][i % 4], { roughness: 0.4 }),
    Math.sin(a) * 3.42, 0.52, Math.cos(a) * 3.42);
  tile.rotation.y = a; fountain.add(tile);
}

// Agua de la pila: shader con ondas
const waterUniforms = { uTime: { value: 0 } };
const water = new THREE.Mesh(
  new THREE.CircleGeometry(3.12, 44),
  new THREE.ShaderMaterial({
    transparent: true, uniforms: waterUniforms,
    vertexShader: `uniform float uTime; varying vec2 vUv; varying float vWave;
      void main(){ vUv = uv; vec3 p = position;
        float d = length(uv - 0.5) * 2.0;
        vWave = sin(d * 22.0 - uTime * 3.2) * 0.5 + sin(uv.x * 30.0 + uTime * 2.0) * 0.25;
        p.z += vWave * 0.035 * (1.0 - d * 0.6);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0); }`,
    fragmentShader: `uniform float uTime; varying vec2 vUv; varying float vWave;
      void main(){ float d = length(vUv - 0.5) * 2.0;
        vec3 deep = vec3(0.05, 0.45, 0.62); vec3 lite = vec3(0.35, 0.85, 0.95);
        vec3 c = mix(lite, deep, d * 0.75);
        float sparkle = smoothstep(0.72, 0.98, sin(vUv.x * 90.0 + uTime * 3.0) * sin(vUv.y * 80.0 - uTime * 2.4));
        c += sparkle * 0.35 + max(vWave, 0.0) * 0.12;
        gl_FragColor = vec4(c, 0.88); }`,
  }));
water.rotation.x = -Math.PI / 2; water.position.y = 0.82; water.receiveShadow = true;
fountain.add(water);

// Monedas doradas en el fondo de la pila
const coinMat = mat(0xffc93c, { roughness: 0.25, metalness: 0.75, emissive: 0x664d00 });
for (let i = 0; i < 26; i++) {
  const a = rand() * Math.PI * 2, r = 0.9 + rand() * 1.9;
  const coin = cyl(0.11, 0.11, 0.03, coinMat, Math.sin(a) * r, 0.72 + rand() * 0.05, Math.cos(a) * r, 14);
  coin.rotation.set(rand() * 0.5 - 0.25, rand() * 3, rand() * 0.5 - 0.25);
  fountain.add(coin);
}

// Peces nadando en círculo
const fishes = [];
for (let i = 0; i < 6; i++) {
  const f = new THREE.Group();
  const bodyMat = mat([0xff8c42, 0xffd23f, 0xff6b9d][i % 3], { roughness: 0.4 });
  const body = sph(0.17, bodyMat, 0, 0, 0, 14); body.scale.set(1.5, 0.75, 0.6); f.add(body);
  const tail = mesh(new THREE.ConeGeometry(0.14, 0.26, 4), bodyMat, -0.34, 0, 0);
  tail.rotation.z = Math.PI / 2; tail.scale.z = 0.25; f.add(tail);
  f.userData = { r: 1.5 + rand() * 1.2, speed: 0.5 + rand() * 0.45, phase: rand() * Math.PI * 2, tail };
  fountain.add(f); fishes.push(f);
}

// Cuerpo personaje: pedestal, panza, cabeza, sombrero rojo, lentes grandes
const fBody = new THREE.Group(); fountain.add(fBody);
fBody.add(cyl(0.85, 1.15, 0.8, stoneDark, 0, 1.05, 0, 24));
const belly = sph(0.95, teal, 0, 2.05, 0, 26); belly.scale.set(1, 1.08, 0.92); fBody.add(belly);
const belt = mesh(new THREE.TorusGeometry(0.88, 0.09, 10, 30), mat(0xffd94d), 0, 1.62, 0);
belt.rotation.x = Math.PI / 2; belt.scale.set(1, 0.94, 1); fBody.add(belt);
const fHead = new THREE.Group(); fHead.position.set(0, 3.35, 0); fBody.add(fHead);
fHead.add(sph(0.82, mat(0xf2e3c9, { roughness: 0.6 }), 0, 0, 0, 28));
// mejillas
for (const s of [-1, 1]) {
  const cheek = sph(0.17, mat(0xffa8a8, { roughness: 0.7 }), s * 0.52, -0.18, 0.62, 14);
  cheek.scale.set(1, 0.7, 0.45); fHead.add(cheek);
}
// ojos + lentes grandes
const eyeMat = mat(0x1c2430, { roughness: 0.3 });
const glassMat = mat(0xe4572e, { roughness: 0.35 });
for (const s of [-1, 1]) {
  fHead.add(sph(0.1, eyeMat, s * 0.3, 0.14, 0.74, 14));
  fHead.add(sph(0.035, mat(0xffffff), s * 0.26, 0.2, 0.82, 8));
  const lens = mesh(new THREE.TorusGeometry(0.27, 0.045, 10, 28), glassMat, s * 0.3, 0.14, 0.76);
  fHead.add(lens);
  const glass = mesh(new THREE.CircleGeometry(0.25, 24),
    new THREE.MeshLambertMaterial({ color: 0xbfeaff, transparent: true, opacity: 0.22 }), s * 0.3, 0.14, 0.75, false);
  fHead.add(glass);
}
fHead.add(box(0.24, 0.06, 0.06, glassMat, 0, 0.2, 0.78));
// nariz y boca (la boca se mueve al hablar)
fHead.add(sph(0.11, mat(0xe8b98a), 0, -0.08, 0.8, 12));
const fMouth = mesh(new THREE.TorusGeometry(0.2, 0.05, 8, 20, Math.PI), mat(0x8a3b2e), 0, -0.3, 0.72);
fMouth.rotation.z = Math.PI; fHead.add(fMouth);
// sombrero rojo con chorro en la punta
const hatMat = mat(0xd92b2b, { roughness: 0.55 });
const brim = cyl(0.95, 1.0, 0.12, hatMat, 0, 0.58, 0, 28); fHead.add(brim);
const hatTop = mesh(new THREE.ConeGeometry(0.62, 0.95, 26), hatMat, 0, 1.08, 0); fHead.add(hatTop);
fHead.add(cyl(0.64, 0.66, 0.16, mat(0xffd94d), 0, 0.68, 0, 26));
fHead.add(sph(0.14, mat(0xffd94d, { emissive: 0x553f00 }), 0, 1.58, 0, 12));
// brazos articulados de la fuente
function fountainArm(side) {
  const shoulder = new THREE.Group(); shoulder.position.set(side * 0.88, 2.5, 0);
  const upper = cyl(0.17, 0.15, 0.95, teal, side * 0.32, -0.3, 0, 14);
  upper.rotation.z = side * 0.9; shoulder.add(upper);
  const hand = sph(0.21, mat(0xf2e3c9), side * 0.78, -0.62, 0, 14); shoulder.add(hand);
  fBody.add(shoulder); return shoulder;
}
const fArmL = fountainArm(-1), fArmR = fountainArm(1);

// Chorros de agua: partículas en arcos parabólicos desde el sombrero y las manos
const JET_COUNT = 900;
const jetGeo = new THREE.BufferGeometry();
const jetPos = new Float32Array(JET_COUNT * 3);
jetGeo.setAttribute('position', new THREE.BufferAttribute(jetPos, 3));
const jets = new THREE.Points(jetGeo, new THREE.PointsMaterial({
  color: 0x7fd4f7, size: 0.085, transparent: true, opacity: 0.75, depthWrite: false,
}));
jets.frustumCulled = false; fountain.add(jets);
const jetSeeds = [];
for (let i = 0; i < JET_COUNT; i++) {
  const kind = i % 3; // 0 sombrero, 1 mano izq, 2 mano der
  jetSeeds.push({ kind, angle: rand() * Math.PI * 2, phase: rand(), spread: 0.85 + rand() * 0.3 });
}
function updateJets(t) {
  for (let i = 0; i < JET_COUNT; i++) {
    const s = jetSeeds[i];
    const p = (t * 0.55 + s.phase) % 1; // progreso del arco
    let ox, oy, oz, vx, vy, vz;
    if (s.kind === 0) { // desde la punta del sombrero, cae a la pila
      ox = 0; oy = 5.05; oz = 0;
      const reach = 1.5 * s.spread;
      vx = Math.sin(s.angle) * reach; vz = Math.cos(s.angle) * reach; vy = 1.15;
    } else { // desde las manos
      const side = s.kind === 1 ? -1 : 1;
      ox = side * 1.66; oy = 1.95; oz = 0;
      vx = side * (0.72 * s.spread) + Math.sin(s.angle) * 0.2;
      vz = Math.cos(s.angle) * 0.45; vy = 1.55;
    }
    const T = 1.55; // duración del vuelo (s) escalada por p
    const tt = p * T;
    jetPos[i * 3] = ox + vx * tt;
    jetPos[i * 3 + 1] = oy + vy * tt - 2.6 * tt * tt;
    jetPos[i * 3 + 2] = oz + vz * tt;
  }
  jetGeo.attributes.position.needsUpdate = true;
}

// ---------- torre del reloj ----------
const clockHands = {};
function clockTower(x, z, rotY) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotY;
  const wall = mat(0xf3e2c2); const trim = mat(0xb5563c);
  g.add(box(3.2, 10.5, 3.2, wall, 0, 5.25, 0));
  g.add(box(3.7, 0.5, 3.7, trim, 0, 10.7, 0));
  g.add(box(3.7, 0.7, 3.7, trim, 0, 0.35, 0));
  for (let i = 0; i < 4; i++) g.add(box(3.45, 0.28, 3.45, mat(0xe3cda3), 0, 2.2 + i * 2.1, 0));
  // puerta y ventanitas
  g.add(box(1.1, 2.0, 0.12, mat(0x6b4226), 0, 1.0, 1.62));
  for (const wy of [3.6, 5.7]) {
    g.add(box(0.7, 1.1, 0.1, mat(0x33475e, { roughness: 0.25 }), 0, wy, 1.62));
    g.add(box(0.86, 0.14, 0.14, trim, 0, wy + 0.62, 1.62));
  }
  // carátula del reloj (canvas)
  const faceTex = canvasTexture(256, 256, (ctx, w, h) => {
    ctx.fillStyle = '#fff8e7'; ctx.beginPath(); ctx.arc(128, 128, 124, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#8a5a2b'; ctx.lineWidth = 10; ctx.stroke();
    ctx.fillStyle = '#33475e';
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      ctx.save(); ctx.translate(128 + Math.sin(a) * 100, 128 - Math.cos(a) * 100); ctx.rotate(a);
      ctx.fillRect(-5, -14, 10, 28); ctx.restore();
    }
  });
  const face = mesh(new THREE.CircleGeometry(1.25, 36), mat(0xffffff, { map: faceTex, roughness: 0.4 }), 0, 8.9, 1.63, false);
  g.add(face);
  const rim = mesh(new THREE.TorusGeometry(1.27, 0.09, 10, 36), trim, 0, 8.9, 1.63); g.add(rim);
  const hourHand = new THREE.Group(); hourHand.position.set(0, 8.9, 1.7);
  hourHand.add(box(0.13, 0.68, 0.05, mat(0x22303f), 0, 0.3, 0)); g.add(hourHand);
  const minHand = new THREE.Group(); minHand.position.set(0, 8.9, 1.74);
  minHand.add(box(0.09, 1.02, 0.05, mat(0x22303f), 0, 0.46, 0)); g.add(minHand);
  g.add(sph(0.13, mat(0xe4572e), 0, 8.9, 1.78, 12));
  clockHands.hour = hourHand; clockHands.min = minHand;
  // techo piramidal + veleta
  const roof = mesh(new THREE.ConeGeometry(2.75, 2.6, 4), mat(0x3e7d6b, { flatShading: true }), 0, 12.25, 0);
  roof.rotation.y = Math.PI / 4; g.add(roof);
  g.add(cyl(0.04, 0.04, 1.1, mat(0x8a5a2b), 0, 13.9, 0, 8));
  g.add(sph(0.17, mat(0xffc93c, { metalness: 0.6, roughness: 0.3 }), 0, 14.5, 0, 12));
  scene.add(g); return g;
}
clockTower(-9.5, -10.5, 0.5);

// ---------- casas de colores ----------
function house(x, z, rotY, wallColor, roofColor, w = 4.6, h = 3.6) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotY;
  g.add(box(w, h, 3.6, mat(wallColor), 0, h / 2, 0));
  // techo piramidal aplastado
  const roof2 = mesh(new THREE.ConeGeometry(w * 0.78, 1.9, 4), mat(roofColor, { flatShading: true }), 0, h + 0.95, 0);
  roof2.rotation.y = Math.PI / 4; roof2.scale.set(1, 1, 0.78); g.add(roof2);
  // puerta + ventanas con marco y macetas
  g.add(box(0.95, 1.9, 0.12, mat(0x6b4226), -w * 0.26, 0.95, 1.83));
  g.add(sph(0.06, mat(0xffc93c, { metalness: 0.7, roughness: 0.3 }), -w * 0.26 + 0.32, 0.95, 1.92, 8));
  for (const [wx, wy] of [[w * 0.24, 1.55], [-w * 0.26, h - 0.85], [w * 0.24, h - 0.85]]) {
    g.add(box(0.95, 1.05, 0.1, mat(0xffffff), wx, wy, 1.82));
    g.add(box(0.78, 0.88, 0.12, mat(0x9fd8f5, { roughness: 0.15, metalness: 0.1 }), wx, wy, 1.84));
    g.add(box(0.07, 0.88, 0.13, mat(0xffffff), wx, wy, 1.85));
    g.add(box(1.05, 0.16, 0.3, mat(0xb5563c), wx, wy - 0.62, 1.9));
    for (let f = -1; f <= 1; f++) g.add(sph(0.11, mat([0xff6b9d, 0xffd23f, 0xff8c42][f + 1]), wx + f * 0.3, wy - 0.45, 1.95, 8));
  }
  scene.add(g); return g;
}
house(-4.5, -14.5, 0.12, 0xffd9a0, 0xc75146);
house(1.5, -15, -0.05, 0xa8d8ea, 0x3e7d6b, 5.2, 4.1);
house(7.5, -14.2, -0.22, 0xffb8c6, 0x8e5ea2);
house(13, -10.5, -0.65, 0xc8e6a0, 0xc75146);
house(-14.5, -4, 1.25, 0xffe29a, 0x4a7fc9);
house(14.8, -3, -1.3, 0xffc4a3, 0x3e7d6b);
house(-14.8, 3.5, 1.45, 0xd5c6f5, 0xc75146, 4.2, 3.3);
house(15, 4.5, -1.5, 0xa0e6d8, 0x8e5ea2, 4.2, 3.3);

// ---------- puestos de mercado con toldo a rayas ----------
function stall(x, z, rotY, stripeA, stripeB, signText) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotY;
  const wood = mat(0x9a6a42);
  g.add(box(3.0, 0.16, 1.5, wood, 0, 1.05, 0));
  g.add(box(3.0, 0.85, 0.14, mat(0x7d5433), 0, 0.55, 0.68));
  for (const [px, pz] of [[-1.4, 0.65], [1.4, 0.65], [-1.4, -0.65], [1.4, -0.65]])
    g.add(cyl(0.06, 0.06, 2.6, wood, px, 1.3, pz, 8));
  const awningTex = canvasTexture(256, 128, (ctx, w, h) => {
    for (let i = 0; i < 8; i++) { ctx.fillStyle = i % 2 ? stripeA : stripeB; ctx.fillRect(i * w / 8, 0, w / 8, h); }
  }, [1, 1]);
  const awning = box(3.5, 0.09, 2.2, mat(0xffffff, { map: awningTex, roughness: 0.8 }), 0, 2.68, 0.1);
  awning.rotation.x = 0.24; g.add(awning);
  // fleco del toldo
  for (let i = 0; i < 9; i++) {
    const flap = box(0.36, 0.3, 0.05, mat(i % 2 ? stripeA : stripeB), -1.55 + i * 0.39, 2.42, 1.18);
    g.add(flap);
  }
  // cajas con fruta / pan
  const goods = [0xff8c42, 0xe63946, 0xffd23f, 0x7bc950];
  for (let cxi = 0; cxi < 3; cxi++) {
    g.add(box(0.85, 0.32, 0.85, mat(0xb08954), -1 + cxi, 1.3, 0.15));
    for (let i = 0; i < 7; i++)
      g.add(sph(0.15, mat(goods[(cxi + i) % 4], { roughness: 0.45 }),
        -1 + cxi + (rand() - 0.5) * 0.5, 1.52 + (i > 4 ? 0.2 : 0), 0.15 + (rand() - 0.5) * 0.45, 12));
  }
  const signTex = canvasTexture(256, 80, (ctx, w, h) => {
    ctx.fillStyle = '#fff3d6'; ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = '#8a5a2b'; ctx.lineWidth = 8; ctx.strokeRect(4, 4, w - 8, h - 8);
    ctx.fillStyle = '#7d3b1e'; ctx.font = 'bold 44px sans-serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(signText, w / 2, h / 2 + 2);
  });
  g.add(box(1.7, 0.52, 0.07, mat(0xffffff, { map: signTex }), 0, 0.62, 0.78));
  scene.add(g); return g;
}
stall(-7.6, 5.2, 0.55, '#e63946', '#ffffff', 'FRUTA');
stall(7.6, 5.2, -0.55, '#2a9d8f', '#ffffff', 'PAN');
stall(10.5, -6.5, -1.05, '#f2b134', '#ffffff', 'FLORES');

// ---------- árboles y farolas ----------
const treeTops = [];
function tree(x, z, s = 1) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.scale.setScalar(s);
  g.add(cyl(0.22, 0.34, 1.9, mat(0x7d5433), 0, 0.95, 0, 10));
  const top = new THREE.Group(); top.position.y = 1.9; g.add(top);
  const greens = [0x4e9b47, 0x5cab52, 0x3f8a3c];
  for (let i = 0; i < 5; i++) {
    const b = sph(1.05 - i * 0.1, mat(greens[i % 3], { flatShading: true }),
      (rand() - 0.5) * 1.3, 0.7 + i * 0.42, (rand() - 0.5) * 1.3, 10);
    top.add(b);
  }
  for (let i = 0; i < 6; i++) // frutitas
    top.add(sph(0.1, mat(0xff8c42), (rand() - 0.5) * 2.0, 0.6 + rand() * 1.6, 0.75 + rand() * 0.4, 8));
  g.add(cyl(0.85, 0.95, 0.3, mat(0xaebfc6), 0, 0.15, 0, 18));
  scene.add(g); treeTops.push(top); return g;
}
tree(-6.8, -6.8, 1.15); tree(6.8, -7.2, 1.0); tree(-11.5, 1.5, 1.25);
tree(11.8, 1.0, 1.1); tree(-9.5, 8.5, 0.95); tree(9.8, 8.8, 1.0); tree(0.5, -11.5, 0.85);

function lamp(x, z) {
  const g = new THREE.Group(); g.position.set(x, 0, z);
  const iron = mat(0x2f3e4e, { roughness: 0.5, metalness: 0.4 });
  g.add(cyl(0.3, 0.4, 0.35, iron, 0, 0.18, 0, 12));
  g.add(cyl(0.07, 0.09, 3.1, iron, 0, 1.8, 0, 10));
  g.add(sph(0.3, mat(0xfff3c4, { emissive: 0xffd97a, emissiveIntensity: 0.55, roughness: 0.3 }), 0, 3.6, 0, 16));
  g.add(mesh(new THREE.ConeGeometry(0.45, 0.4, 12), iron, 0, 3.98, 0));
  scene.add(g); return g;
}
const lampPos = [[-6, 6], [6, 6], [-6, -6], [6, -6]];
lampPos.forEach(([x, z]) => lamp(x, z));

// Banderines de colores entre farolas (curva catenaria simple)
function bunting(a, b) {
  const cols = [0xe63946, 0xffd23f, 0x2a9d8f, 0x4a7fc9, 0xff8c42, 0xff6b9d];
  const A = new THREE.Vector3(a[0], 3.85, a[1]), B = new THREE.Vector3(b[0], 3.85, b[1]);
  const pts = [];
  for (let i = 0; i <= 24; i++) {
    const k = i / 24, p = A.clone().lerp(B, k);
    p.y -= Math.sin(k * Math.PI) * 0.85; pts.push(p);
  }
  const line = new THREE.Line(
    new THREE.BufferGeometry().setFromPoints(pts),
    new THREE.LineBasicMaterial({ color: 0x5a4632 }));
  scene.add(line);
  for (let i = 1; i < 12; i++) {
    const k = i / 12, p = A.clone().lerp(B, k);
    p.y -= Math.sin(k * Math.PI) * 0.85;
    const shape = new THREE.Shape([new THREE.Vector2(-0.19, 0), new THREE.Vector2(0.19, 0), new THREE.Vector2(0, -0.42)]);
    const flag = mesh(new THREE.ShapeGeometry(shape),
      mat(cols[i % cols.length], { side: THREE.DoubleSide, roughness: 0.8 }), p.x, p.y, p.z, false);
    flag.rotation.y = Math.atan2(B.x - A.x, B.z - A.z) + Math.PI / 2;
    scene.add(flag);
  }
}
bunting([-6, -6], [6, -6]);
bunting([-6, 6], [-6, -6]);
bunting([6, 6], [6, -6]);

// ---------- personajes bloque con accesorios ----------
function character(opts) {
  const { skin = 0xf2c79b, shirt, pants, hair, scale = 1 } = opts;
  const g = new THREE.Group(); g.scale.setScalar(scale);
  const parts = { group: g };
  // piernas con pivote en la cadera
  for (const s of [-1, 1]) {
    const hip = new THREE.Group(); hip.position.set(s * 0.17, 0.78, 0); g.add(hip);
    hip.add(box(0.26, 0.72, 0.3, mat(pants), 0, -0.34, 0));
    hip.add(box(0.28, 0.14, 0.42, mat(0x3a3a44), 0, -0.72, 0.06));
    parts[s < 0 ? 'legL' : 'legR'] = hip;
  }
  // torso
  const torso = box(0.78, 0.85, 0.46, mat(shirt), 0, 1.22, 0); g.add(torso);
  parts.torso = torso;
  // brazos con pivote en el hombro
  for (const s of [-1, 1]) {
    const sh = new THREE.Group(); sh.position.set(s * 0.5, 1.56, 0); g.add(sh);
    sh.add(box(0.24, 0.68, 0.28, mat(shirt), 0, -0.3, 0));
    sh.add(box(0.22, 0.2, 0.24, mat(skin), 0, -0.72, 0));
    sh.rotation.z = s * 0.1;
    parts[s < 0 ? 'armL' : 'armR'] = sh;
  }
  // cabeza bloque con cara
  const head = new THREE.Group(); head.position.y = 2.02; g.add(head); parts.head = head;
  head.add(box(0.72, 0.68, 0.66, mat(skin), 0, 0.3, 0));
  for (const s of [-1, 1]) {
    head.add(box(0.11, 0.15, 0.05, mat(0x1c2430), s * 0.17, 0.38, 0.34));
    head.add(box(0.16, 0.09, 0.04, mat(0xffa8a8), s * 0.27, 0.18, 0.34));
  }
  const mouth = box(0.22, 0.06, 0.05, mat(0x8a3b2e), 0, 0.13, 0.34); head.add(mouth);
  parts.mouth = mouth;
  if (hair) head.add(box(0.78, 0.22, 0.72, mat(hair), 0, 0.68, -0.02));
  scene.add(g);
  return parts;
}

// Tomás: niño con gorra
const tomas = character({ shirt: 0x2a9d8f, pants: 0x33526e, hair: 0x4a2f1d, scale: 0.86 });
tomas.head.add(cyl(0.46, 0.48, 0.16, mat(0xe63946), 0, 0.8, 0, 18));
tomas.head.add(box(0.55, 0.07, 0.4, mat(0xe63946), 0, 0.74, 0.5));
// Luna: niña con vestido, pelo largo y moño
const luna = character({ shirt: 0xff6b9d, pants: 0xff6b9d, hair: 0x2b1c12, scale: 0.84 });
const dress = mesh(new THREE.ConeGeometry(0.62, 0.95, 18), mat(0xff6b9d), 0, 1.05, 0); luna.group.add(dress);
luna.head.add(box(0.8, 0.85, 0.24, mat(0x2b1c12), 0, 0.28, -0.36));
for (const s of [-1, 1]) luna.head.add(sph(0.14, mat(0xffd23f), s * 0.18, 0.86, 0.1, 10));
// Abuela: chongo gris, bufanda, lentes, bastón
const abuela = character({ shirt: 0x8e5ea2, pants: 0x5b4a68, hair: 0xd8d8d8, scale: 0.8 });
abuela.head.add(sph(0.24, mat(0xd8d8d8), 0, 0.88, -0.18, 14));
const scarf = mesh(new THREE.TorusGeometry(0.34, 0.13, 10, 22), mat(0xe63946), 0, 1.72, 0);
scarf.rotation.x = Math.PI / 2; abuela.group.add(scarf);
abuela.group.add(box(0.24, 0.55, 0.08, mat(0xe63946), 0.22, 1.35, 0.27));
for (const s of [-1, 1]) {
  const lens = mesh(new THREE.TorusGeometry(0.14, 0.025, 8, 20), mat(0x8a5a2b), s * 0.17, 0.38, 0.37);
  abuela.head.add(lens);
}
const cane = cyl(0.035, 0.035, 1.15, mat(0x8a5a2b), 0.62, 0.58, 0.18, 8);
cane.rotation.z = 0.14; abuela.group.add(cane);
// Alcalde: traje, banda tricolor, bigote, sombrero
const alcalde = character({ shirt: 0x2f3e5e, pants: 0x232c3d, hair: 0x222222, scale: 0.98 });
const sash = box(0.2, 1.05, 0.05, mat(0x1e9e57), 0, 1.24, 0.26); sash.rotation.z = 0.65; alcalde.group.add(sash);
const sash2 = box(0.2, 1.05, 0.045, mat(0xd92b2b), 0.13, 1.24, 0.255); sash2.rotation.z = 0.65; alcalde.group.add(sash2);
alcalde.head.add(box(0.42, 0.11, 0.08, mat(0x222222), 0, 0.22, 0.35));
alcalde.head.add(cyl(0.44, 0.46, 0.1, mat(0x22252e), 0, 0.78, 0, 18));
alcalde.head.add(cyl(0.32, 0.34, 0.34, mat(0x22252e), 0, 0.98, 0, 18));
// Panadero: gorro blanco y delantal
const panadero = character({ shirt: 0xf5f0e6, pants: 0x7d5433, hair: 0x3a2a1a, scale: 0.94 });
panadero.group.add(box(0.62, 0.8, 0.06, mat(0xffffff), 0, 1.12, 0.26));
panadero.head.add(cyl(0.38, 0.4, 0.3, mat(0xffffff), 0, 0.86, 0, 16));
panadero.head.add(sph(0.34, mat(0xffffff), 0, 1.08, 0, 14));

const cast = { tomas, luna, abuela, alcalde, panadero };
// Posiciones "de plaza" (mirando a la fuente o a cámara) y de saludo final
const homePos = {
  luna:    { x: 5.9, z: 4.4, rotY: -0.65 },
  abuela:  { x: -5.4, z: 5.6, rotY: 0.65 },
  alcalde: { x: -6.7, z: 2.0, rotY: 0.85 },
  panadero:{ x: 7.1, z: -0.6, rotY: -1.1 },
};
const wavePos = {
  alcalde: { x: -1.95, z: 5.8, rotY: 0.18 },
  tomas:   { x: -0.98, z: 6.05, rotY: 0.08 },
  luna:    { x: 0.0, z: 6.15, rotY: 0.0 },
  abuela:  { x: 0.98, z: 6.05, rotY: -0.08 },
  panadero:{ x: 1.95, z: 5.8, rotY: -0.18 },
};

// Tomás camina en círculo alrededor de la fuente (radio 5.6)
function tomasWalk(t) {
  const a = -1.2 + t * 0.34; // en la toma de seguimiento cruza el lado norte, con la fuente de fondo
  return { x: Math.sin(a) * 5.6, z: Math.cos(a) * 5.6, rotY: a + Math.PI / 2, a };
}

function poseIdle(p, t, phase) {
  p.group.position.y = Math.abs(Math.sin(t * 2.1 + phase)) * 0.045;
  p.armL.rotation.x = Math.sin(t * 1.7 + phase) * 0.14;
  p.armR.rotation.x = -Math.sin(t * 1.7 + phase) * 0.14;
  p.legL.rotation.x = 0; p.legR.rotation.x = 0;
  p.head.rotation.y = Math.sin(t * 0.8 + phase) * 0.18;
}
function poseWave(p, t, phase, both = false) {
  p.group.position.y = Math.abs(Math.sin(t * 5.2 + phase)) * 0.09;
  p.armR.rotation.z = -2.55 + Math.sin(t * 9 + phase) * 0.45;
  p.armR.rotation.x = 0;
  if (both) { p.armL.rotation.z = 2.55 - Math.sin(t * 9 + phase + 1) * 0.45; p.armL.rotation.x = 0; }
  else { p.armL.rotation.z = 0.1; p.armL.rotation.x = Math.sin(t * 2 + phase) * 0.12; }
  p.legL.rotation.x = 0; p.legR.rotation.x = 0;
  p.head.rotation.y = Math.sin(t * 2.2 + phase) * 0.12;
}
function poseWalk(p, t) {
  const s = Math.sin(t * 7.2);
  p.group.position.y = Math.abs(Math.cos(t * 7.2)) * 0.07;
  p.legL.rotation.x = s * 0.75; p.legR.rotation.x = -s * 0.75;
  p.armL.rotation.x = -s * 0.65; p.armR.rotation.x = s * 0.65;
  p.armL.rotation.z = 0.1; p.armR.rotation.z = -0.1;
  p.head.rotation.y = Math.sin(t * 1.4) * 0.15;
}
function resetArms(p) { p.armL.rotation.z = 0.1; p.armR.rotation.z = -0.1; }

// ---------- subtítulos (overlay HTML capturado en el frame) ----------
const subsEl = document.getElementById('subs');
const speakerEl = document.getElementById('speaker');
const lineEl = document.getElementById('line');
const titleEl = document.getElementById('title');
let currentCue = -2;
function updateSubs(t) {
  const idx = CUES.findIndex((c) => t >= c.start && t <= c.end);
  if (idx !== currentCue) {
    currentCue = idx;
    if (idx < 0) { subsEl.style.opacity = '0'; }
    else {
      const cue = CUES[idx];
      subsEl.style.opacity = '1';
      speakerEl.textContent = SPEAKER_LABEL[cue.speaker] || cue.speaker;
      speakerEl.style.background = SPEAKER_COLOR[cue.speaker] || '#ffd94d';
      const kw = (cue.keyword || '').toLowerCase();
      lineEl.innerHTML = cue.text.split(' ').map((w) => {
        const clean = w.toLowerCase().replace(/[¡!¿?.,…]/g, '');
        const cls = clean === kw ? 'word kw' : 'word';
        return `<span class="${cls}">${w}</span>`;
      }).join(' ');
    }
  }
  if (idx >= 0) {
    const cue = CUES[idx];
    const prog = clamp01((t - cue.start) / (cue.end - cue.start));
    const words = lineEl.children;
    const onCount = Math.max(1, Math.ceil(prog * words.length));
    for (let i = 0; i < words.length; i++) words[i].classList.toggle('on', i < onCount);
    const pop = smooth((t - cue.start) / 0.22);
    subsEl.style.transform = `scale(${0.92 + 0.08 * pop})`;
  }
  // Título solo al arranque
  const titleIn = smooth(t / 0.5) * (1 - smooth((t - 3.6) / 0.8));
  titleEl.style.opacity = String(titleIn);
  titleEl.style.transform = `translateX(-50%) translateY(${(1 - titleIn) * -18}px)`;
}

// ---------- cámara por tomas ----------
const SHOTS = [
  { start: 0, end: 5.0 },     // cenital
  { start: 5.0, end: 10.5 },  // primer plano fuente
  { start: 10.5, end: 16.0 }, // seguimiento a Tomás
  { start: 16.0, end: 21.5 }, // contrapicado torre/fuente
  { start: 21.5, end: 28.8 }, // general saludando
];
const V = (x, y, z) => new THREE.Vector3(x, y, z);
function shotPose(i, k, t) {
  const e = smooth(k);
  switch (i) {
    case 0: return { pos: V(0, lerp(27, 20, e), lerp(15, 11.5, e)), look: V(0, 0.5, -1.5) };
    case 1: return { pos: V(lerp(4.4, 2.6, e), lerp(3.4, 2.8, e), lerp(9.4, 7.4, e)), look: V(0, 2.55, 0) };
    case 2: {
      const w = tomasWalk(t);
      const back = V(Math.sin(w.a), 0, Math.cos(w.a)); // hacia afuera del círculo
      const side = V(Math.cos(w.a), 0, -Math.sin(w.a));
      const pos = V(w.x, 0, w.z).addScaledVector(back, 4.1).addScaledVector(side, 2.9);
      pos.y = 3.2;
      return { pos, look: V(w.x, 1.35, w.z) };
    }
    case 3: return { pos: V(lerp(7.6, 5.6, e), lerp(0.8, 1.3, e), lerp(11.5, 9.4, e)), look: V(-2.6, 5.4, -3.5) };
    default: return { pos: V(lerp(0, 0.5, e), lerp(5.2, 4.5, e), lerp(17.5, 15.6, e)), look: V(0, 2.3, 0.5) };
  }
}

// ---------- render determinista de un instante ----------
function renderFrame(t) {
  t = Math.min(Math.max(t, 0), DURATION - 0.001);
  waterUniforms.uTime.value = t;
  updateJets(t);
  // peces
  for (const f of fishes) {
    const { r, speed, phase, tail } = f.userData;
    const a = phase + t * speed;
    f.position.set(Math.sin(a) * r, 0.74 + Math.sin(t * 3 + phase) * 0.045, Math.cos(a) * r);
    f.rotation.y = a;
    tail.rotation.y = Math.sin(t * 10 + phase) * 0.55;
  }
  // fuente viva: rebote suave, cabeza sigue, brazos, boca si habla
  const speaking = CUES.some((c) => c.speaker === 'fuente' && t >= c.start && t <= c.end);
  fBody.position.y = Math.sin(t * 2.2) * 0.045;
  fHead.rotation.y = Math.sin(t * 0.65) * 0.28;
  fHead.rotation.z = Math.sin(t * 1.3) * 0.045;
  const waveFinal = t >= 21.5;
  fArmR.rotation.z = waveFinal ? -0.7 + Math.sin(t * 9) * 0.4 : Math.sin(t * 1.8) * 0.16;
  fArmL.rotation.z = waveFinal ? 0.7 - Math.sin(t * 9 + 1) * 0.4 : -Math.sin(t * 1.8) * 0.16;
  fMouth.scale.y = speaking ? 0.6 + Math.abs(Math.sin(t * 11)) * 1.5 : 1;
  // reloj: las 4:55 avanzando (a las cinco llegan los niños)
  clockHands.min.rotation.z = -((55 + t * 0.35) / 60) * Math.PI * 2;
  clockHands.hour.rotation.z = -(((4 + 55 / 60) + t * 0.35 / 60) / 12) * Math.PI * 2;
  // árboles y nubes
  treeTops.forEach((top, i) => { top.rotation.z = Math.sin(t * 1.1 + i * 1.7) * 0.022; top.rotation.x = Math.cos(t * 0.9 + i) * 0.015; });
  clouds.forEach((c, i) => { c.position.x += 0; c.position.x = -34 + ((i * 11 + t * 0.55) % 72); });

  // personajes
  const names = Object.keys(cast);
  names.forEach((name, i) => {
    const p = cast[name];
    resetArms(p);
    if (waveFinal) {
      const wp = wavePos[name];
      p.group.position.x = wp.x; p.group.position.z = wp.z; p.group.rotation.y = wp.rotY;
      poseWave(p, t, i * 1.3, name === 'luna' || name === 'tomas');
    } else if (name === 'tomas') {
      const w = tomasWalk(t);
      p.group.position.x = w.x; p.group.position.z = w.z; p.group.rotation.y = w.rotY;
      poseWalk(p, t);
    } else {
      const hp = homePos[name];
      p.group.position.x = hp.x; p.group.position.z = hp.z; p.group.rotation.y = hp.rotY;
      const cue = CUES.find((c) => c.speaker === name && t >= c.start && t <= c.end);
      if (cue) { // quien habla gesticula
        poseIdle(p, t, i * 2.1);
        p.armR.rotation.x = -0.9 + Math.sin(t * 6.5) * 0.35;
        p.armR.rotation.z = -0.35;
        p.mouth.scale.y = 0.7 + Math.abs(Math.sin(t * 12)) * 1.8;
      } else {
        poseIdle(p, t, i * 2.1);
        p.mouth.scale.y = 1;
      }
    }
    if (name === 'tomas') {
      const cue = CUES.find((c) => c.speaker === 'tomas' && t >= c.start && t <= c.end);
      p.mouth.scale.y = cue ? 0.7 + Math.abs(Math.sin(t * 12)) * 1.8 : 1;
    }
  });

  // cámara
  const shotIdx = SHOTS.findIndex((s) => t >= s.start && t < s.end);
  const shot = SHOTS[Math.max(0, shotIdx)];
  const k = (t - shot.start) / (shot.end - shot.start);
  const { pos, look } = shotPose(Math.max(0, shotIdx), k, t);
  camera.position.copy(pos);
  camera.lookAt(look);

  updateSubs(t);
  renderer.shadowMap.needsUpdate = Math.round(t * 30) % 2 === 0;
  renderer.render(scene, camera);
}

// Optimizacion SwiftShader: las piezas chicas no proyectan sombra (menos
// draw calls en el pase de sombras) y el mapa de sombras se refresca cada
// 2 frames (a 30 fps no se nota; determinista segun t).
scene.traverse((o) => {
  if (!o.isMesh) return;
  o.geometry.computeBoundingBox();
  const size = new THREE.Vector3();
  o.geometry.boundingBox.getSize(size);
  if (Math.max(size.x, size.y, size.z) < 0.5) { o.castShadow = false; o.receiveShadow = false; }
});
renderer.shadowMap.autoUpdate = false;

window.renderFrame = renderFrame;
window.__scene = scene; window.__renderer = renderer; window.__camera = camera;
window.__duration = DURATION;
renderFrame(0);
window.__ready = true;
