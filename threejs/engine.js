// Motor Three.js genérico del robot de Shorts (v17).
// Consume el mismo guion JSON que src/robot3d.py (con tiempos reales
// de audio inyectados como window.__STORY) y dibuja cualquier instante
// t de forma determinista: window.renderFrame(t). Sin reloj real.
import * as THREE from 'three';

const STORY = window.__STORY || { title: '', scenes: [], duration: 1 };
const SCENES = STORY.scenes || [];
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const smooth = (x) => { x = clamp01(x); return x * x * (3 - 2 * x); };
const lerp = (a, b, k) => a + (b - a) * k;
let seed = 987654321;
const rand = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
const C = (hex) => new THREE.Color(hex);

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
  const { roughness, metalness, ...rest } = opts;
  return new THREE.MeshLambertMaterial({ color, ...rest });
};
function mesh(geo, material, x = 0, y = 0, z = 0, shadow = true) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z);
  if (shadow) { m.castShadow = true; m.receiveShadow = true; }
  return m;
}
const box = (w, h, d, m, x, y, z) => mesh(new THREE.BoxGeometry(w, h, d), m, x, y, z);
const cyl = (rt, rb, h, m, x, y, z, seg = 16) => mesh(new THREE.CylinderGeometry(rt, rb, h, seg), m, x, y, z);
const sph = (r, m, x, y, z, seg = 16) => mesh(new THREE.SphereGeometry(r, seg, Math.max(8, seg * 0.7 | 0)), m, x, y, z);
const cone = (r, h, m, x, y, z, seg = 16) => mesh(new THREE.ConeGeometry(r, h, seg), m, x, y, z);

// ------------------------------------------------------------ renderer
const renderer = new THREE.WebGLRenderer({ antialias: false });
renderer.setSize(720, 1280);
renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.BasicShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
document.getElementById('app').appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.Fog(0xbfe3f2, 45, 110);
const camera = new THREE.PerspectiveCamera(55, 720 / 1280, 0.1, 220);
const hemi = new THREE.HemisphereLight(0xcfeaff, 0x8a9a6a, 0.95);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff2d8, 2.4);
sun.position.set(14, 22, 10);
sun.castShadow = true;
sun.shadow.mapSize.set(512, 512);
Object.assign(sun.shadow.camera, { left: -26, right: 26, top: 26, bottom: -26, near: 2, far: 65 });
sun.shadow.bias = -0.0004;
scene.add(sun);
const fill = new THREE.DirectionalLight(0xbfe0ff, 0.35);
fill.position.set(-10, 8, -6); scene.add(fill);

const skyUniforms = { top: { value: C(0x5db9ec) }, bottom: { value: C(0xd8f2ff) } };
const sky = new THREE.Mesh(new THREE.SphereGeometry(100, 24, 16), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, uniforms: skyUniforms,
  vertexShader: 'varying vec3 vP; void main(){ vP=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
  fragmentShader: 'uniform vec3 top; uniform vec3 bottom; varying vec3 vP;' +
    'void main(){ float k=clamp(normalize(vP).y*1.4+0.25,0.0,1.0); gl_FragColor=vec4(mix(bottom,top,k),1.0); }',
}));
scene.add(sky);
const sunBall = sph(3.2, mat(0xffe9a3, { emissive: 0xffc93c }), 34, 30, -55, 20);
sunBall.castShadow = false; scene.add(sunBall);
const clouds = [];
const cloudMat = mat(0xffffff, { flatShading: true });
for (let i = 0; i < 9; i++) {
  const g = new THREE.Group();
  for (let j = 0; j < 4; j++) {
    const s = sph(1.6 + rand() * 1.6, cloudMat, j * 2 - 3 + rand(), rand() * 0.7, rand() * 1.4, 12);
    s.scale.y = 0.55; s.castShadow = false; g.add(s);
  }
  g.position.set(-45 + rand() * 90, 17 + rand() * 9, -38 - rand() * 25);
  clouds.push(g); scene.add(g);
}

// ------------------------------------------------------------ texturas
const grassTex = canvasTexture(256, 256, (ctx, w, h) => {
  ctx.fillStyle = '#69b455'; ctx.fillRect(0, 0, w, h);
  for (let i = 0; i < 2600; i++) {
    ctx.fillStyle = ['#5da84c', '#77c162', '#63ad50'][i % 3];
    ctx.fillRect(rand() * w, rand() * h, 3, 5);
  }
}, [18, 18]);
const cobbleTex = canvasTexture(512, 512, (ctx, w, h) => {
  ctx.fillStyle = '#9aa3a8'; ctx.fillRect(0, 0, w, h);
  const tones = ['#b8bfc4', '#aeb6bb', '#c2c8cc', '#a4adb3'];
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) {
    ctx.fillStyle = tones[(x * 3 + y * 5) % 4];
    const px = x * 64 + (y % 2) * 18 - 9, py = y * 64;
    ctx.beginPath(); ctx.roundRect(px + 3, py + 3, 58, 58, 14); ctx.fill();
  }
}, [7, 7]);
const stripesTex = (a, b) => canvasTexture(128, 128, (ctx, w, h) => {
  for (let i = 0; i < 8; i++) { ctx.fillStyle = i % 2 ? a : b; ctx.fillRect(i * 16, 0, 16, h); }
}, [3, 1]);
function textTexture(text, bg = '#fff7e0', fg = '#26324a', w = 512, h = 160) {
  return canvasTexture(w, h, (ctx) => {
    ctx.fillStyle = bg; ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = fg; ctx.lineWidth = 10; ctx.strokeRect(8, 8, w - 16, h - 16);
    ctx.fillStyle = fg; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    let size = 64; ctx.font = `800 ${size}px sans-serif`;
    while (ctx.measureText(text).width > w - 50 && size > 20) { size -= 4; ctx.font = `800 ${size}px sans-serif`; }
    ctx.fillText(text, w / 2, h / 2 + 2);
  });
}

// ------------------------------------------------------------ piezas
function tree(x, z, s = 1, pine = false) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.scale.setScalar(s);
  g.add(cyl(0.22, 0.32, 2.2, mat(0x7a4a2b), 0, 1.1, 0, 10));
  if (pine) {
    g.add(cone(1.7, 3.2, mat(0x2e7d4f, { flatShading: true }), 0, 3.4, 0, 10));
    g.add(cone(1.25, 2.5, mat(0x35965e, { flatShading: true }), 0, 5.0, 0, 10));
  } else {
    const greens = [0x3f9e4d, 0x4caf50, 0x35965e];
    [[0, 3.6, 0, 1.9], [-1.1, 2.9, 0.3, 1.3], [1.1, 3.0, -0.3, 1.35], [0.2, 4.5, 0.4, 1.2]].forEach((p, i) => {
      const s2 = sph(p[3], mat(greens[i % 3], { flatShading: true }), p[0], p[1], p[2], 12);
      s2.scale.y = 0.88; g.add(s2);
    });
  }
  return g;
}
function house(x, z, w, h, wall, roof, yaw = 0) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = yaw;
  g.add(box(w, h, w * 0.85, mat(wall), 0, h / 2, 0));
  const r = cone(w * 0.78, h * 0.42, mat(roof, { flatShading: true }), 0, h + h * 0.2, 0, 4);
  r.rotation.y = Math.PI / 4; r.scale.z = 0.85; g.add(r);
  g.add(box(0.9, 1.7, 0.12, mat(0x6b4429), 0, 0.85, w * 0.43));
  const winMat = mat(0xffe9a3, { emissive: 0xcc8f2e });
  [-w * 0.28, w * 0.28].forEach((wx) => {
    g.add(box(0.85, 0.95, 0.1, mat(0xffffff), wx, h * 0.62, w * 0.43));
    g.add(box(0.68, 0.78, 0.12, winMat, wx, h * 0.62, w * 0.435));
  });
  g.add(box(0.55, 1.1, 0.55, mat(0xb5563c), w * 0.3, h + h * 0.32, 0));
  return g;
}
function lamp(x, z) {
  const g = new THREE.Group(); g.position.set(x, 0, z);
  g.add(cyl(0.09, 0.12, 3.6, mat(0x33404f), 0, 1.8, 0, 10));
  g.add(sph(0.27, mat(0xfff3c4, { emissive: 0xffd94d }), 0, 3.85, 0, 14));
  g.add(cone(0.5, 0.4, mat(0x33404f), 0, 4.3, 0, 12));
  return g;
}
function stall(x, z, yaw, a, b, label) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = yaw;
  g.add(box(3.4, 1.1, 1.6, mat(0x9a6a44), 0, 0.75, 0));
  [[-1.55, -0.65], [1.55, -0.65], [-1.55, 0.65], [1.55, 0.65]].forEach((p) =>
    g.add(cyl(0.07, 0.07, 3.1, mat(0x6b4429), p[0], 1.55, p[1], 8)));
  const awn = box(3.9, 0.14, 2.3, mat(0xffffff, { map: stripesTex(a, b) }), 0, 3.15, 0.1);
  awn.rotation.x = 0.16; g.add(awn);
  const sign = box(2.2, 0.62, 0.08, mat(0xffffff, { map: textTexture(label) }), 0, 2.55, 0.95);
  g.add(sign);
  const fruit = [0xff7043, 0xffca28, 0x66bb6a, 0xef5350];
  for (let i = 0; i < 4; i++) {
    g.add(box(0.72, 0.34, 0.72, mat(0xb07a4a), -1.25 + i * 0.84, 1.45, 0.25));
    for (let j = 0; j < 4; j++)
      g.add(sph(0.17, mat(fruit[(i + j) % 4]), -1.42 + i * 0.84 + (j % 2) * 0.34, 1.72, 0.1 + (j / 2 | 0) * 0.3, 10));
  }
  return g;
}
function bench(x, z, yaw = 0) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = yaw;
  g.add(box(2.2, 0.14, 0.62, mat(0x9a6a44), 0, 0.62, 0));
  g.add(box(2.2, 0.55, 0.12, mat(0x9a6a44), 0, 1.05, -0.3));
  [-0.9, 0.9].forEach((lx) => g.add(box(0.14, 0.62, 0.55, mat(0x33404f), lx, 0.31, 0)));
  return g;
}
function bunting(g, y = 6.1) {
  const cols = [0xef5350, 0xffca28, 0x42a5f5, 0x66bb6a, 0xab47bc, 0xff8a65];
  for (let line = 0; line < 3; line++) {
    const z = -6 + line * 6;
    for (let i = 0; i <= 14; i++) {
      const x = -11 + i * (22 / 14);
      const sag = Math.sin(i / 14 * Math.PI) * 0.8;
      const f = cone(0.26, 0.56, mat(cols[(i + line) % 6], { flatShading: true }), x, y - sag, z, 4);
      f.rotation.x = Math.PI; f.scale.z = 0.25; g.add(f);
    }
  }
}
function ground(g, kind = 'grass') {
  const m = kind === 'cobble'
    ? mesh(new THREE.CircleGeometry(17, 40), mat(0xffffff, { map: cobbleTex }), 0, 0, 0, false)
    : mesh(new THREE.CircleGeometry(60, 36), mat(0xffffff, { map: grassTex }), 0, -0.02, 0, false);
  m.rotation.x = -Math.PI / 2; m.receiveShadow = true; g.add(m);
  return m;
}
function road(g) {
  const r = box(9, 0.04, 60, mat(0x59636e), 0, 0.01, 0); r.castShadow = false; g.add(r);
  for (let z = -27; z <= 27; z += 4) {
    const s = box(0.32, 0.05, 1.9, mat(0xffe082), 0, 0.04, z); s.castShadow = false; g.add(s);
  }
  [-5.4, 5.4].forEach((x) => {
    const sw = box(1.8, 0.09, 60, mat(0xc9ced4), x, 0.03, 0); sw.castShadow = false; g.add(sw);
  });
}
function room(g, wall = 0xf7e3c3, floor = 0xb07a4a, w = 17, h = 7.5, d = 13) {
  const f = box(w, 0.12, d, mat(floor), 0, -0.05, 0); f.castShadow = false; g.add(f);
  const back = box(w, h, 0.3, mat(wall), 0, h / 2, -d / 2); back.castShadow = false; g.add(back);
  [-w / 2, w / 2].forEach((x) => {
    const s = box(0.3, h, d, mat(wall), x, h / 2, 0); s.castShadow = false; g.add(s);
  });
  const ceil = box(w, 0.25, d, mat(0xfaf3e6, { emissive: 0x9a8a6f }), 0, h, 0);
  ceil.castShadow = false; ceil.receiveShadow = false; g.add(ceil);
  return g;
}
function windowOnWall(g, x, y, z, w = 2.2, h = 2.6) {
  g.add(box(w + 0.25, h + 0.25, 0.14, mat(0xffffff), x, y, z));
  g.add(box(w, h, 0.16, mat(0xbfe8ff, { emissive: 0x6fb7d9 }), x, y, z + 0.01));
  g.add(box(0.09, h, 0.18, mat(0xffffff), x, y, z + 0.02));
  g.add(box(w, 0.09, 0.18, mat(0xffffff), x, y, z + 0.02));
}

// ------------------------------------------------------------ personajes
const CAST = {
  // v20 MAIN de El Pueblo Raro: Chris (foto de Christian 24 dic 2026;
  // pelo CAFE ondulado/revuelto, lentes negros grandes, chamarra de
  // mezclilla clara sobre playera gris, pantalon negro roto y holgado,
  // guitarra electrica firma. SIN orejas/nariz de perro del filtro.)
  chris:   { h: 2.65, shirt: 0x8a8f94, pants: 0x17181c, skin: 0xf0c8a0, hair: 0x6b4423, hat: 'wavy', glasses: 2, jacket: 0xa8c4d4, ripped: 1, baggy: 1, guitar: 1, sharpJaw: 1 },
  nico:    { h: 2.35, shirt: 0x14a5af, pants: 0x23375f, skin: 0xf2c49b, hat: 'fedora', hatC: 0x147885, tie: 0xf5505a, vest: 0x195a6e, glasses: 1, freckles: 1, scarf: 0xf5465a },
  luna:    { h: 1.95, shirt: 0xffcd23, pants: 0xfa55af, skin: 0xf6cfa8, hair: 0xfa50cd, hat: 'spiky', wings: 1, freckles: 1, lashes: 1 },
  mateo:   { h: 3.55, shirt: 0x23cd78, pants: 0x375ff5, skin: 0xe8b48c, cap: 0xf53746, vest: 0x2d46a0, backpack: 1, freckles: 1 },
  pedro:   { h: 2.85, shirt: 0xaa6e41, pants: 0x695546, skin: 0xe8b28a, hat: 'wide', hatC: 0xe1be6e, beard: 0xf0f0f0, glasses: 1, sash: 0x3cbe96, tie: 0xc83c3c, mustache: 1 },
  rosa:    { h: 2.7, shirt: 0xaf55f5, pants: 0x8c41d7, skin: 0xf0ba91, hair: 0x2d201c, hat: 'bun', skirt: 0xaf55f5, apron: 0xfaf7f0, crown: 1, lashes: 1, scarf: 0xffcd46 },
  luis:    { h: 2.8, shirt: 0xff8c23, pants: 0x41465a, skin: 0xdea57d, hat: 'fedora', hatC: 0xdc3c46, beard: 0x2d231e, apron: 0x2db96e, mustache: 1 },
  tomas:   { h: 1.75, shirt: 0x2d91ff, pants: 0x464b69, skin: 0xf2c49b, cap: 0x2355eb, glasses: 1, freckles: 1 },
  sofia:   { h: 1.6, shirt: 0xff78b9, pants: 0xff78b9, skin: 0xf6cfa8, hair: 0x3ce1eb, hat: 'mohawk', skirt: 0xff78b9, cape: 1, lashes: 1, freckles: 1 },
  nene:    { h: 1.15, shirt: 0x6ecdff, pants: 0xffffff, skin: 0xfacda5, hat: 'animal', hatC: 0xf55f82, crown: 1, freckles: 1 },
  maestra: { h: 2.75, shirt: 0xfaaa3c, pants: 0x7850a0, skin: 0xeebd9b, hair: 0x462d23, hat: 'bun', skirt: 0x7850a0, glasses: 1, lashes: 1 },
  alcalde: { h: 2.9, shirt: 0x465aaa, pants: 0x373c5a, skin: 0xe8b28a, hat: 'fedora', hatC: 0x3c4682, beard: 0x5a554f, vest: 0x324182, sash: 0xf55050, tie: 0xffd65a, mustache: 1, glasses: 1 },
  chofer:  { h: 2.85, shirt: 0x5ab4f0, pants: 0x46556e, skin: 0xdea57d, cap: 0x2355b4, beard: 0x2d231e, mustache: 1, glasses: 1 },
  abuela:  { h: 2.45, shirt: 0xf5c8dc, pants: 0xaa82be, skin: 0xf0be9b, hair: 0xf0f0f5, hat: 'bun', skirt: 0xbe96d7, apron: 0xfffaf0, glasses: 1, lashes: 1, scarf: 0xf55a78 },
  panadero:{ h: 2.75, shirt: 0xfff5e6, pants: 0x966948, skin: 0xe8b28a, hat: 'chef', hatC: 0xffffff, beard: 0x463228, apron: 0xffd678, mustache: 1 },
};
const LABEL = { narrador: 'Narrador', fuente: 'La fuente', chris: 'Chris', nico: 'Nico', luna: 'Luna', mateo: 'Mateo',
  pedro: 'Don Pedro', rosa: 'Doña Rosa', luis: 'Luis', tomas: 'Tomás', sofia: 'Sofía',
  nene: 'El nene', perro: 'Toby', maestra: 'La maestra', alcalde: 'El alcalde',
  chofer: 'Don Jorge', abuela: 'La abuela', panadero: 'Don Beto' };
const CHIP = { chris: '#ffd94d', fuente: '#7fe3ff', nico: '#8ef0e6', luna: '#ff9ed2', alcalde: '#ffb26b',
  abuela: '#ffc7dd', tomas: '#ffd94d', maestra: '#ffcf87', narrador: '#d7e6ff' };

function buildCharacter(id) {
  const d = CAST[id] || CAST.nico;
  const g = new THREE.Group();
  const H = d.h, u = H / 2.6;
  const skin = mat(d.skin), shirt = mat(d.shirt), pants = mat(d.pants);
  const legL = new THREE.Group(), legR = new THREE.Group();
  legL.position.set(-0.24 * u, H * 0.42, 0); legR.position.set(0.24 * u, H * 0.42, 0);
  [legL, legR].forEach((leg, li) => {
    const lw = d.baggy ? 0.56 : 0.4; // pantalon holgado del main
    leg.add(box(lw * u, H * 0.42, (lw + 0.06) * u, pants, 0, -H * 0.21, 0));
    if (d.ripped) { // rotos: piel asomando en rodilla y muslo
      leg.add(box(0.3 * u, 0.2 * u, 0.05 * u, skin, (li ? -0.06 : 0.08) * u, -H * 0.24, (lw / 2 + 0.04) * u));
      leg.add(box(0.22 * u, 0.14 * u, 0.05 * u, skin, (li ? 0.1 : -0.08) * u, -H * 0.1, (lw / 2 + 0.04) * u));
      leg.add(box(0.34 * u, 0.05 * u, 0.05 * u, mat(0x3a3b42), 0, -H * 0.155, (lw / 2 + 0.04) * u));
    }
    leg.add(box(0.46 * u, 0.18 * u, 0.72 * u, mat(0x2b2b33), 0, -H * 0.42 + 0.09 * u, 0.1 * u));
    g.add(leg);
  });
  if (d.skirt) {
    const sk = cyl(0.52 * u, 0.95 * u, H * 0.3, mat(d.skirt), 0, H * 0.47, 0, 18);
    g.add(sk);
  }
  const torso = new THREE.Group(); torso.position.y = H * 0.42; g.add(torso);
  torso.add(box(1.05 * u, H * 0.34, 0.62 * u, shirt, 0, H * 0.17, 0));
  torso.add(box(1.08 * u, 0.16 * u, 0.65 * u, mat(0x33333d), 0, 0.05 * u, 0)); // cinturón
  if (d.jacket) { // chamarra abierta: paneles, espalda, cuello, botones
    const jm = mat(d.jacket), jd = mat(0x7fa3ba);
    [-1, 1].forEach((sd) => {
      torso.add(box(0.34 * u, H * 0.34, 0.1 * u, jm, sd * 0.4 * u, H * 0.17, 0.3 * u));
      const col = box(0.3 * u, 0.34 * u, 0.09 * u, jd, sd * 0.34 * u, H * 0.335, 0.33 * u);
      col.rotation.z = sd * 0.5; torso.add(col);
      torso.add(box(0.26 * u, 0.2 * u, 0.06 * u, jd, sd * 0.42 * u, H * 0.1, 0.37 * u)); // bolsa
      for (let bi = 0; bi < 3; bi++)
        torso.add(sph(0.045 * u, mat(0xd8dee2), sd * 0.26 * u, H * (0.08 + bi * 0.1), 0.37 * u, 8));
    });
    torso.add(box(1.12 * u, H * 0.34, 0.12 * u, jm, 0, H * 0.17, -0.3 * u));
    torso.add(box(1.14 * u, 0.14 * u, 0.68 * u, jd, 0, H * 0.345, 0)); // hombros/cuello
  }
  if (d.guitar) { // guitarra electrica firma a la espalda, diagonal
    const gt = new THREE.Group();
    const bodyM = mat(0x1c1c22), darkM = mat(0x2b2b33); // guitarra electrica NEGRA
    const b1 = sph(0.52 * u, bodyM, 0, -0.35 * u, 0, 18); b1.scale.set(1, 1.15, 0.32); gt.add(b1);
    const b2 = sph(0.4 * u, bodyM, 0.12 * u, 0.18 * u, 0, 16); b2.scale.set(1, 1.1, 0.32); gt.add(b2);
    gt.add(box(0.34 * u, 0.5 * u, 0.1 * u, mat(0xf2ead8), 0.02 * u, -0.18 * u, -0.14 * u)); // golpeador
    gt.add(box(0.3 * u, 0.1 * u, 0.08 * u, darkM, 0, -0.42 * u, -0.16 * u)); // pastilla
    const neck = box(0.16 * u, 1.5 * u, 0.09 * u, mat(0x8a5a34), 0.22 * u, 1.05 * u, 0);
    neck.rotation.z = -0.1; gt.add(neck);
    gt.add(box(0.2 * u, 0.42 * u, 0.1 * u, darkM, 0.3 * u, 1.92 * u, 0)); // pala
    for (let si = 0; si < 3; si++)
      gt.add(box(0.025 * u, 2.1 * u, 0.02 * u, mat(0xe8e8e8), (si - 1) * 0.06 * u + 0.1 * u, 0.55 * u, -0.17 * u));
    gt.position.set(-0.18 * u, H * 0.14, -0.52 * u);
    gt.rotation.z = 0.62; gt.rotation.y = Math.PI;
    torso.add(gt);
    const strap = box(0.16 * u, H * 0.44, 0.05 * u, mat(0x33333d), 0, H * 0.18, 0.36 * u);
    strap.rotation.z = 0.62; torso.add(strap); // correa al pecho
  }
  if (d.vest) torso.add(box(1.1 * u, H * 0.3, 0.2 * u, mat(d.vest), 0, H * 0.18, -0.24 * u));
  if (d.apron) {
    torso.add(box(0.8 * u, H * 0.3, 0.08 * u, mat(d.apron), 0, H * 0.15, 0.34 * u));
    torso.add(box(0.4 * u, 0.3 * u, 0.09 * u, mat(d.apron), 0, H * 0.08, 0.36 * u));
  }
  if (d.sash) {
    const s = box(0.34 * u, H * 0.42, 0.07 * u, mat(d.sash), 0, H * 0.17, 0.35 * u);
    s.rotation.z = 0.65; torso.add(s);
  }
  if (d.tie) torso.add(box(0.2 * u, H * 0.2, 0.07 * u, mat(d.tie), 0, H * 0.22, 0.35 * u));
  if (d.scarf) {
    const sc = mesh(new THREE.TorusGeometry(0.42 * u, 0.14 * u, 10, 20), mat(d.scarf), 0, H * 0.35, 0);
    sc.rotation.x = Math.PI / 2; torso.add(sc);
    torso.add(box(0.3 * u, H * 0.18, 0.08 * u, mat(d.scarf), 0.3 * u, H * 0.22, 0.34 * u));
  }
  if (d.backpack) torso.add(box(0.85 * u, H * 0.3, 0.42 * u, mat(0xf55037), 0, H * 0.18, -0.52 * u));
  if (d.cape) {
    const cp = box(1.0 * u, H * 0.42, 0.08 * u, mat(0x9646fa), 0, H * 0.12, -0.4 * u);
    cp.rotation.x = 0.18; torso.add(cp);
  }
  if (d.wings) [-1, 1].forEach((s) => {
    const w = sph(0.62 * u, mat(0xff9be1, { transparent: true, opacity: 0.85 }), s * 0.72 * u, H * 0.26, -0.3 * u, 12);
    w.scale.set(0.35, 1.15, 0.7); w.rotation.z = s * 0.5; torso.add(w);
  });
  const armL = new THREE.Group(), armR = new THREE.Group();
  armL.position.set(-0.66 * u, H * 0.31, 0); armR.position.set(0.66 * u, H * 0.31, 0);
  [armL, armR].forEach((arm) => {
    arm.add(box(0.34 * u, H * 0.3, 0.38 * u, d.jacket ? mat(d.jacket) : shirt, 0, -H * 0.15, 0));
    arm.add(box(0.36 * u, 0.34 * u, 0.4 * u, skin, 0, -H * 0.3 - 0.14 * u, 0));
    torso.add(arm);
  });
  const head = new THREE.Group(); head.position.y = H * 0.36; torso.add(head);
  const hs = 0.92 * u;
  if (d.sharpJaw) { // mandibula en V suave, barbilla puntiaguda, no cuadrada ni redonda
    head.add(box(hs, hs * 0.72, hs * 0.92, skin, 0, hs * 0.64, 0)); // craneo
    const jaw = mesh(new THREE.CylinderGeometry(hs * 0.64, hs * 0.16, hs * 0.46, 4), skin, 0, hs * 0.18, 0);
    jaw.rotation.y = Math.PI / 4; jaw.scale.z = 0.92; head.add(jaw); // barbilla en punta
    [-1, 1].forEach((sd) => { // mejillas que bajan en diagonal a la V
      const cheek = box(0.2 * u, hs * 0.46, hs * 0.78, skin, sd * hs * 0.34, hs * 0.28, 0);
      cheek.rotation.z = sd * 0.55; head.add(cheek);
    });
  } else {
    head.add(box(hs, hs, hs * 0.92, skin, 0, hs / 2, 0));
  }
  // SIN barba (diseno final de Christian, 24 dic 2026)
  const eyeMat = mat(0x1c2430);
  const eyeL = box(0.13 * u, 0.24 * u, 0.05 * u, eyeMat, -0.21 * u, hs * 0.56, hs * 0.47);
  const eyeR = eyeL.clone(); eyeR.position.x = 0.21 * u;
  head.add(eyeL, eyeR);
  const browMat = mat(0x3a2a20);
  const browL = box(0.26 * u, 0.07 * u, 0.05 * u, browMat, -0.21 * u, hs * 0.76, hs * 0.47);
  const browR = browL.clone(); browR.position.x = 0.21 * u;
  head.add(browL, browR);
  const mouth = box(0.3 * u, 0.09 * u, 0.05 * u, mat(0x8a3b2e), 0, hs * 0.24, hs * 0.47);
  head.add(mouth);
  const cheekMat = mat(0xffa8b8, { transparent: true, opacity: 0.75 });
  [-0.34, 0.34].forEach((x) => head.add(sph(0.11 * u, cheekMat, x * u, hs * 0.36, hs * 0.45, 10)));
  if (d.freckles) [-0.3, -0.18, 0.18, 0.3].forEach((x) =>
    head.add(box(0.045 * u, 0.045 * u, 0.03 * u, mat(0xb0703f), x * u, hs * 0.44, hs * 0.47)));
  if (d.lashes) [-0.21, 0.21].forEach((x) => {
    const l = box(0.2 * u, 0.045 * u, 0.04 * u, eyeMat, x * u, hs * 0.7, hs * 0.48);
    l.rotation.z = x < 0 ? -0.35 : 0.35; head.add(l);
  });
  if (d.beard) head.add(box(hs * 0.94, hs * 0.42, 0.16 * u, mat(d.beard), 0, hs * 0.16, hs * 0.42));
  if (d.mustache) head.add(box(0.52 * u, 0.13 * u, 0.08 * u, mat(d.beard || 0x3a2a20), 0, hs * 0.33, hs * 0.48));
  if (d.glasses === 2) { // lentes negros GRANDES cuadrados (main)
    const gm = mat(0x14141a);
    [-0.23, 0.23].forEach((x) => {
      const fw = 0.42 * u, fh = 0.4 * u, ft = 0.07 * u, fz = hs * 0.5;
      head.add(box(fw, ft, 0.06 * u, gm, x * u, hs * 0.56 + fh / 2, fz));
      head.add(box(fw, ft, 0.06 * u, gm, x * u, hs * 0.56 - fh / 2, fz));
      head.add(box(ft, fh, 0.06 * u, gm, x * u - fw / 2, hs * 0.56, fz));
      head.add(box(ft, fh, 0.06 * u, gm, x * u + fw / 2, hs * 0.56, fz));
      head.add(box(0.06 * u, 0.06 * u, hs * 0.55, gm, x * u + Math.sign(x) * fw / 2, hs * 0.72, hs * 0.22)); // patilla
    });
    head.add(box(0.18 * u, 0.07 * u, 0.06 * u, gm, 0, hs * 0.72, hs * 0.5)); // puente
  } else if (d.glasses) {
    const gm = mat(0x23232e);
    [-0.21, 0.21].forEach((x) => {
      const ring = mesh(new THREE.TorusGeometry(0.19 * u, 0.035 * u, 8, 20), gm, x * u, hs * 0.56, hs * 0.5);
      head.add(ring);
    });
    head.add(box(0.16 * u, 0.05 * u, 0.05 * u, gm, 0, hs * 0.6, hs * 0.5));
  }
  const hairMat = mat(d.hair || 0x3a2a20);
  if (d.hat === 'wavy') { // pelo CAFE ondulado y revuelto (main)
    head.add(box(hs * 1.02, hs * 0.22, hs * 0.96, hairMat, 0, hs * 1.02, -0.1 * u));
    for (let i = 0; i < 7; i++) { // ondas del frente, desparejas
      const wx = (-0.42 + i * 0.14) * u, wy = hs * (1.22 + (i % 2) * 0.12);
      const wv = sph(0.23 * u, hairMat, wx, wy, hs * 0.36, 10);
      wv.scale.set(1, 0.85, 0.8); head.add(wv);
      const tuft = cone(0.13 * u, 0.42 * u, hairMat, wx, wy + 0.24 * u, hs * 0.16, 7);
      tuft.rotation.z = (i - 3) * 0.22; head.add(tuft);
    }
    [-1, 1].forEach((sd) => { // mechones laterales hasta las orejas
      for (let j = 0; j < 3; j++) {
        const lock = sph(0.24 * u, hairMat, sd * hs * 0.54, hs * (1.0 - j * 0.24), (0.16 - j * 0.14) * u, 10);
        lock.scale.set(0.65, 1.05, 0.9); head.add(lock);
      }
    });
    head.add(box(hs * 1.04, hs * 0.62, 0.2 * u, hairMat, 0, hs * 0.78, -hs * 0.46)); // nuca
  } else if (d.hat === 'bun') {
    head.add(box(hs * 1.02, hs * 0.34, hs * 0.96, hairMat, 0, hs * 0.92, -0.03 * u));
    head.add(sph(0.3 * u, hairMat, 0, hs * 1.18, -0.18 * u, 12));
  } else if (d.hat === 'spiky') {
    for (let i = 0; i < 6; i++) {
      const sp = cone(0.17 * u, 0.62 * u, hairMat, (-0.38 + i * 0.16) * u, hs * 1.12, (i % 2 ? 0.14 : -0.14) * u, 8);
      sp.rotation.z = (i - 2.5) * 0.16; head.add(sp);
    }
    head.add(box(hs * 1.02, hs * 0.26, hs * 0.96, hairMat, 0, hs * 0.94, -0.05 * u));
  } else if (d.hat === 'mohawk') {
    for (let i = 0; i < 5; i++)
      head.add(cone(0.16 * u, 0.66 * u, hairMat, 0, hs * 1.14, (-0.36 + i * 0.18) * u, 8));
  } else if (d.hat === 'fedora' || d.hat === 'wide') {
    const br = d.hat === 'wide' ? 0.95 : 0.72;
    head.add(cyl(br * u, br * u, 0.09 * u, mat(d.hatC || 0x8a6a44), 0, hs * 1.0, 0, 22));
    head.add(cyl(0.46 * u, 0.5 * u, 0.42 * u, mat(d.hatC || 0x8a6a44), 0, hs * 1.2, 0, 18));
  } else if (d.hat === 'chef') {
    head.add(cyl(0.52 * u, 0.55 * u, 0.34 * u, mat(0xffffff), 0, hs * 1.08, 0, 18));
    head.add(sph(0.55 * u, mat(0xffffff), 0, hs * 1.42, 0, 14));
  } else if (d.hat === 'animal') {
    head.add(sph(0.55 * u, mat(d.hatC), 0, hs * 1.05, 0, 14));
    [-0.34, 0.34].forEach((x) => head.add(cone(0.16 * u, 0.4 * u, mat(d.hatC), x * u, hs * 1.42, 0, 8)));
  } else if (d.cap) {
    head.add(cyl(0.52 * u, 0.56 * u, 0.3 * u, mat(d.cap), 0, hs * 1.02, 0, 18));
    head.add(box(0.62 * u, 0.08 * u, 0.5 * u, mat(d.cap), 0, hs * 0.92, hs * 0.62));
  } else {
    head.add(box(hs * 1.02, hs * 0.3, hs * 0.96, hairMat, 0, hs * 0.95, -0.04 * u));
  }
  if (d.crown) {
    const cr = cyl(0.34 * u, 0.38 * u, 0.3 * u, mat(0xffc93c, { emissive: 0x664d00 }), 0, hs * 1.32, 0, 12);
    head.add(cr);
    for (let i = 0; i < 5; i++) {
      const a = i / 5 * Math.PI * 2;
      head.add(cone(0.09 * u, 0.26 * u, mat(0xffc93c), Math.cos(a) * 0.34 * u, hs * 1.58, Math.sin(a) * 0.34 * u, 6));
    }
  }
  // lágrima / gota / signo de pregunta (expresiones)
  const tear = sph(0.09 * u, mat(0x6ecdff, { transparent: true, opacity: 0.9 }), -0.3 * u, hs * 0.42, hs * 0.5, 10);
  tear.visible = false; head.add(tear);
  const qMark = new THREE.Group();
  const qTex = textTexture('?', 'rgba(0,0,0,0)', '#ffd94d', 128, 128);
  const qPlane = mesh(new THREE.PlaneGeometry(0.55 * u, 0.55 * u),
    new THREE.MeshBasicMaterial({ map: qTex, transparent: true }), 0, hs * 1.75, 0, false);
  qMark.add(qPlane); qMark.visible = false; head.add(qMark);
  g.userData = { id, H, u, legL, legR, armL, armR, head, torso, eyeL, eyeR, browL, browR, mouth, tear, qMark };
  return g;
}

function buildDog() {
  const g = new THREE.Group();
  const fur = mat(0xd9a05b), dark = mat(0x8a5a2b);
  const body = box(1.5, 0.78, 0.72, fur, 0, 0.85, 0); g.add(body);
  const cape = box(1.15, 0.1, 0.85, mat(0xe53935), -0.25, 1.3, 0); cape.rotation.z = 0.22; g.add(cape);
  const head = new THREE.Group(); head.position.set(0.95, 1.25, 0); g.add(head);
  head.add(box(0.72, 0.66, 0.66, fur, 0, 0, 0));
  head.add(box(0.5, 0.34, 0.44, mat(0xf2d3a0), 0.5, -0.14, 0));
  head.add(sph(0.13, mat(0x23232e), 0.78, -0.02, 0, 10));
  const tongue = box(0.34, 0.07, 0.24, mat(0xff8fab), 0.62, -0.36, 0); head.add(tongue);
  [-0.2, 0.2].forEach((z) => {
    head.add(sph(0.09, mat(0x1c2430), 0.34, 0.16, z, 10));
    const ear = box(0.16, 0.52, 0.3, dark, -0.18, 0.32, z * 1.5); ear.rotation.z = 0.3; head.add(ear);
  });
  const collar = mesh(new THREE.TorusGeometry(0.42, 0.09, 8, 18), mat(0x1e88e5), 0.62, 1.12, 0);
  collar.rotation.y = Math.PI / 2; g.add(collar);
  const legs = [];
  [[0.55, 0.24], [0.55, -0.24], [-0.55, 0.24], [-0.55, -0.24]].forEach((p) => {
    const leg = new THREE.Group(); leg.position.set(p[0], 0.62, p[1]);
    leg.add(box(0.26, 0.62, 0.26, fur, 0, -0.31, 0));
    legs.push(leg); g.add(leg);
  });
  const tail = new THREE.Group(); tail.position.set(-0.78, 1.15, 0);
  tail.add(box(0.62, 0.16, 0.16, fur, -0.3, 0.12, 0)); tail.rotation.z = 0.7; g.add(tail);
  const stars = new THREE.Group();
  for (let i = 0; i < 8; i++) {
    const st = sph(0.11, mat(0xffe082, { emissive: 0xffb300 }), 0, 0, 0, 8);
    st.userData.a = i / 8 * Math.PI * 2; stars.add(st);
  }
  stars.visible = false; g.add(stars);
  g.userData = { id: 'perro', H: 1.7, legs, tail, head, stars, tongue };
  return g;
}

function buildMonster() {
  const g = new THREE.Group();
  const fur = mat(0x7e57c2), dark = mat(0x5e35b1);
  g.add(box(1.7, 2.0, 1.1, fur, 0, 1.9, 0));
  g.add(box(1.3, 1.15, 1.05, fur, 0, 3.5, 0));
  [-0.65, 0.65].forEach((x) => {
    const horn = cone(0.22, 0.95, mat(0xf5f0dc), x, 4.35, 0, 10);
    horn.rotation.z = x < 0 ? 0.4 : -0.4; g.add(horn);
    g.add(sph(0.17, mat(0xffeb3b, { emissive: 0xff9800 }), x * 0.5, 3.72, 0.55, 10));
    const arm = new THREE.Group(); arm.position.set(x * 1.45, 2.7, 0);
    arm.add(box(0.45, 1.7, 0.45, dark, 0, -0.8, 0));
    for (let i = 0; i < 3; i++) arm.add(cone(0.09, 0.42, mat(0xf5f0dc), (i - 1) * 0.18, -1.85, 0.1, 6));
    arm.rotation.z = x < 0 ? 0.5 : -0.5; g.add(arm);
    g.add(box(0.55, 1.0, 0.6, dark, x * 0.55, 0.5, 0));
  });
  const mouth = box(0.85, 0.3, 0.08, mat(0x311b4d), 0, 3.15, 0.55); g.add(mouth);
  [-0.28, 0.28].forEach((x) => {
    const fang = cone(0.1, 0.4, mat(0xffffff), x, 2.95, 0.58, 6);
    fang.rotation.x = Math.PI; g.add(fang);
  });
  for (let i = 0; i < 4; i++) g.add(cone(0.2, 0.6, dark, 0, 2.1 + i * 0.55, -0.62, 6));
  g.userData = { id: 'monstruo', H: 4.6, mouth };
  return g;
}

// ------------------------------------------------------------ la fuente
function buildFountain() {
  const g = new THREE.Group();
  const stone = mat(0xd9e2e6), stoneDark = mat(0xaebfc6), teal = mat(0x2e8b9a);
  g.add(cyl(4.0, 4.25, 0.3, stoneDark, 0, 0.15, 0, 36));
  const wall = mesh(new THREE.CylinderGeometry(3.5, 3.7, 1.0, 36, 1, true), stone, 0, 0.8, 0);
  wall.material = stone.clone(); wall.material.side = THREE.DoubleSide; g.add(wall);
  const rim = mesh(new THREE.TorusGeometry(3.5, 0.23, 12, 40), stoneDark, 0, 1.32, 0);
  rim.rotation.x = Math.PI / 2; g.add(rim);
  const waterUniforms = { uTime: { value: 0 }, uDry: { value: 0 } };
  const water = new THREE.Mesh(new THREE.CircleGeometry(3.42, 40), new THREE.ShaderMaterial({
    transparent: true, uniforms: waterUniforms,
    vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
    fragmentShader: 'uniform float uTime; uniform float uDry; varying vec2 vUv;' +
      'void main(){ vec2 p=vUv-0.5; float r=length(p)*2.0;' +
      ' float w=sin(r*26.0-uTime*3.2)*0.5+sin((p.x+p.y)*34.0+uTime*2.1)*0.5;' +
      ' vec3 deep=vec3(0.05,0.42,0.55); vec3 lite=vec3(0.45,0.85,0.92);' +
      ' vec3 col=mix(deep,lite,0.35+0.3*w); col=mix(col,vec3(0.62,0.58,0.5),uDry);' +
      ' gl_FragColor=vec4(col,0.94); }',
  }));
  water.rotation.x = -Math.PI / 2; water.position.y = 1.18; g.add(water);
  const coinMat = mat(0xffc93c, { emissive: 0x664d00 });
  const coins = new THREE.Group();
  for (let i = 0; i < 42; i++) {
    const a = rand() * Math.PI * 2, r = 0.6 + rand() * 2.6;
    const coin = cyl(0.16, 0.16, 0.045, coinMat, Math.cos(a) * r, 0.78 + rand() * 0.25, Math.sin(a) * r, 12);
    coin.rotation.set(rand() * 0.6, rand() * 3, rand() * 0.6); coins.add(coin);
  }
  // corazón de monedas
  const heart = new THREE.Group();
  for (let i = 0; i < 26; i++) {
    const t = i / 26 * Math.PI * 2;
    const hx = 16 * Math.pow(Math.sin(t), 3) / 17;
    const hz = (13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) / 17;
    heart.add(cyl(0.17, 0.17, 0.05, coinMat, hx * 1.15, 1.02, -hz * 1.15 + 0.4, 12));
  }
  heart.visible = false; g.add(heart);
  const fishes = [];
  [0xff8a3c, 0xffd94d, 0xff6b9d].forEach((col, i) => {
    const f = new THREE.Group();
    const b = sph(0.3, mat(col), 0, 0, 0, 12); b.scale.set(1.5, 0.7, 0.55); f.add(b);
    const tail = cone(0.24, 0.4, mat(col), -0.52, 0, 0, 8); tail.rotation.z = Math.PI / 2; f.add(tail);
    f.userData = { r: 1.7 + i * 0.55, sp: 0.5 + i * 0.17, ph: i * 2.1 };
    fishes.push(f); g.add(f);
  });
  const body = new THREE.Group(); g.add(body);
  const belly = sph(0.98, teal, 0, 2.25, 0, 24); belly.scale.set(1, 1.1, 0.92); body.add(belly);
  const belt = mesh(new THREE.TorusGeometry(0.9, 0.1, 10, 28), mat(0xffd94d), 0, 1.78, 0);
  belt.rotation.x = Math.PI / 2; body.add(belt);
  const head = new THREE.Group(); head.position.y = 3.62; body.add(head);
  head.add(sph(0.78, teal, 0, 0, 0, 24));
  [-0.3, 0.3].forEach((x) => {
    head.add(sph(0.13, mat(0x1c2430), x, 0.14, 0.7, 12));
    const ring = mesh(new THREE.TorusGeometry(0.3, 0.055, 8, 24), mat(0xe4572e), x, 0.14, 0.72);
    head.add(ring);
    head.add(sph(0.15, mat(0xffa8b8, { transparent: true, opacity: 0.8 }), x * 1.75, -0.22, 0.62, 10));
  });
  head.add(box(0.34, 0.07, 0.06, mat(0xe4572e), 0, 0.2, 0.72));
  const mouth = mesh(new THREE.TorusGeometry(0.24, 0.06, 8, 20, Math.PI), mat(0x8a3b2e), 0, -0.3, 0.7);
  mouth.rotation.z = Math.PI; head.add(mouth);
  const hatMat = mat(0xd92b2b);
  head.add(cyl(1.0, 1.05, 0.13, hatMat, 0, 0.62, 0, 26));
  head.add(cone(0.64, 1.0, hatMat, 0, 1.15, 0, 24));
  const arms = [];
  [-1, 1].forEach((s) => {
    const arm = new THREE.Group(); arm.position.set(s * 0.92, 2.75, 0);
    arm.add(cyl(0.17, 0.2, 1.25, teal, s * 0.3, -0.45, 0, 12));
    arm.add(sph(0.24, teal, s * 0.55, -1.05, 0, 12));
    arm.rotation.z = s * 0.5; body.add(arm); arms.push(arm);
  });
  // chorros de agua (partículas deterministas)
  const JET = 700, jetPos = new Float32Array(JET * 3), jetSeed = [];
  for (let i = 0; i < JET; i++) jetSeed.push({ a: rand() * Math.PI * 2, r: 0.4 + rand() * 0.5, ph: rand(), sp: 0.75 + rand() * 0.5 });
  const jetGeo = new THREE.BufferGeometry();
  jetGeo.setAttribute('position', new THREE.BufferAttribute(jetPos, 3));
  const jets = new THREE.Points(jetGeo, new THREE.PointsMaterial({
    color: 0xbdf0ff, size: 0.14, transparent: true, opacity: 0.85, depthWrite: false,
  }));
  g.add(jets);
  g.userData = { id: 'fuente', H: 5.4, head, mouth, arms, water, waterUniforms, fishes, heart, coins, jets, jetPos, jetSeed };
  return g;
}

// ------------------------------------------------------------ sets
const SETS = {};
function regSet(name, builder) { const g = new THREE.Group(); builder(g); g.visible = false; scene.add(g); SETS[name] = g; return g; }

function townBackdrop(g, colorful = false) {
  const walls = colorful
    ? [0xff8a80, 0xffd180, 0x82b1ff, 0xa7ffeb, 0xea80fc, 0xffff8d]
    : [0xf7e3c3, 0xf2c9a0, 0xdce8f5, 0xf5d7d7, 0xe3f2d7];
  const roofs = [0xb5563c, 0x8a5a8a, 0x4a7a9a, 0xc46a3c, 0x7a9a4a];
  for (let i = 0; i < 7; i++) {
    const x = -21 + i * 7 + (rand() - 0.5) * 1.5;
    g.add(house(x, -19 - rand() * 4, 5 + rand() * 1.6, 4.6 + rand() * 2.2,
      walls[i % walls.length], roofs[i % roofs.length]));
  }
  [-17, 17].forEach((x) => {
    g.add(house(x, -9, 5.4, 5.4, walls[(x > 0 ? 2 : 3) % walls.length], roofs[1], x > 0 ? -0.5 : 0.5));
    g.add(house(x * 1.12, 2, 5, 4.8, walls[4 % walls.length], roofs[3], x > 0 ? -0.9 : 0.9));
  });
  [[-12, -12], [12.5, -11], [-14, -3], [14.5, -2], [-13.5, 7], [13.5, 8]].forEach((p, i) =>
    g.add(tree(p[0], p[1], 0.95 + (i % 3) * 0.18)));
  [[-11.5, -8], [11.5, -8], [-12.5, 5], [12.5, 5]].forEach((p) => g.add(lamp(p[0], p[1])));
}

regSet('calle', (g) => {
  ground(g); road(g); townBackdrop(g);
  g.add(stall(-8.6, -5, 0.5, '#e53935', '#ffffff', 'PAN'));
  g.add(bench(6.8, -3, -0.4)); g.add(bench(-6.8, 3.5, 0.4));
});
regSet('plaza', (g) => {
  ground(g); ground(g, 'cobble'); townBackdrop(g); bunting(g);
  g.add(stall(-9, -6, 0.45, '#1e88e5', '#ffffff', 'FRUTA'));
  g.add(stall(9, -6, -0.45, '#fb8c00', '#ffffff', 'FLORES'));
  g.add(bench(-6.5, 5, 0.3)); g.add(bench(6.5, 5, -0.3));
});
regSet('calle_colores', (g) => {
  ground(g); road(g); townBackdrop(g, true); bunting(g, 6);
  g.add(stall(-8.6, -4, 0.5, '#ab47bc', '#ffffff', 'DULCES'));
});
regSet('mercado', (g) => {
  ground(g); ground(g, 'cobble'); townBackdrop(g); bunting(g);
  g.add(stall(-8.5, -6, 0.4, '#e53935', '#ffffff', 'FRUTA'));
  g.add(stall(8.5, -6, -0.4, '#43a047', '#ffffff', 'VERDURA'));
  g.add(stall(-9.5, 2.5, 0.95, '#fb8c00', '#ffffff', 'PAN'));
  g.add(stall(9.5, 2.5, -0.95, '#1e88e5', '#ffffff', 'JUGUETES'));
  for (let i = 0; i < 7; i++)
    g.add(box(0.9, 0.6, 0.9, mat(0xb07a4a), -6 + i * 2, 0.3, 7.5 - (i % 2)));
});
regSet('bosque', (g) => {
  ground(g);
  for (let i = 0; i < 26; i++) {
    const a = rand() * Math.PI * 2, r = 11 + rand() * 16;
    const x = Math.cos(a) * r, z = Math.sin(a) * r - 6;
    if (Math.abs(x) < 7 && z > -4) continue;
    g.add(tree(x, z, 1 + rand() * 0.9, i % 2 === 0));
  }
  for (let i = 0; i < 12; i++) {
    const rock = sph(0.4 + rand() * 0.7, mat(0x9aa3a8, { flatShading: true }),
      (rand() - 0.5) * 22, 0.25, -9 + rand() * 16, 8);
    rock.scale.y = 0.65; g.add(rock);
  }
  for (let i = 0; i < 30; i++) {
    const fl = sph(0.13, mat([0xff6b9d, 0xffd94d, 0xffffff, 0xba68c8][i % 4]),
      (rand() - 0.5) * 20, 0.32, -8 + rand() * 15, 8);
    g.add(fl);
    g.add(cyl(0.03, 0.03, 0.32, mat(0x3f9e4d), fl.position.x, 0.16, fl.position.z, 6));
  }
  const path = box(3.4, 0.05, 34, mat(0xd9c39a), 0, 0.02, -4); path.castShadow = false; g.add(path);
});
regSet('escuela', (g) => {
  ground(g);
  g.add(house(0, -15, 15, 8.5, 0xf7d774, 0xb5563c));
  const sign = box(6.4, 1.3, 0.18, mat(0xffffff, { map: textTexture('ESCUELA', '#1e88e5', '#ffffff', 768, 160) }), 0, 7.6, -8.4);
  g.add(sign);
  const clock = cyl(0.85, 0.85, 0.18, mat(0xffffff), 0, 5.9, -8.45, 26);
  clock.rotation.x = Math.PI / 2; g.add(clock);
  const yard = box(19, 0.05, 15, mat(0xd9c39a), 0, 0.02, -1); yard.castShadow = false; g.add(yard);
  [-8.5, 8.5].forEach((x) => { g.add(tree(x, -6, 1.1)); g.add(bench(x * 0.8, 2.5, x < 0 ? 0.5 : -0.5)); });
  // casilleros de colores a los lados (pasillo del patio)
  const cols = [0xef5350, 0xffca28, 0x42a5f5, 0x66bb6a, 0xab47bc, 0xff8a65];
  [-1, 1].forEach((s) => {
    for (let i = 0; i < 6; i++) {
      g.add(box(0.7, 2.3, 1.05, mat(cols[i]), s * 8.6, 1.15, -6 + i * 1.35));
      g.add(box(0.1, 0.5, 0.16, mat(0x33404f), s * 8.2, 1.3, -6 + i * 1.35));
    }
  });
  const flag = box(0.09, 5.6, 0.09, mat(0xcfd8dc), -6.5, 2.8, -7); g.add(flag);
  const cloth = box(1.7, 1.0, 0.05, mat(0x43a047), -5.6, 5.05, -7); g.add(cloth);
});
regSet('salon', (g) => {
  room(g, 0xd7ecff, 0xc9a06a, 18, 8, 14);
  const board = box(8.6, 3.4, 0.18, mat(0xffffff, {
    map: canvasTexture(768, 320, (ctx, w, h) => {
      ctx.fillStyle = '#2e5d4b'; ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = '#8a6a44'; ctx.lineWidth = 22; ctx.strokeRect(0, 0, w, h);
      ctx.fillStyle = '#ffffff'; ctx.font = '800 74px sans-serif'; ctx.textAlign = 'center';
      ctx.fillText('¡Hola, clase!', w / 2, 130);
      ctx.font = '600 52px sans-serif'; ctx.fillText('2 + 2 = 4    a b c', w / 2, 232);
    }),
  }), 0, 4.3, -6.8);
  g.add(board);
  windowOnWall(g, -6.6, 4.6, -6.82); windowOnWall(g, 6.6, 4.6, -6.82);
  const desk = box(3.2, 0.18, 1.3, mat(0x8a6a44), 0, 1.25, -4.6); g.add(desk);
  g.add(box(3.0, 1.15, 1.1, mat(0xa67c52), 0, 0.6, -4.6));
  g.add(sph(0.3, mat(0xef5350), 1.1, 1.62, -4.6, 12)); // manzana
  for (let r = 0; r < 2; r++) for (let i = 0; i < 4; i++) {
    const x = -5.4 + i * 3.6, z = -0.5 + r * 3.4;
    if (Math.abs(x) < 2 && r === 0) continue;
    g.add(box(1.7, 0.14, 1.05, mat(0xd9b380), x, 1.05, z));
    g.add(box(1.5, 0.95, 0.9, mat(0xb08a5a), x, 0.5, z));
    g.add(box(0.85, 0.1, 0.6, mat([0xef5350, 0x42a5f5, 0xffca28, 0x66bb6a][(i + r) % 4]), x, 1.18, z));
  }
  bunting(g, 7.1);
});
function busBody(g, interior = false) {
  const yellow = mat(0xffc21c), dark = mat(0x33404f);
  if (!interior) {
    const body = box(4.6, 3.1, 11, yellow, 0, 2.35, -2); g.add(body);
    g.add(box(4.7, 0.5, 11.1, mat(0xffa000), 0, 4.05, -2));
    g.add(box(4.65, 0.55, 11.05, dark, 0, 0.95, -2));
    const glass = mat(0xbfe8ff, { emissive: 0x4a7a99 });
    for (let i = 0; i < 5; i++) [-2.32, 2.32].forEach((x) =>
      g.add(box(0.08, 1.15, 1.5, glass, x, 3.05, -6 + i * 2.05)));
    g.add(box(3.9, 1.5, 0.1, glass, 0, 3.0, 3.55));
    g.add(box(1.15, 2.3, 0.1, dark, 1.55, 1.95, 3.55));
    [-1.5, 1.5].forEach((x) => g.add(sph(0.3, mat(0xfff3c4, { emissive: 0xffd94d }), x, 1.55, 3.58, 12)));
    [[-2.05, 1.8], [2.05, 1.8], [-2.05, -5.6], [2.05, -5.6]].forEach((p) => {
      const w = cyl(0.78, 0.78, 0.5, mat(0x23232e), p[0], 0.78, p[1], 20);
      w.rotation.z = Math.PI / 2; g.add(w);
      const hub = cyl(0.34, 0.34, 0.54, mat(0xcfd8dc), p[0], 0.78, p[1], 14);
      hub.rotation.z = Math.PI / 2; g.add(hub);
    });
    const sign = box(3.2, 0.72, 0.1, mat(0xffffff, { map: textTexture('EL PUEBLO', '#26324a', '#ffd94d', 640, 140) }), 0, 4.0, 3.56);
    g.add(sign);
  }
}
regSet('autobus', (g) => {
  ground(g); road(g); townBackdrop(g);
  const bus = new THREE.Group(); bus.position.set(-4.2, 0, -5.5); bus.rotation.y = 0.18;
  busBody(bus); g.add(bus);
  g.add(bench(6.4, 1.5, -0.7));
  const pole = cyl(0.08, 0.08, 3.4, mat(0x33404f), 5.2, 1.7, 3.4, 10); g.add(pole);
  g.add(box(1.5, 0.95, 0.1, mat(0xffffff, { map: textTexture('PARADA', '#1e88e5', '#ffffff', 512, 320) }), 5.2, 3.5, 3.4));
});
regSet('bus_interior', (g) => {
  room(g, 0xffe082, 0x59636e, 8.6, 6.4, 16);
  const glass = mat(0xbfe8ff, { emissive: 0x6fb7d9 });
  for (let i = 0; i < 5; i++) [-4.18, 4.18].forEach((x) =>
    g.add(box(0.14, 1.7, 2.0, glass, x, 4.1, -5.5 + i * 2.7)));
  g.add(box(6.8, 2.2, 0.16, glass, 0, 4.2, -7.85));
  const wheel = mesh(new THREE.TorusGeometry(0.85, 0.13, 10, 26), mat(0x23232e), -2.2, 2.5, -6.6);
  wheel.rotation.x = -0.5; g.add(wheel);
  g.add(box(2.6, 1.1, 0.8, mat(0x33404f), -2.2, 1.5, -7.0));
  for (let r = 0; r < 4; r++) [-2.5, 2.5].forEach((x) => {
    const z = -3.6 + r * 2.9;
    g.add(box(2.5, 0.35, 1.15, mat(0x5e35b1), x, 1.15, z));
    g.add(box(2.5, 1.5, 0.32, mat(0x7e57c2), x, 1.95, z + 0.62));
  });
  const rail = cyl(0.06, 0.06, 13, mat(0xffca28), 0, 5.6, -0.5, 10);
  rail.rotation.x = Math.PI / 2; g.add(rail);
  for (let i = 0; i < 6; i++) {
    g.add(cyl(0.035, 0.035, 0.75, mat(0x33404f), 0, 5.2, -5.5 + i * 2.1, 8));
    const grip = mesh(new THREE.TorusGeometry(0.24, 0.06, 8, 18), mat(0xef5350), 0, 4.72, -5.5 + i * 2.1);
    g.add(grip);
  }
});
regSet('cocina', (g) => {
  room(g, 0xfff3d6, 0xd9a05b, 16, 7.5, 13);
  windowOnWall(g, -4.8, 4.7, -6.32, 2.8, 3.0);
  g.add(box(5.6, 1.5, 1.5, mat(0xe8eef2), 3.4, 0.95, -5.4));
  g.add(box(5.8, 0.16, 1.7, mat(0x8a6a44), 3.4, 1.78, -5.4));
  for (let i = 0; i < 4; i++) {
    const burner = cyl(0.34, 0.34, 0.07, mat(0x23232e), 1.6 + i * 1.15, 1.9, -5.4, 16);
    g.add(burner);
  }
  const pot = cyl(0.62, 0.55, 0.7, mat(0xb0bec5), 2.8, 2.3, -5.4, 18); g.add(pot);
  g.add(cyl(0.66, 0.66, 0.1, mat(0x78909c), 2.8, 2.7, -5.4, 18));
  const fridge = box(2.0, 4.4, 1.5, mat(0xb2ebf2), 6.9, 2.2, -5.2); g.add(fridge);
  [0xef5350, 0xffca28, 0x66bb6a, 0x42a5f5].forEach((col, i) =>
    g.add(sph(0.14, mat(col), 6.35 + (i % 2) * 0.8, 3.4 - (i / 2 | 0) * 0.8, -4.42, 10)));
  g.add(box(4.6, 0.18, 2.4, mat(0x9a6a44), -4.9, 1.5, -2.4));
  [[-6.8, -3.3], [-3.0, -3.3], [-6.8, -1.5], [-3.0, -1.5]].forEach((p) =>
    g.add(box(0.18, 1.5, 0.18, mat(0x6b4429), p[0], 0.75, p[1])));
  const bowl = sph(0.85, mat(0x1e88e5), -4.9, 1.72, -2.4, 16); bowl.scale.y = 0.45; g.add(bowl);
  [0xff7043, 0xffca28, 0xef5350, 0x66bb6a].forEach((col, i) =>
    g.add(sph(0.3, mat(col), -5.35 + (i % 2) * 0.85, 2.05, -2.75 + (i / 2 | 0) * 0.7, 12)));
  [-7.0, -2.8].forEach((x) => {
    g.add(box(1.1, 0.14, 1.1, mat(0xc46a3c), x, 1.0, -2.4));
    g.add(box(1.1, 1.5, 0.14, mat(0xc46a3c), x, 1.8, x < -4 ? -2.95 : -1.85));
  });
  const lampShade = cone(0.95, 0.85, mat(0xffd94d, { emissive: 0xcc8f2e }), -4.9, 5.6, -2.4, 18);
  g.add(lampShade);
  g.add(cyl(0.04, 0.04, 1.9, mat(0x33404f), -4.9, 6.9, -2.4, 8));
});
regSet('interior', (g) => {
  room(g, 0xf3e5d8, 0xb07a4a, 16, 7.5, 13);
  windowOnWall(g, 4.9, 4.7, -6.32, 3.0, 3.2);
  const sofa = new THREE.Group(); sofa.position.set(-3.4, 0, -3.4);
  sofa.add(box(4.6, 1.1, 1.9, mat(0x5e8b7e), 0, 0.85, 0));
  sofa.add(box(4.6, 1.7, 0.55, mat(0x4a7566), 0, 1.7, -0.75));
  [-2.05, 2.05].forEach((x) => sofa.add(box(0.65, 1.5, 1.9, mat(0x4a7566), x, 1.25, 0)));
  [-1.1, 1.1].forEach((x) => sofa.add(box(0.95, 0.95, 0.3, mat(0xffd94d), x, 1.75, -0.35)));
  g.add(sofa);
  g.add(box(3.4, 0.16, 1.6, mat(0x8a6a44), -3.4, 0.95, -0.6));
  g.add(box(3.0, 0.85, 1.3, mat(0xa67c52), -3.4, 0.45, -0.6));
  const rug = mesh(new THREE.CircleGeometry(3.4, 30), mat(0xc65d7b), -2.6, 0.03, 0.8, false);
  rug.rotation.x = -Math.PI / 2; rug.receiveShadow = true; g.add(rug);
  const shelf = new THREE.Group(); shelf.position.set(6.4, 0, -5.6);
  shelf.add(box(2.6, 5.2, 0.7, mat(0x8a6a44), 0, 2.6, 0));
  const bookCols = [0xef5350, 0x42a5f5, 0xffca28, 0x66bb6a, 0xab47bc, 0xff8a65];
  for (let r = 0; r < 4; r++) for (let i = 0; i < 6; i++)
    shelf.add(box(0.3, 0.85 + (i % 3) * 0.14, 0.5, mat(bookCols[(i + r) % 6]),
      -0.95 + i * 0.38, 0.95 + r * 1.18, 0.42));
  g.add(shelf);
  const pic = box(2.5, 1.9, 0.14, mat(0xffffff, {
    map: canvasTexture(384, 288, (ctx, w, h) => {
      ctx.fillStyle = '#aee2ff'; ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#ffd94d'; ctx.beginPath(); ctx.arc(300, 70, 42, 0, 7); ctx.fill();
      ctx.fillStyle = '#69b455'; ctx.beginPath(); ctx.ellipse(120, 300, 220, 95, 0, 0, 7); ctx.fill();
      ctx.fillStyle = '#b5563c'; ctx.fillRect(70, 150, 90, 80);
      ctx.fillStyle = '#8a3b2e'; ctx.beginPath(); ctx.moveTo(55, 150); ctx.lineTo(115, 95); ctx.lineTo(175, 150); ctx.fill();
    }),
  }), -3.4, 5.1, -6.3);
  g.add(pic);
  const lampG = new THREE.Group(); lampG.position.set(2.2, 0, -4.6);
  lampG.add(cyl(0.08, 0.1, 3.2, mat(0x33404f), 0, 1.6, 0, 10));
  lampG.add(cone(0.85, 1.0, mat(0xffd94d, { emissive: 0xcc8f2e }), 0, 3.7, 0, 18));
  g.add(lampG);
});
let clockHour = null, clockMin = null, chanMat = null;
const fountainSet = regSet('plaza_fuente', (g) => {
  ground(g); ground(g, 'cobble'); townBackdrop(g); bunting(g, 6.4);
  // torre del reloj
  const tower = new THREE.Group(); tower.position.set(0, 0, -21);
  tower.add(box(5.2, 17, 5.2, mat(0xf2d8b3), 0, 8.5, 0));
  tower.add(cone(4.4, 4.6, mat(0x8a4a6a, { flatShading: true }), 0, 19.2, 0, 4));
  tower.children[1].rotation.y = Math.PI / 4;
  const face = cyl(1.85, 1.85, 0.3, mat(0xffffff), 0, 14.6, 2.65, 30);
  face.rotation.x = Math.PI / 2; tower.add(face);
  const rimT = mesh(new THREE.TorusGeometry(1.85, 0.16, 10, 36), mat(0x8a6a44), 0, 14.6, 2.82);
  tower.add(rimT);
  // manecillas con pivote: la hora la manda el guion (cfg.clock,
  // p. ej. 4.92 = casi las cinco parado, 5.0 = las cinco andando)
  clockHour = new THREE.Group(); clockHour.position.set(0, 14.6, 2.86);
  clockHour.add(box(0.17, 1.05, 0.1, mat(0x26324a), 0, 0.42, 0)); tower.add(clockHour);
  clockMin = new THREE.Group(); clockMin.position.set(0, 14.6, 2.9);
  clockMin.add(box(0.13, 1.5, 0.1, mat(0x26324a), 0, 0.62, 0)); tower.add(clockMin);
  tower.add(sph(0.2, mat(0xffc93c), 0, 14.6, 2.9, 12));
  tower.add(box(1.7, 2.8, 0.2, mat(0x6b4429), 0, 1.4, 2.65));
  g.add(tower);
  g.add(stall(-10.5, -7, 0.5, '#e53935', '#ffffff', 'PAN'));
  g.add(stall(10.5, -7, -0.5, '#43a047', '#ffffff', 'FLORES'));
  g.add(bench(-7.5, 6.5, 0.5)); g.add(bench(7.5, 6.5, -0.5));
  // canales de agua desde la fuente
  chanMat = mat(0x4fc3e8, { transparent: true, opacity: 0.85 });
  [[0, 10.5, 0], [-9, 6, 0.8], [9, 6, -0.8]].forEach((p) => {
    const ch = box(1.15, 0.07, 13, chanMat, p[0], 0.045, p[1]);
    ch.rotation.y = p[2]; ch.castShadow = false; g.add(ch);
  });
});
const fountain = buildFountain();
fountain.position.set(0, 0, -2.5);
fountainSet.add(fountain);
// alias: tienda = mercado, plaza ya existe
SETS.tienda = SETS.mercado;

// ------------------------------------------------------------ elenco
const actors = {};
for (const id of Object.keys(CAST)) { actors[id] = buildCharacter(id); actors[id].visible = false; scene.add(actors[id]); }
actors.perro = buildDog(); actors.perro.visible = false; scene.add(actors.perro);
const monster = buildMonster(); monster.visible = false; scene.add(monster);

// props globales
const coinFx = cyl(0.34, 0.34, 0.08, mat(0xffc93c, { emissive: 0x664d00 }), 0, 0, 0, 18);
coinFx.visible = false; scene.add(coinFx);
// salpicadura cuando la moneda cae en la pila (ritual de la fuente)
const splash = new THREE.Group();
const splashRing = mesh(new THREE.TorusGeometry(0.5, 0.07, 8, 28),
  mat(0xbdf0ff, { transparent: true, opacity: 0.9 }), 0, 0, 0, false);
splashRing.rotation.x = Math.PI / 2; splash.add(splashRing);
const splashDrops = [];
for (let i = 0; i < 16; i++) {
  const d = sph(0.07 + (i % 3) * 0.025,
    mat(0x9fe4ff, { transparent: true, opacity: 0.95 }), 0, 0, 0, 8);
  d.castShadow = false; splash.add(d); splashDrops.push(d);
}
splash.visible = false; scene.add(splash);
const umbrella = new THREE.Group();
umbrella.add(cone(1.75, 0.7, mat(0xe53935, { flatShading: true }), 0, 0, 0, 14));
umbrella.add(cyl(0.06, 0.06, 2.6, mat(0x33404f), 0, -1.5, 0, 8));
umbrella.visible = false; scene.add(umbrella);
const rainbow = new THREE.Group();
[0xef5350, 0xff9800, 0xffeb3b, 0x66bb6a, 0x42a5f5, 0xab47bc].forEach((col, i) => {
  const arc = mesh(new THREE.TorusGeometry(15.5 - i * 0.8, 0.42, 8, 42, Math.PI),
    mat(col, { transparent: true, opacity: 0.75 }), 0, 0, -30, false);
  rainbow.add(arc);
});
rainbow.visible = false; scene.add(rainbow);
const sparkles = new THREE.Group();
for (let i = 0; i < 26; i++) {
  const s = sph(0.035 + rand() * 0.035, mat(0xffe082, { emissive: 0xffb300 }), 0, 0, 0, 8);
  s.userData = { a: rand() * Math.PI * 2, r: 0.8 + rand() * 2.2, sp: 0.7 + rand() * 1.4, ph: rand() * 6 };
  sparkles.add(s);
}
sparkles.visible = false; scene.add(sparkles);
// huellas brillantes (fx=huellas): rastro de pisadas de luz tras el
// heroe, color segun la emocion de la escena
const footprints = new THREE.Group();
const footMat = mat(0xffd94d, { emissive: 0xcc8f00, transparent: true, opacity: 0.92 });
for (let i = 0; i < 16; i++) {
  const f = mesh(new THREE.CircleGeometry(0.21, 14), footMat, 0, 0.06, 0, false);
  f.rotation.x = -Math.PI / 2; f.scale.set(0.75, 1.5, 1);
  f.userData.i = i; footprints.add(f);
}
footprints.visible = false; scene.add(footprints);
// puertas de ayer/hoy (fx=puerta): marco azul (ayer) y verde (hoy)
// flotando tras el heroe con brillo en el vano
const doorsFx = new THREE.Group();
[['ayer', 0x42a5f5, -2.6], ['hoy', 0x66bb6a, 2.6]].forEach(([label, col, x]) => {
  const d = new THREE.Group(); d.position.set(x, 0, -3.4);
  d.add(box(1.9, 3.6, 0.22, mat(col), 0, 1.8, 0));
  d.add(box(1.45, 3.15, 0.26, mat(0xfff3c4, { emissive: col }), 0, 1.62, 0.02));
  d.add(sph(0.11, mat(0xffc93c, { emissive: 0xcc8f00 }), 0.55, 1.6, 0.22, 10));
  const sign = box(1.5, 0.55, 0.1, mat(0xffffff, { map: textTexture(label.toUpperCase(), '#26324a', '#ffffff', 384, 140) }), 0, 3.95, 0.1);
  d.add(sign); doorsFx.add(d);
});
doorsFx.visible = false; scene.add(doorsFx);
// notas musicales (motif=cancion): la cancion personal se VE
const notesFx = new THREE.Group();
for (let i = 0; i < 7; i++) {
  const n = new THREE.Group();
  const head = sph(0.17, mat([0xef5350,0xffca28,0x42a5f5,0x66bb6a,0xab47bc][i % 5],
    { emissive: 0x555555 }), 0, 0, 0, 10);
  head.scale.set(1.25, 0.85, 0.7); n.add(head);
  n.add(cyl(0.035, 0.035, 0.62, mat(0x33404f), 0.19, 0.3, 0, 6));
  n.add(box(0.3, 0.16, 0.05, mat(0x33404f), 0.32, 0.58, 0));
  n.userData = { a: i / 7 * Math.PI * 2, ph: i * 0.9 };
  notesFx.add(n);
}
notesFx.visible = false; scene.add(notesFx);

const rainGeo = new THREE.BufferGeometry();
const RAIN = 900, rainPos = new Float32Array(RAIN * 3), rainSeed = [];
for (let i = 0; i < RAIN; i++) rainSeed.push({ x: (rand() - 0.5) * 34, z: -16 + rand() * 26, ph: rand() });
rainGeo.setAttribute('position', new THREE.BufferAttribute(rainPos, 3));
const rain = new THREE.Points(rainGeo, new THREE.PointsMaterial({
  color: 0xaadfff, size: 0.16, transparent: true, opacity: 0.8, depthWrite: false,
}));
rain.visible = false; scene.add(rain);
const snowGeo = new THREE.BufferGeometry();
const SNOW = 700, snowPos = new Float32Array(SNOW * 3), snowSeed = [];
for (let i = 0; i < SNOW; i++) snowSeed.push({ x: (rand() - 0.5) * 36, z: -18 + rand() * 28, ph: rand(), sw: rand() * 6 });
snowGeo.setAttribute('position', new THREE.BufferAttribute(snowPos, 3));
const snow = new THREE.Points(snowGeo, new THREE.PointsMaterial({
  color: 0xffffff, size: 0.2, transparent: true, opacity: 0.95, depthWrite: false,
}));
snow.visible = false; scene.add(snow);

// ------------------------------------------------------------ ambiente
const MOODS = {
  dia:      { top: 0x5db9ec, bot: 0xd8f2ff, fog: 0xbfe3f2, sun: 0xfff2d8, sunI: 2.4, hemiI: 0.95, sunPos: [14, 22, 10], ball: [34, 30, -55] },
  atardecer:{ top: 0x7a6ac8, bot: 0xffb27a, fog: 0xf2c49b, sun: 0xffb27a, sunI: 2.0, hemiI: 0.75, sunPos: [-18, 8, 6], ball: [-38, 7, -55] },
  noche:    { top: 0x24365e, bot: 0x5a6e9e, fog: 0x40527c, sun: 0xbcd4ff, sunI: 1.35, hemiI: 0.72, sunPos: [10, 20, 4], ball: [30, 34, -55] },
  tormenta: { top: 0x66798c, bot: 0xb4c4d0, fog: 0x93a5b2, sun: 0xd8e4ee, sunI: 1.75, hemiI: 0.88, sunPos: [8, 20, 6], ball: [34, 30, -70] },
  interior: { top: 0x8a7a6a, bot: 0xd8c8b0, fog: 0xcbb99e, sun: 0xffe8c8, sunI: 1.7, hemiI: 0.95, sunPos: [8, 16, 12], ball: [34, 30, -70] },
  nieve:    { top: 0x9fd4f2, bot: 0xeef8ff, fog: 0xdff2fc, sun: 0xffffff, sunI: 2.1, hemiI: 1.0, sunPos: [12, 20, 8], ball: [32, 28, -55] },
  sepia:    { top: 0xc8a878, bot: 0xf0dcb8, fog: 0xe2cda4, sun: 0xffe0b0, sunI: 1.9, hemiI: 0.85, sunPos: [14, 18, 8], ball: [34, 26, -55] },
};
function applyMood(setting) {
  const m = MOODS[setting] || MOODS.dia;
  skyUniforms.top.value.set(m.top); skyUniforms.bottom.value.set(m.bot);
  scene.fog.color.set(m.fog);
  sun.color.set(m.sun); sun.intensity = m.sunI; sun.position.set(...m.sunPos);
  hemi.intensity = m.hemiI;
  sunBall.position.set(...m.ball);
  sunBall.material.emissive.set(setting === 'noche' ? 0x8899bb : 0xffc93c);
  cloudMat.color.set(setting === 'tormenta' ? 0x8a97a3 : setting === 'noche' ? 0x5a6a8a : 0xffffff);
}

// ------------------------------------------------------------ coreografía
function poseReset(a) {
  const u = a.userData;
  a.rotation.set(0, 0, 0); a.position.y = 0;
  if (u.legL) { u.legL.rotation.set(0, 0, 0); u.legR.rotation.set(0, 0, 0); }
  if (u.armL) { u.armL.rotation.set(0, 0, 0.12); u.armR.rotation.set(0, 0, -0.12); }
  if (u.head) u.head.rotation.set(0, 0, 0);
  if (u.torso) u.torso.rotation.set(0, 0, 0);
}
function expression(a, expr, t) {
  const u = a.userData; if (!u.browL) return;
  const E = {
    neutral:   { brow: 0, browY: 0, mouth: 1, eye: 1 },
    feliz:     { brow: -0.25, browY: 0.03, mouth: 1.5, eye: 0.75 },
    riendo:    { brow: -0.35, browY: 0.05, mouth: 2.1, eye: 0.45 },
    enojado:   { brow: 0.55, browY: -0.05, mouth: 0.7, eye: 0.8 },
    triste:    { brow: -0.5, browY: 0.02, mouth: 0.55, eye: 0.85 },
    sorprendido:{ brow: -0.15, browY: 0.1, mouth: 2.4, eye: 1.45 },
    preguntando:{ brow: -0.4, browY: 0.07, mouth: 1.1, eye: 1.1 },
    miedo:     { brow: -0.55, browY: 0.09, mouth: 1.8, eye: 1.5 },
  }[expr] || { brow: 0, browY: 0, mouth: 1, eye: 1 };
  u.browL.rotation.z = E.brow; u.browR.rotation.z = -E.brow;
  const hs = 0.92 * u.u;
  u.browL.position.y = u.browR.position.y = hs * 0.76 + E.browY * u.u;
  u.eyeL.scale.y = u.eyeR.scale.y = E.eye;
  u.mouth.scale.set(E.mouth > 1.6 ? 0.75 : 1 + (E.mouth - 1) * 0.4, E.mouth, 1);
  u.tear.visible = expr === 'triste';
  u.qMark.visible = expr === 'preguntando';
  if (u.qMark.visible) u.qMark.position.y = Math.sin(t * 3.2) * 0.08;
  if (expr === 'triste' && u.head) u.head.rotation.x = 0.22;
  if (expr === 'miedo' && u.head) u.head.rotation.z = Math.sin(t * 22) * 0.03;
}
function walkPose(a, phase, amp = 1) {
  const u = a.userData; if (!u.legL) return;
  const s = Math.sin(phase);
  u.legL.rotation.x = s * 0.75 * amp; u.legR.rotation.x = -s * 0.75 * amp;
  u.armL.rotation.x = -s * 0.6 * amp; u.armR.rotation.x = s * 0.6 * amp;
  a.position.y = Math.abs(Math.cos(phase)) * 0.14 * amp;
}
function talkPose(a, t, amp = 1) {
  const u = a.userData; if (!u.armL) return;
  const w = Math.sin(t * 5.2) * amp;
  u.armL.rotation.x = -0.45 + w * 0.35; u.armR.rotation.x = -0.45 - w * 0.35;
  u.armL.rotation.z = 0.35; u.armR.rotation.z = -0.35;
  if (u.head) { u.head.rotation.z = Math.sin(t * 2.6) * 0.06; u.head.rotation.x = Math.sin(t * 3.9) * 0.05; }
  a.position.y = Math.abs(Math.sin(t * 5.2)) * 0.05;
}
const INDOOR = new Set(['salon', 'bus_interior', 'cocina', 'interior']);
function layout(cfg) {
  // posiciones base: héroe al centro-frente, demás en semicírculo
  const setName = cfg.set || 'calle';
  const indoor = INDOOR.has(setName);
  const fountainSetName = setName === 'plaza_fuente';
  const cz = fountainSetName ? 2.6 : indoor ? 0.6 : 0;
  const ids = [...new Set([cfg.speaker, ...(cfg.characters || [])])]
    .filter((id) => actors[id]);
  const heroId = cfg.speaker === 'fuente' ? null
    : (actors[cfg.speaker] ? cfg.speaker : ids[0]);
  const others = ids.filter((id) => id !== heroId);
  const pos = {};
  if (heroId) pos[heroId] = { x: 0, z: cz + (fountainSetName ? 1.6 : 0.8), yaw: 0.12 };
  others.forEach((id, i) => {
    const side = i % 2 === 0 ? -1 : 1;
    const row = Math.floor(i / 2);
    pos[id] = {
      x: side * ((fountainSetName ? 3.1 : 2.3) + row * 1.9),
      z: cz - 0.4 - row * 1.15 + (fountainSetName ? 1.2 : 0),
      yaw: -side * 0.38,
    };
  });
  // Chris y Luna en la plaza: frente a frente al centro, el resto
  // a los lados (también cuando hay más gente en la escena)
  if (fountainSetName && ids.includes('chris') && ids.includes('luna')) {
    pos.chris = { x: -0.78, z: 4.5, yaw: 0.5 };
    pos.luna = { x: 0.78, z: 4.5, yaw: -0.5 };
    ids.filter((id) => id !== 'chris' && id !== 'luna')
      .forEach((id, i) => {
        const side = i % 2 === 0 ? -1 : 1;
        pos[id] = { x: side * (3.4 + Math.floor(i / 2) * 1.9),
                    z: 3.1 - Math.floor(i / 2) * 1.1, yaw: -side * 0.38 };
      });
  }
  return { ids, heroId, pos, cz, indoor, fountainSetName };
}
// Ritual de la moneda (solo fx=moneda en la plaza de la fuente):
// quien pide se queda QUIETO frente a la fuente, lanza la moneda,
// la cámara la sigue girando, salpica en la pila y recién entonces
// primer plano de su cara mientras dice el deseo (voice_lead).
const RITUAL = { release: 0.5, land: 1.35, landPos: [0.3, 1.22, -1.5] };
const isRitual = (cfg, lay) => cfg.fx === 'moneda' && lay.fountainSetName && lay.heroId;
function ritualArm(local) { // ángulo del brazo que lanza
  if (local < 0.3) return lerp(-0.35, 0.65, smooth(local / 0.3));
  if (local < RITUAL.release)
    return lerp(0.65, -2.05, smooth((local - 0.3) / 0.2));
  if (local < 1.1) return lerp(-2.05, -0.7, smooth((local - 0.5) / 0.6));
  return lerp(-0.7, -0.85, smooth((local - 1.1) / 0.6));
}
function ritualHand(hero, base, local) {
  const u = hero.userData, L = u.H * 0.3 + 0.14 * u.u;
  const th = ritualArm(local);
  return [base.x + 0.66 * u.u, u.H * 0.73 - L * Math.cos(th),
          base.z - 0.6 - L * Math.sin(th)];
}
function coinAt(cfg, lay, local) {
  const hero = actors[lay.heroId], base = lay.pos[lay.heroId];
  if (local < RITUAL.release) return ritualHand(hero, base, local);
  const from = ritualHand(hero, base, RITUAL.release);
  const k = clamp01((local - RITUAL.release) / (RITUAL.land - RITUAL.release));
  const to = RITUAL.landPos;
  return [lerp(from[0], to[0], k),
          lerp(from[1], to[1], k) + 4 * 1.55 * k * (1 - k) -
            (local > RITUAL.land ? Math.min(0.3, (local - RITUAL.land) * 0.7) : 0),
          lerp(from[2], to[2], k)];
}
function actActor(a, id, cfg, t, p, isHero, base) {
  const u = a.userData;
  poseReset(a);
  a.position.x = base.x; a.position.z = base.z; a.rotation.y = base.yaw;
  const act = cfg.action || 'hablar';
  const speaking = cfg.speaker === id && cfg.talking;
  if (id === 'perro') {
    a.rotation.y = base.yaw + Math.PI / 2 - 0.4;
    const run = ['caminar', 'huir', 'rescatar', 'llegar', 'despedida'].includes(act);
    const flies = ['magia', 'rescatar', 'flotar'].includes(act);
    if (run) {
      const dir = act === 'despedida' ? 1 : -1;
      a.position.x = base.x + dir * (p - 0.5) * 7 * (isHero ? 1 : 0.4);
      u.legs.forEach((leg, i) => { leg.rotation.x = Math.sin(t * 13 + (i % 2) * Math.PI) * 0.8; });
      a.position.y = flies ? 1.55 + Math.sin(t * 3.2) * 0.22 : Math.abs(Math.sin(t * 13)) * 0.16;
    } else {
      a.position.y = flies ? 1.55 + Math.sin(t * 3.2) * 0.22
        : Math.abs(Math.sin(t * 4.4)) * (act === 'celebrar' ? 0.5 : 0.08);
      u.legs.forEach((leg) => { leg.rotation.x = 0; });
    }
    u.tail.rotation.y = Math.sin(t * 9) * 0.55;
    u.head.rotation.z = speaking ? Math.sin(t * 13) * 0.12 : Math.sin(t * 2) * 0.05;
    u.stars.visible = ['magia', 'rescatar', 'flotar'].includes(act);
    if (u.stars.visible) u.stars.children.forEach((st) => {
      const ang = st.userData.a + t * 2.4;
      st.position.set(Math.cos(ang) * 1.25, 1.5 + Math.sin(t * 3 + st.userData.a) * 0.4, Math.sin(ang) * 1.25);
    });
    return;
  }
  expression(a, isHero || speaking ? (cfg.expression || 'neutral') : 'neutral', t);
  const sp = isHero ? 1 : 0.55;
  if (isHero && cfg.fx === 'moneda' && cfg.set === 'plaza_fuente') {
    // QUIETO frente a la fuente: solo el brazo que lanza y la boca
    const local = t - (cfg.start || 0);
    a.position.set(base.x, 0, base.z - 0.6);
    a.rotation.y = 0.05;
    if (u.armR) { u.armR.rotation.x = ritualArm(local); u.armR.rotation.z = -0.18; }
    if (u.armL) {
      if (id === 'alcalde') { // él grita: brazo arriba, rompe el secreto
        u.armL.rotation.x = local < 1.1 ? -0.4 : -2.95; u.armL.rotation.z = 0.95;
      } else { // manos juntitas pidiendo, tras lanzar
        const k = smooth((local - 1.1) / 0.6);
        u.armL.rotation.x = lerp(-0.15, -0.85, k);
        u.armL.rotation.z = lerp(0.12, 0.45, k);
        if (u.armR && local > 1.1) u.armR.rotation.z = lerp(-0.18, -0.45, k);
      }
    }
    if (u.head) { // mira la moneda caer y luego a cámara al pedir
      u.head.rotation.x = local < RITUAL.land ? 0.14 : lerp(0.14, -0.04, smooth((local - RITUAL.land) / 0.5));
      u.head.rotation.y = Math.sin(Math.min(local, 1.4) * 1.4) * 0.1;
      u.head.rotation.z = 0;
    }
  } else
  switch (act) {
    case 'caminar': case 'llegar': case 'despedida': {
      const dir = act === 'despedida' ? -1 : 1;
      const from = act === 'llegar' ? -7.5 : -4.6, to = act === 'despedida' ? -7.5 : 0;
      if (isHero) {
        a.position.x = lerp(from * dir, base.x, smooth(p));
        a.position.z = base.z + (1 - smooth(p)) * 1.6;
        a.rotation.y = lerp(dir > 0 ? 0.85 : -0.85, base.yaw, smooth(p));
      }
      walkPose(a, t * 8.5, sp);
      break;
    }
    case 'huir': {
      a.position.x = base.x + (isHero ? (p - 0.25) * 9 : Math.sign(base.x || 1) * p * 3.5);
      a.rotation.y = isHero ? 1.15 : Math.sign(base.x || 1) * 0.9;
      walkPose(a, t * 13, 1.15);
      if (u.armL) { u.armL.rotation.x = -2.6 + Math.sin(t * 13) * 0.4; u.armR.rotation.x = -2.6 - Math.sin(t * 13) * 0.4; }
      break;
    }
    case 'saludar': case 'celebrar': {
      a.position.y = Math.abs(Math.sin(t * (act === 'celebrar' ? 7 : 4.6))) * (act === 'celebrar' ? 0.42 : 0.1);
      if (u.armR) { u.armR.rotation.z = -2.75; u.armR.rotation.x = Math.sin(t * 9) * 0.45; }
      if (act === 'celebrar' && u.armL) { u.armL.rotation.z = 2.75; u.armL.rotation.x = -Math.sin(t * 9) * 0.45; }
      break;
    }
    case 'senalar': {
      if (u.armR) { u.armR.rotation.x = -1.5; u.armR.rotation.z = -0.15; }
      if (u.head) u.head.rotation.y = 0.35;
      a.position.y = Math.abs(Math.sin(t * 3.4)) * 0.05;
      break;
    }
    case 'proteger': {
      if (isHero) {
        a.position.z = base.z + 1.1;
        if (u.armL) { u.armL.rotation.z = 1.45; u.armR.rotation.z = -1.45; }
        if (u.torso) u.torso.rotation.x = 0.14;
      } else {
        a.position.x = base.x * 0.72;
        if (u.head) u.head.rotation.x = 0.25;
      }
      break;
    }
    case 'caer': {
      if (isHero) {
        const k = smooth(clamp01((p - 0.25) / 0.3));
        a.rotation.x = -k * Math.PI / 2 * 0.94;
        a.position.y = k * 0.32;
        a.position.z = base.z - k * u.H * 0.42;
        if (u.armL) { u.armL.rotation.z = 0.9; u.armR.rotation.z = -0.9; }
      }
      break;
    }
    case 'rescatar': case 'magia': {
      a.position.y = Math.abs(Math.sin(t * 6)) * 0.22;
      if (u.armL) {
        u.armL.rotation.x = -2.9 + Math.sin(t * 7) * 0.3;
        u.armR.rotation.x = -2.9 - Math.sin(t * 7) * 0.3;
        u.armL.rotation.z = 0.5; u.armR.rotation.z = -0.5;
      }
      break;
    }
    case 'flotar': {
      // EN EL AIRE de verdad: alto sobre el suelo (sombra separada
      // abajo), balanceo suave, brazos nadando, piernas colgando.
      const indoorF = INDOOR.has(cfg.set);
      const alto = indoorF ? 0.95 : (isHero ? 1.75 : 1.3 + (Math.abs(base.x) % 3) * 0.22);
      const ph = t * 1.9 + base.x * 1.7;
      a.position.y = alto + Math.sin(ph) * 0.18;
      a.position.x = base.x + Math.sin(ph * 0.6) * 0.22;
      a.rotation.z = Math.sin(ph * 0.8) * 0.09;
      a.rotation.x = 0.13 + Math.sin(ph) * 0.05;
      if (u.armL) {
        u.armL.rotation.z = 1.95 + Math.sin(ph * 1.6) * 0.35;
        u.armR.rotation.z = -1.95 - Math.cos(ph * 1.6) * 0.35;
        u.armL.rotation.x = Math.sin(ph * 1.6) * 0.55;
        u.armR.rotation.x = -Math.sin(ph * 1.6) * 0.55;
      }
      if (u.legL) {
        u.legL.rotation.x = 0.35 + Math.sin(ph * 2.1) * 0.4;
        u.legR.rotation.x = 0.35 - Math.sin(ph * 2.1) * 0.4;
        u.legL.rotation.z = 0.14; u.legR.rotation.z = -0.14;
      }
      if (u.head) u.head.rotation.z = Math.sin(ph * 0.9) * 0.07;
      break;
    }
    case 'tocar': { // Chris rasguea: mano derecha en circulos, cabeza al ritmo
      if (u.armR) { u.armR.rotation.x = -0.85 + Math.sin(t * 10) * 0.35; u.armR.rotation.z = -0.55; }
      if (u.armL) { u.armL.rotation.x = -1.15; u.armL.rotation.z = 0.85; }
      if (u.head) { u.head.rotation.z = Math.sin(t * 5) * 0.1; u.head.rotation.x = 0.12; }
      a.position.y = Math.abs(Math.sin(t * 5)) * 0.09;
      break;
    }
    case 'leer': {
      if (u.armL) { u.armL.rotation.x = -0.95; u.armR.rotation.x = -0.95; u.armL.rotation.z = 0.4; u.armR.rotation.z = -0.4; }
      if (u.head) u.head.rotation.x = 0.34 + Math.sin(t * 1.8) * 0.05;
      break;
    }
    case 'tienda': case 'bosque': case 'atardecer': case 'grupo': case 'hablar': default: {
      if (speaking || (isHero && cfg.speaker !== 'narrador' && cfg.speaker !== 'fuente'))
        talkPose(a, t + base.x, isHero ? 1 : 0.5);
      else {
        a.position.y = Math.abs(Math.sin(t * 2.2 + base.x * 2)) * 0.045;
        if (u.head) u.head.rotation.y = Math.sin(t * 0.9 + base.x) * 0.16;
        if (act === 'grupo' && u.armR) u.armR.rotation.z = -0.5 + Math.sin(t * 3 + base.x) * 0.2;
      }
      break;
    }
  }
  // boca al hablar
  if (u.mouth) {
    const base2 = u.mouth.scale.y;
    u.mouth.scale.y = speaking
      ? base2 * (0.55 + 0.75 * Math.abs(Math.sin(t * 11.5) * Math.sin(t * 4.7 + 1)))
      : base2;
  }
}

// ------------------------------------------------------------ cámara
function cameraFor(cfg, lay, t, local, dur) {
  if (isRitual(cfg, lay)) {
    // plano medio quieto -> moneda girando (cámara pegada) ->
    // salpicadura -> primer plano de la cara con zoom suave
    const hero = actors[lay.heroId], base = lay.pos[lay.heroId];
    const H = hero.userData.H, hz = base.z - 0.6;
    const coin = coinAt(cfg, lay, local);
    const dist = clamp(1.75 * H, 3.2, 4.8);
    const zoom = lerp(1, 0.8, smooth((local - 1.85) / Math.max(dur - 1.85, 0.1)));
    const A = { pos: [2.5, 2.15, hz + 5.4], look: [-0.2, 1.7, hz - 1.4] };
    const B = { pos: [coin[0] + 2.4, coin[1] + 1.05, coin[2] + 3.9], look: coin };
    const C2 = { pos: [3.2, 2.3, 0.7], look: RITUAL.landPos };
    const D = { pos: [base.x + 0.55, H * 0.92, hz + dist * zoom],
                look: [base.x, H * 0.8, hz] };
    const mix = (a, b, k) => ({
      pos: a.pos.map((v, i) => lerp(v, b.pos[i], k)),
      look: a.look.map((v, i) => lerp(v, b.look[i], k)) });
    let shot;
    if (local < 0.45) shot = A;
    else if (local < 0.78) shot = mix(A, B, smooth((local - 0.45) / 0.33));
    else if (local < 1.28) shot = B;
    else if (local < 1.58) shot = mix(B, C2, smooth((local - 1.28) / 0.3));
    else if (local < 1.9) shot = mix(C2, D, smooth((local - 1.58) / 0.32));
    else shot = D;
    camera.position.set(...shot.pos);
    camera.lookAt(...shot.look);
    return 'ritual-moneda';
  }
  const shotLen = 2.3;
  const shot = Math.floor(local / shotLen);
  const sp = clamp01((local - shot * shotLen) / shotLen);
  const e = smooth(sp);
  const hero = lay.heroId ? actors[lay.heroId] : null;
  const hx = hero ? hero.position.x : 0;
  const hz = hero ? hero.position.z : lay.cz;
  const hh = hero ? hero.userData.H : 2.6;
  const indoor = lay.indoor;
  const fz = -2.5; // fuente
  const patterns = indoor ? {
    cenital:   { pos: [hx * 0.4, 6.8, hz + 6.4], look: [hx * 0.5, 0.8, hz - 1.5] },
    primer:    { pos: [hx + 1.5, hh * 0.92 + 0.4, hz + 6.6], look: [hx, hh * 0.7, hz] },
    medio:     { pos: [hx - 2.6, 3.0, hz + 7.6], look: [hx * 0.7, 1.6, hz - 0.6] },
    general:   { pos: [0, 4.6, hz + 9.6], look: [0, 1.8, hz - 2] },
    contra:    { pos: [hx + 2.2, 1.2, hz + 7.2], look: [hx * 0.6, hh + 1.2, hz - 2.5] },
    lateral:   { pos: [hx + 5.6, 3.1, hz + 3.2], look: [hx, 1.7, hz] },
    seguimiento:{ pos: [hx - 3.8, 3.3, hz + 7.0], look: [hx, 1.7, hz] },
    fuente:    { pos: [3.4, 4.4, fz + 10.5], look: [0, 3.1, fz] },
    torre:     { pos: [-4.5, 2.2, 8.5], look: [0, 9.5, -19] },
  } : {
    cenital:   { pos: [hx * 0.4, 12.5, hz + 10.5], look: [hx * 0.5, 0.6, hz - 2] },
    primer:    { pos: [hx + 1.9, hh * 0.92 + 0.55, hz + 7.8], look: [hx, hh * 0.7, hz] },
    medio:     { pos: [hx - 3.6, 3.3, hz + 10.6], look: [hx * 0.7, 1.7, hz - 0.6] },
    general:   { pos: [0, 5.8, hz + 16.5], look: [0, 1.9, hz - 2.2] },
    contra:    { pos: [hx + 2.8, 1.2, hz + 9.6], look: [hx * 0.6, hh + 1.7, hz - 3] },
    lateral:   { pos: [hx + 9.4, 3.6, hz + 4.6], look: [hx, 1.8, hz] },
    seguimiento:{ pos: [hx - 5.0, 3.8, hz + 9.4], look: [hx, 1.8, hz] },
    fuente:    { pos: [3.4, 4.4, fz + 10.5], look: [0, 3.1, fz] },
    torre:     { pos: [-4.5, 2.2, 8.5], look: [0, 9.5, -19] },
  };
  let order;
  const act = cfg.action || 'hablar';
  if (lay.fountainSetName) {
    const pair = lay.ids.includes('tomas') && lay.ids.includes('luna');
    if (cfg.motif === 'reloj')
      order = cfg.speaker === 'fuente'
        ? ['torre', 'fuente', 'primer', 'general']
        : ['medio', 'torre', 'primer', 'general'];
    else if (pair) order = cfg.fx === 'corazon'
      ? ['medio', 'cenital', 'primer', 'general']
      : ['medio', 'general', 'primer', 'cenital'];
    else if (cfg.speaker === 'fuente')
      order = ['fuente', 'cenital', 'general', 'primer'];
    else order = ['medio', 'fuente', 'primer', 'general', 'contra'];
  } else if (['caminar', 'llegar', 'huir', 'despedida', 'rescatar'].includes(act)) {
    order = ['seguimiento', 'lateral', 'primer', 'general', 'contra'];
  } else if (act === 'flotar') {
    order = ['general', 'medio', 'lateral', 'contra'];
    for (const k of order) { patterns[k].look[1] += 1.15; }
  } else if (act === 'celebrar' || act === 'grupo') {
    order = ['general', 'cenital', 'medio', 'primer', 'contra'];
  } else if (act === 'leer') {
    order = ['primer', 'medio', 'contra', 'general'];
  } else {
    order = ['medio', 'primer', 'general', 'lateral', 'contra'];
  }
  if (indoor) order = order.filter((n) => n !== 'cenital' && n !== 'torre');
  if (cfg.set === 'bus_interior') {
    for (const k of Object.keys(patterns)) {
      patterns[k].pos[0] = clamp(patterns[k].pos[0], -2.7, 2.7);
      patterns[k].pos[1] = clamp(patterns[k].pos[1], 1.4, 4.6);
      patterns[k].pos[2] = clamp(patterns[k].pos[2], hz + 4.6, hz + 7.0);
    }
  } else if (indoor) {
    for (const k of Object.keys(patterns)) {
      patterns[k].pos[0] = clamp(patterns[k].pos[0], -6.4, 6.4);
      patterns[k].pos[2] = Math.min(patterns[k].pos[2], hz + 8.6);
    }
  }
  const name = order[(shot + (lay.fountainSetName ? 0 : (cfg.index || 0))) % order.length];
  const s = patterns[name] || patterns.medio;
  // dolly/paneo suave dentro de la toma
  const dolly = name === 'primer' || name === 'fuente' ? -0.85 : name === 'cenital' ? -1.6 : -0.55;
  camera.position.set(
    s.pos[0] + Math.sin(e * Math.PI) * 0.35,
    s.pos[1] + e * (name === 'cenital' ? -1.2 : 0.22),
    s.pos[2] + e * dolly,
  );
  camera.lookAt(s.look[0], s.look[1], s.look[2]);
  return name;
}

// ------------------------------------------------------------ subtítulos / overlays
const el = (id) => document.getElementById(id);
const subsEl = el('subs'), speakerEl = el('speaker'), lineEl = el('line');
const titleEl = el('title'), partEl = el('part'), sfxEl = el('sfx');
const bookEl = el('book'), bookTitleEl = el('book-title'), bookTextEl = el('book-text');
const signEl = el('sign'), phraseEl = el('phrase');
let lastSubKey = '';
function keywordOf(text) {
  const words = text.replace(/[¡!¿?.,;:«»"“”]/g, '').split(/\s+/).filter((w) => w.length >= 5);
  return words.sort((a, b) => b.length - a.length)[0] || '';
}
function updateSubs(cfg, local) {
  const text = cfg.text || '';
  const key = cfg.index + '|' + text;
  if (key !== lastSubKey) {
    lastSubKey = key;
    const kw = keywordOf(text).toLowerCase();
    lineEl.innerHTML = text.split(/\s+/).map((w) => {
      const clean = w.replace(/[¡!¿?.,;:«»"“”]/g, '').toLowerCase();
      const cls = clean === kw && kw ? 'word kw' : 'word';
      return `<span class="${cls}">${w}</span>`;
    }).join(' ');
    speakerEl.textContent = LABEL[cfg.speaker] || cfg.speaker;
    speakerEl.style.background = CHIP[cfg.speaker] || '#ffd94d';
    subsEl.style.display = text ? 'block' : 'none';
  }
  const words = lineEl.children;
  const prog = clamp01((local - (cfg.voice_start - cfg.start)) / Math.max(cfg.voice_duration || 1, 0.1));
  const on = Math.floor(prog * words.length) + (prog > 0 ? 1 : 0);
  for (let i = 0; i < words.length; i++) words[i].classList.toggle('on', i < on);
}

// ------------------------------------------------------------ frame
function sceneAt(t) {
  for (const cfg of SCENES) if (t < cfg.start + cfg.duration) return cfg;
  return SCENES[SCENES.length - 1];
}
window.renderFrame = function (t) {
  const cfg = sceneAt(t) || { speaker: 'narrador', text: '', action: 'hablar', set: 'calle',
    setting: 'dia', characters: [], start: 0, duration: 1, voice_start: 0, voice_duration: 1, index: 0 };
  const local = t - cfg.start;
  const p = clamp01(local / Math.max(cfg.duration, 0.01));
  cfg.talking = local >= (cfg.voice_start - cfg.start) &&
    local <= (cfg.voice_start - cfg.start) + (cfg.voice_duration || 0);
  applyMood(cfg.setting || 'dia');
  const setName = SETS[cfg.set] ? cfg.set : (cfg.setting === 'interior' ? 'interior' : 'calle');
  for (const [name, g] of Object.entries(SETS)) g.visible = (g === SETS[setName]);
  clouds.forEach((c, i) => { c.position.x += 0; c.position.x = -45 + ((i * 13 + t * 0.55) % 95); });
  const lay = layout({ ...cfg, set: setName });
  for (const [id, a] of Object.entries(actors)) {
    a.visible = lay.ids.includes(id);
    if (a.visible) actActor(a, id, cfg, t, p, id === lay.heroId, lay.pos[id]);
  }
  // monstruo solo si el guion lo nombra en huir/proteger tenso
  const monsterOn = ['huir', 'proteger'].includes(cfg.action) && cfg.mood === 'tenso' &&
    /monstruo|criatura|bestia/.test((cfg.text || '').toLowerCase());
  monster.visible = monsterOn;
  if (monsterOn) {
    monster.position.set(2.2, Math.abs(Math.sin(t * 6)) * 0.22, lerp(-9, -4.5, smooth(p)));
    monster.rotation.y = 0.15;
    monster.userData.mouth.scale.y = 1 + Math.abs(Math.sin(t * 4)) * 1.6;
  }
  // fuente animada
  const fu = fountain.userData;
  const dry = cfg.dry !== undefined
    ? lerp(cfg.dry, cfg.dry_end !== undefined ? cfg.dry_end : cfg.dry, smooth(p))
    : (cfg.fx === 'seca' ? smooth(p) : 0);
  fu.waterUniforms.uTime.value = t;
  fu.waterUniforms.uDry.value = dry;
  fu.water.visible = dry < 0.92;
  fu.water.position.y = 1.18 - dry * 0.38;
  fu.jets.visible = dry < 0.78;
  fu.jets.material.opacity = 0.85 * (1 - dry);
  if (chanMat) chanMat.opacity = 0.85 * (1 - dry * 0.9);
  const clockH = cfg.clock !== undefined
    ? lerp(cfg.clock, cfg.clock_end !== undefined ? cfg.clock_end : cfg.clock, smooth(p))
    : 4.92;
  if (clockHour) clockHour.rotation.z = -(clockH % 12) / 12 * Math.PI * 2;
  if (clockMin) clockMin.rotation.z = -(clockH % 1) * Math.PI * 2;
  fu.heart.visible = cfg.fx === 'corazon';
  fu.fishes.forEach((f) => {
    const a = t * f.userData.sp + f.userData.ph;
    f.position.set(Math.cos(a) * f.userData.r, 0.95 + Math.sin(t * 2 + f.userData.ph) * 0.07, Math.sin(a) * f.userData.r);
    f.rotation.y = -a;
    f.visible = dry < 0.62;
  });
  if (fu.jets.visible) {
    fu.jetSeed.forEach((s, i) => {
      const k = (t * s.sp + s.ph) % 1;
      const r = s.r + k * 2.1;
      fu.jetPos[i * 3] = Math.cos(s.a) * r;
      fu.jetPos[i * 3 + 1] = 4.55 + Math.sin(k * Math.PI) * 1.5 - k * k * 3.4;
      fu.jetPos[i * 3 + 2] = Math.sin(s.a) * r;
    });
    fu.jets.geometry.attributes.position.needsUpdate = true;
  }
  const fuenteTalking = cfg.speaker === 'fuente' && cfg.talking;
  fu.head.rotation.z = Math.sin(t * 1.7) * 0.045;
  fu.head.rotation.x = dry > 0.5 ? 0.3 : Math.sin(t * 2.3) * 0.04;
  fu.mouth.scale.y = fuenteTalking ? 0.7 + Math.abs(Math.sin(t * 10.5)) * 1.5 : 1;
  fu.arms[0].rotation.z = -0.5 - (cfg.action === 'celebrar' ? 1.9 + Math.sin(t * 8) * 0.3 : Math.sin(t * 2) * 0.14);
  fu.arms[1].rotation.z = 0.5 + (cfg.action === 'celebrar' ? 1.9 - Math.sin(t * 8) * 0.3 : Math.cos(t * 2) * 0.14);
  // fx
  coinFx.visible = cfg.fx === 'moneda' && local < 1.95;
  if (coinFx.visible && isRitual(cfg, lay)) {
    const cp = coinAt(cfg, lay, local);
    coinFx.position.set(...cp);
    if (local < RITUAL.release) {
      coinFx.rotation.set(Math.PI / 2, 0, 0); coinFx.scale.setScalar(1);
    } else if (local < RITUAL.land) { // girando en primer plano
      coinFx.rotation.set(Math.PI / 2 + (local - RITUAL.release) * 17, 0, 0.4);
      coinFx.scale.setScalar(1.1);
    } else { // se hunde en la pila
      coinFx.rotation.set(Math.PI / 2, 0, 0.2);
      coinFx.scale.setScalar(lerp(1.2, 0.65, clamp01((local - RITUAL.land) / 0.5)));
    }
  } else if (coinFx.visible) {
    const k = clamp01(p * 1.6);
    coinFx.position.set(0.9, lerp(6.2, 1.25, k * k), 0.6);
    coinFx.rotation.set(t * 7, t * 5, 0); coinFx.scale.setScalar(1);
  }
  const splashing = isRitual(cfg, lay) &&
    local >= RITUAL.land && local < RITUAL.land + 0.55;
  splash.visible = splashing;
  if (splashing) {
    const k = (local - RITUAL.land) / 0.55;
    splash.position.set(RITUAL.landPos[0], 1.24 - dry * 0.3, RITUAL.landPos[2]);
    splashRing.scale.setScalar(0.4 + k * 2.4);
    splashRing.material.opacity = 0.9 * (1 - k);
    splashDrops.forEach((d, i) => {
      const a = i / splashDrops.length * Math.PI * 2;
      const r = 0.18 + k * 0.75;
      d.position.set(Math.cos(a) * r, Math.sin(k * Math.PI) * (0.55 + (i % 4) * 0.14),
        Math.sin(a) * r);
      d.material.opacity = 0.95 * (1 - k * 0.7);
    });
  }
  const raining = cfg.fx === 'lluvia' || cfg.setting === 'tormenta';
  rain.visible = raining;
  if (raining) {
    rainSeed.forEach((s, i) => {
      rainPos[i * 3] = s.x + Math.sin(t + s.ph * 9) * 0.3;
      rainPos[i * 3 + 1] = 15 - ((t * 11 + s.ph * 15) % 15);
      rainPos[i * 3 + 2] = s.z;
    });
    rain.geometry.attributes.position.needsUpdate = true;
  }
  snow.visible = cfg.setting === 'nieve';
  if (snow.visible) {
    snowSeed.forEach((s, i) => {
      snowPos[i * 3] = s.x + Math.sin(t * 0.9 + s.sw) * 0.8;
      snowPos[i * 3 + 1] = 14 - ((t * 1.7 + s.ph * 14) % 14);
      snowPos[i * 3 + 2] = s.z;
    });
    snow.geometry.attributes.position.needsUpdate = true;
  }
  rainbow.visible = cfg.fx === 'arcoiris';
  umbrella.visible = cfg.fx === 'paraguas';
  if (umbrella.visible) {
    const pair = lay.ids.includes('tomas') && lay.ids.includes('luna');
    const pts = (pair ? ['tomas', 'luna'] : lay.ids).map((id) => lay.pos[id]);
    const ux = pts.reduce((a, q) => a + q.x, 0) / Math.max(pts.length, 1);
    const uz = pts.reduce((a, q) => a + q.z, 0) / Math.max(pts.length, 1);
    const uh = Math.max(...(pair ? ['tomas', 'luna'] : lay.ids)
      .map((id) => actors[id].userData.H), 2.4);
    umbrella.position.set(ux, uh + 1.75, uz);
    umbrella.rotation.z = Math.sin(t * 2.2) * 0.07;
  }
  sparkles.visible = ['magia', 'rescatar', 'flotar'].includes(cfg.action) || cfg.motif === 'brillo';
  if (sparkles.visible) {
    const hero = lay.heroId ? actors[lay.heroId] : null;
    const cx = hero ? hero.position.x : 0, cz2 = hero ? hero.position.z : lay.cz;
    sparkles.children.forEach((s) => {
      const a = s.userData.a + t * s.userData.sp;
      s.position.set(cx + Math.cos(a) * s.userData.r,
        1 + ((t * 0.7 + s.userData.ph) % 2.6), cz2 + Math.sin(a) * s.userData.r);
    });
  }
  if (isRitual(cfg, lay) && local >= RITUAL.release && local < RITUAL.land) {
    sparkles.visible = true;
    const cp = coinAt(cfg, lay, local);
    sparkles.children.forEach((sp2, i) => {
      const a = sp2.userData.a + t * 6;
      sp2.position.set(cp[0] + Math.cos(a) * 0.42,
        cp[1] + Math.sin(a * 1.3) * 0.3 - i * 0.01,
        cp[2] + Math.sin(a) * 0.42);
    });
  }

  // fx de historia: huellas / puertas / notas
  footprints.visible = cfg.fx === 'huellas';
  if (footprints.visible) {
    const col = cfg.expression === 'enojado' ? 0xef5350
      : cfg.expression === 'triste' ? 0x42a5f5
      : cfg.expression === 'miedo' ? 0xba68c8
      : { alegre: 0xffd94d, triste: 0x42a5f5, tenso: 0xba68c8,
        esperanza: 0xffc93c, neutro: 0xfff59d }[cfg.mood] || 0xffd94d;
    footMat.color.set(col); footMat.emissive.set(col);
    const hero = lay.heroId ? actors[lay.heroId] : null;
    const hx2 = hero ? hero.position.x : 0, hz2 = hero ? hero.position.z : lay.cz;
    footprints.children.forEach((f) => {
      const i = f.userData.i;
      f.position.set(hx2 + (i % 2 ? 0.34 : -0.34) + Math.sin(i * 0.7) * 0.22,
        0.06, hz2 + 0.9 - i * 0.72);
      const pulse = 0.8 + 0.35 * Math.sin(t * 4 - i * 0.8);
      f.scale.set(0.75 * pulse, 1.5 * pulse, 1);
    });
  }
  doorsFx.visible = cfg.fx === 'puerta';
  if (doorsFx.visible) {
    const hero = lay.heroId ? actors[lay.heroId] : null;
    doorsFx.position.set(hero ? hero.position.x * 0.4 : 0,
      Math.sin(t * 1.6) * 0.08, lay.cz - 0.5);
    doorsFx.children.forEach((d, i) => {
      d.rotation.y = Math.sin(t * 0.9 + i * 2.4) * 0.16 + (i ? -0.22 : 0.22);
    });
  }
  notesFx.visible = cfg.motif === 'cancion';
  if (notesFx.visible) {
    const hero = lay.heroId ? actors[lay.heroId] : null;
    const cx2 = hero ? hero.position.x : 0, cz3 = hero ? hero.position.z : lay.cz;
    const hh2 = hero ? hero.userData.H : 2.4;
    notesFx.children.forEach((n) => {
      const a = n.userData.a + t * 1.15;
      n.position.set(cx2 + Math.cos(a) * 1.55,
        hh2 * 0.82 + Math.sin(t * 2.3 + n.userData.ph) * 0.42,
        cz3 + Math.sin(a) * 1.1);
      n.rotation.y = -a;
    });
  }
  cameraFor(cfg, lay, t, local, cfg.duration);
  // overlays
  updateSubs(cfg, local);
  const first = cfg.index === 0, last = cfg.index === SCENES.length - 1;
  titleEl.style.opacity = first && STORY.title_card ? String(clamp01(1 - Math.max(0, p - 0.72) / 0.28)) : '0';
  if (first && STORY.title_card && titleEl.dataset.set !== '1') {
    titleEl.textContent = STORY.title_card; titleEl.dataset.set = '1';
  }
  partEl.style.opacity = last && STORY.part ? '1' : '0';
  if (last && STORY.part) partEl.textContent = `PARTE ${STORY.part}`;
  if (cfg.sfx) {
    const sp2 = clamp01(local / Math.max(cfg.duration, 0.01));
    sfxEl.textContent = cfg.sfx;
    sfxEl.style.opacity = sp2 < 0.75 ? '1' : '0';
    const pop = 0.6 + smooth(clamp01(sp2 * 4)) * 0.55;
    sfxEl.style.transform = `translate(-50%,-50%) scale(${pop}) rotate(-4deg)`;
  } else sfxEl.style.opacity = '0';
  if (cfg.book) {
    bookEl.style.display = 'block';
    bookTitleEl.textContent = cfg.book_title || 'El libro del pueblo';
    bookTextEl.textContent = cfg.book;
    bookEl.style.opacity = String(clamp01(p * 5) * clamp01((1 - p) * 5 + 0.2));
  } else bookEl.style.display = 'none';
  if (cfg.prop && !cfg.book) {
    signEl.style.display = 'block';
    signEl.textContent = cfg.prop;
    signEl.style.opacity = String(clamp01(p * 4));
  } else signEl.style.display = 'none';
  const rule = STORY.phrase_rule;
  const phraseOn = rule && cfg.speaker !== 'narrador' && cfg.speaker !== 'perro' &&
    cfg.speaker !== rule.protagonist &&
    cfg.text.replace(/[¡!¿?.,\s]/g, '').toLowerCase() ===
      (rule.phrase || '').replace(/[¡!¿?.,\s]/g, '').toLowerCase();
  if (phraseOn) {
    phraseEl.style.display = 'block';
    phraseEl.textContent = cfg.text;
    const pop = 0.7 + smooth(clamp01(local * 3.2)) * 0.45;
    phraseEl.style.transform = `translate(-50%,0) scale(${pop})`;
    phraseEl.style.opacity = String(clamp01((cfg.duration - local) * 2.2));
  } else phraseEl.style.display = 'none';
  renderer.render(scene, camera);
};
window.__ready = true;
window.renderFrame(0);
