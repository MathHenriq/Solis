// O escritório ao vivo: a luz do prédio vem pronta (assada no Blender); os agentes são iluminados na hora.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

// Blender (x, y, z) → three (x, z, -y)
const V = (x, y, z = 0) => new THREE.Vector3(x, z, -y);

const AGENTES = {
  manager: { nome: 'Manager', cargo: 'Gerente', cor: '#f0ab33', posto: { p: [-1.15, 4.6], r: -105, pose: 'pe' }, descanso: { p: [-1.15, 4.6], r: 200 } },
  atlas: { nome: 'Atlas', cargo: 'Pesquisador', cor: '#3f82f2', posto: { p: [-5.5, 3.95], r: 180, pose: 'sentado', porta: [-4.35, 4.0] }, descanso: { p: [5.24, -3.33], r: 180, pose: 'sentado', porta: [5.1, -3.95] } },
  nexus: { nome: 'Nexus', cargo: 'Desenvolvedor', cor: '#8f5cf5', posto: { p: [-5.98, -2.6], r: 90, pose: 'sentado', porta: [-5.2, -2.0] }, descanso: { p: [6.75, -5.35], r: 215 } },
  athena: { nome: 'Athena', cargo: 'Documentadora', cor: '#26b586', posto: { p: [5.98, 3.3], r: -90, pose: 'sentado', porta: [5.2, 2.5] }, descanso: { p: [6.16, -3.33], r: 180, pose: 'sentado', porta: [6.3, -3.95] } },
  sentinel: { nome: 'Sentinel', cargo: 'Revisor', cor: '#ee5a4d', posto: { p: [5.7, -0.45], r: 0, pose: 'pe' }, descanso: { p: [3.75, -3.35], r: 205 } },
};
const TELAS = { atlas: [-5.5, 3.2, 1.6], nexus: [-6.8, -2.6, 1.7], athena: [6.6, 3.3, 1.2], sentinel: [7.0, -0.4, 1.9], manager: [0.2, 5.97, 0.8] };

// Por onde se anda: os cruzamentos e as portas do prédio.
const NOS = { a: [-3.35, 1.95], b: [-1.6, 1.75], c: [0.6, 1.2], d: [2.35, 1.75], e: [3.75, 1.75], f: [3.35, 0.1], g: [3.3, -1.5], h: [3.45, -3.6], i: [2.5, -4.3], j: [0.3, -5.0], k: [-2.0, -4.0], l: [-2.05, -1.3], m: [-3.4, -1.3], n: [-1.5, 0.0], o: [-1.7, 3.6], q: [-3.4, 0.1] };
const LIG = 'ab bc cd de cf df ef fg gh hi ij jk kl lm ln nc nb qa qm qn fc bo ga'.split(' ').filter((x) => x !== 'ga');
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
function caminho(de, ate) {
  const perto = (p) => Object.keys(NOS).sort((x, y) => dist(NOS[x], p) - dist(NOS[y], p))[0];
  if (dist(de, ate) < 1.2) return [ate];
  const [s, t] = [perto(de), perto(ate)], d = { [s]: 0 }, veio = {}, fila = new Set(Object.keys(NOS));
  while (fila.size) {
    const u = [...fila].sort((x, y) => (d[x] ?? 1e9) - (d[y] ?? 1e9))[0];
    fila.delete(u);
    if (u === t) break;
    for (const l of LIG) if (l.includes(u)) { const v = l.replace(u, ''), n = (d[u] ?? 1e9) + dist(NOS[u], NOS[v]); if (n < (d[v] ?? 1e9)) { d[v] = n; veio[v] = u; } }
  }
  const r = [t]; while (veio[r[0]]) r.unshift(veio[r[0]]);
  return [...r.map((x) => NOS[x]), ate];
}

async function baixar(lista, aoAndar) {
  const total = lista.reduce((s, f) => s + f[1], 0); let foi = 0; const r = {};
  await Promise.all(lista.map(async ([nome]) => {
    const resp = await fetch(nome); if (!resp.ok) throw new Error(nome + ' ' + resp.status);
    const l = resp.body.getReader(), p = [];
    for (;;) { const { done, value } = await l.read(); if (done) break; p.push(value); foi += value.length; aoAndar(Math.min(1, foi / total), foi); }
    r[nome] = new Blob(p);
  }));
  return r;
}

export async function abrir(palco, { arquivos, aoAndar, aoMudar, aoMedir }) {
  const B = await baixar(arquivos, aoAndar);
  const gl = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  gl.toneMapping = THREE.NeutralToneMapping; gl.toneMappingExposure = 0.92; gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.VSMShadowMap;
  palco.prepend(gl.domElement);
  const cena = new THREE.Scene(), cam = new THREE.OrthographicCamera(-10, 10, 7, -7, 0.1, 200);
  const az = THREE.MathUtils.degToRad(45), el = THREE.MathUtils.degToRad(35.264);
  const alvo = new THREE.Vector3(0, 0.35, 0);
  cam.position.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(50).add(alvo);
  const orb = new OrbitControls(cam, gl.domElement);
  orb.target.copy(alvo); orb.enableDamping = true; orb.dampingFactor = 0.12; orb.minAzimuthAngle = az - 0.55; orb.maxAzimuthAngle = az + 0.55; orb.minPolarAngle = 0.55; orb.maxPolarAngle = 1.2; orb.minZoom = 0.8; orb.maxZoom = 4.5; orb.enableZoom = false; orb.screenSpacePanning = true;
  palco.addEventListener('wheel', (e) => { if (!e.ctrlKey && !palco.contains(document.activeElement)) return; e.preventDefault(); cam.zoom = THREE.MathUtils.clamp(cam.zoom * Math.exp(-e.deltaY * 0.0012), 0.8, 4.5); cam.updateProjectionMatrix(); acorda(); }, { passive: false });
  orb.addEventListener('change', () => acorda());

  const cor = async (nome) => { const t = new THREE.Texture(await createImageBitmap(B[nome], { colorSpaceConversion: 'none' })); t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; t.anisotropy = 8; t.needsUpdate = true; return t; };
  const noite = { value: 0 };
  const assado = async (n) => {
    const [d, k] = await Promise.all([cor(`vivo/${n}-dia.webp`), cor(`vivo/${n}-noite.webp`)]);
    const m = new THREE.MeshBasicMaterial({ map: d, toneMapped: false });
    m.onBeforeCompile = (s) => { s.uniforms.mapaN = { value: k }; s.uniforms.noite = noite; s.fragmentShader = 'uniform sampler2D mapaN;uniform float noite;\n' + s.fragmentShader.replace('#include <map_fragment>', 'diffuseColor *= mix(texture2D(map, vMapUv), texture2D(mapaN, vMapUv), noite);'); };
    return m;
  };
  const ler = async (n) => new GLTFLoader().parseAsync(await B[n].arrayBuffer(), '');
  const [predio, gente, mFixo, mFundo] = await Promise.all([ler('vivo/predio.glb'), ler('vivo/gente.glb'), assado('fixo'), assado('fundo')]);
  const imagens = { tela_codigo: 'codigo', tela_term: 'terminal', tela_graf: 'grafico', tela_web: 'web', tela_doc: 'doc', tela_ok: 'ok', tela_missoes: 'missoes', quadro: 'quadro', arte1: 'arte1' };
  const tex = {}; await Promise.all(Object.entries(imagens).map(async ([k, f]) => { tex[k] = await cor(`vivo/${f}.webp`); }));
  const telas = [], quadros = [], ceus = [];
  predio.scene.updateMatrixWorld(true);
  predio.scene.traverse((o) => {
    if (!o.isMesh) return;
    const n = o.material.name.replace(/^i_/, '');
    if (n.startsWith('vidro')) { o.material = new THREE.MeshBasicMaterial({ color: '#cfe6ea', transparent: true, opacity: 0.13, depthWrite: false, side: THREE.DoubleSide }); o.userData.semLinha = true; }
    else if (n === 'ceu') { o.material = new THREE.MeshBasicMaterial({ toneMapped: false }); ceus.push(o.material); }
    else if (n.startsWith('tela_')) {
      o.material = new THREE.MeshBasicMaterial({ map: tex[n], toneMapped: false, side: THREE.DoubleSide });
      const c = new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3());
      const dono = Object.keys(TELAS).find((q) => Math.hypot(c.x - TELAS[q][0], -c.z - TELAS[q][1]) < TELAS[q][2]);
      telas.push({ m: o.material, dono: n === 'tela_missoes' ? null : dono, v: 0.08 });
    } else if (tex[n]) { o.material = new THREE.MeshBasicMaterial({ map: tex[n], toneMapped: false }); quadros.push(o.material); }
    else o.material = /fundo/.test(o.name) || /fundo/.test(o.parent?.name ?? '') ? mFundo : mFixo;
  });
  cena.add(predio.scene);

  // A luz dos agentes: o mesmo sol do Blender, mais o ambiente.
  const pm = new THREE.PMREMGenerator(gl); cena.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  const sol = new THREE.DirectionalLight('#ffe2b8', 2.6); sol.position.set(-0.418, 0.668, 0.616).multiplyScalar(30); sol.castShadow = true; sol.shadow.mapSize.set(2048, 2048);
  Object.assign(sol.shadow.camera, { left: -11, right: 11, top: 11, bottom: -11, near: 5, far: 60 }); sol.shadow.radius = 4; sol.shadow.blurSamples = 12; sol.shadow.bias = -0.0008; cena.add(sol);
  const nucleo = new THREE.PointLight('#ffa545', 0, 9, 1.6); nucleo.position.copy(V(0.3, -2.3, 1.5)); cena.add(nucleo);
  const sombra = new THREE.Mesh(new THREE.PlaneGeometry(16.4, 12.4), new THREE.ShadowMaterial({ opacity: 0.34 })); sombra.rotation.x = -Math.PI / 2; sombra.position.y = 0.03; sombra.receiveShadow = true; sombra.userData.semLinha = true; cena.add(sombra);
  const bri = document.createElement('canvas'); bri.width = bri.height = 128; { const c = bri.getContext('2d'), g = c.createRadialGradient(64, 64, 0, 64, 64, 64); g.addColorStop(0, 'rgba(255,190,100,1)'); g.addColorStop(0.25, 'rgba(255,160,70,.42)'); g.addColorStop(1, 'rgba(255,140,40,0)'); c.fillStyle = g; c.fillRect(0, 0, 128, 128); }
  const brilho = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(bri), blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false })); brilho.position.copy(V(0.3, -2.3, 1.34)); brilho.userData.semLinha = true; cena.add(brilho);

  // Os agentes.
  const time = {};
  for (const [q, a] of Object.entries(AGENTES)) {
    const g = new THREE.Group(), poses = {};
    for (const pose of ['pe', 'sentado']) {
      const p = new THREE.Group(), partes = {};
      for (const o of [...gente.scene.children]) { const [quem, ps, k] = o.name.split('|').length === 3 ? o.name.split('|') : o.name.match(new RegExp(`^(${q})(pe|sentado)(.+)$`))?.slice(1) ?? []; if (quem === q && ps === pose) { partes[k] = o; p.add(o); } }
      p.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.userData.quem = q; m.material.envMapIntensity = 0.55; } });
      p.visible = pose === 'pe'; poses[pose] = { g: p, partes }; g.add(p);
    }
    const d = a.descanso; g.position.copy(V(...d.p)); g.rotation.y = THREE.MathUtils.degToRad(d.r); cena.add(g);
    time[q] = { ...a, q, g, poses, pos: [...d.p], r: d.r, rota: [], estado: 'parado', fala: 'Descansando', fase: Math.random() * 6, pose: d.pose ?? 'pe' };
  }

  // O traço em pixel: desenha pequeno, com contorno por normal e profundidade.
  const px = { on: false, cor: null, nor: null };
  const mNor = new THREE.MeshNormalMaterial();
  const quadroFinal = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, toneMapped: false, uniforms: { c: { value: null }, n: { value: null }, z: { value: null }, t: { value: new THREE.Vector2() } }, vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: `varying vec2 u;uniform sampler2D c,n,z;uniform vec2 t;
    void main(){vec3 k=texture2D(c,u).rgb;float d=texture2D(z,u).r;vec3 m=texture2D(n,u).rgb;float dz=0.,dn=0.;
    for(int i=0;i<4;i++){vec2 o=i==0?vec2(1,0):i==1?vec2(-1,0):i==2?vec2(0,1):vec2(0,-1);float e=texture2D(z,u+o*t).r;dz=max(dz,(d-e)*200.);if(abs(e-d)*200.<.3)dn=max(dn,length(texture2D(n,u+o*t).rgb-m));}
    k=pow(clamp(k,0.,1.),vec3(1./2.2));float g=dot(k,vec3(.3,.6,.1));k=clamp(g+(k-g)*1.35,0.,1.);k=floor(k*13.+.5)/13.;
    k*=1.-.6*smoothstep(.3,.6,dz);k*=1.+.18*smoothstep(.45,.9,dn)*(1.-step(.3,dz));gl_FragColor=vec4(k,1.);}` }));
  const cenaP = new THREE.Scene(); cenaP.add(quadroFinal); const camP = new THREE.Camera();

  let W = 0, H = 0;
  const medir = () => {
    const r = palco.getBoundingClientRect(); W = Math.max(1, r.width); H = Math.max(1, r.height); gl.setPixelRatio(Math.min(2, devicePixelRatio || 1)); gl.setSize(W, H, false);
    const larg = W / H > 1.45 ? 21.6 * (W / H) / 1.5 : W / H > 1 ? 21.6 : 17.5; const m = larg / 2, v = m * H / W; Object.assign(cam, { left: -m, right: m, top: v, bottom: -v }); cam.updateProjectionMatrix();
    px.cor?.dispose(); px.nor?.dispose(); const e = 3, w = Math.round(W / e), h = Math.round(H / e), op = { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter };
    px.cor = new THREE.WebGLRenderTarget(w, h, { ...op, type: THREE.HalfFloatType }); px.nor = new THREE.WebGLRenderTarget(w, h, { ...op, depthTexture: new THREE.DepthTexture(w, h) });
    const un = quadroFinal.material.uniforms; un.c.value = px.cor.texture; un.n.value = px.nor.texture; un.z.value = px.nor.depthTexture; un.t.value.set(1 / w, 1 / h); acorda();
  };

  // Desenha só enquanto algo muda. Parado, nada roda.
  let rodando = false, ate = 0, antes = 0, alvoNoite = 0, quadrosN = 0, desde = performance.now(), visivel = true, desenhos = 0;
  const reduz = matchMedia('(prefers-reduced-motion: reduce)').matches;
  function acorda(ms = 400) { ate = Math.max(ate, performance.now() + ms); if (!rodando && visivel && W) { rodando = true; antes = performance.now(); desde = antes; quadrosN = 0; requestAnimationFrame(passo); } }
  const vivoAgora = () => Object.values(time).some((a) => a.rota.length || a.estado === 'trabalhando');

  function anda(a, dt) {
    const p = a.poses.pe.partes;
    if (a.rota.length) {
      const [tx, ty] = a.rota[0], dx = tx - a.pos[0], dy = ty - a.pos[1], d = Math.hypot(dx, dy), v = 1.9 * dt;
      if (d <= v) { a.pos = [tx, ty]; a.rota.shift(); if (!a.rota.length) a.chegou?.(); }
      else { a.pos[0] += dx / d * v; a.pos[1] += dy / d * v; const alvoR = THREE.MathUtils.radToDeg(Math.atan2(-dx, dy)); let k = ((alvoR - a.r + 540) % 360) - 180; a.r += k * Math.min(1, dt * 9); }
      a.fase += dt * 9.5; const s = Math.sin(a.fase) * 0.55;
      if (p.pernaE) p.pernaE.rotation.x = s; if (p.pernaD) p.pernaD.rotation.x = -s; if (p.bracoE) p.bracoE.rotation.x = -s * 0.8; if (p.bracoD) p.bracoD.rotation.x = s * 0.8;
      a.g.position.copy(V(...a.pos, Math.abs(Math.cos(a.fase)) * 0.035));
    } else {
      for (const k of ['pernaE', 'pernaD', 'bracoE', 'bracoD']) if (p[k]) p[k].rotation.x *= 0.8;
      if (a.rAlvo != null) { let k = ((a.rAlvo - a.r + 540) % 360) - 180; a.r += k * Math.min(1, dt * 8); }
      let y = 0;
      if (a.pose === 'sentado' && a.estado !== 'trabalhando') for (const k of ['bracoE', 'bracoD']) if (a.poses.sentado.partes[k]) a.poses.sentado.partes[k].rotation.x = -0.42;
      if (a.estado === 'trabalhando') {
        a.fase += dt * 11; const s = a.poses.sentado.partes;
        if (a.pose === 'sentado') { if (s.bracoE) s.bracoE.rotation.x = Math.max(0, Math.sin(a.fase)) * 0.05; if (s.bracoD) s.bracoD.rotation.x = Math.max(0, Math.sin(a.fase * 1.3 + 2)) * 0.05; if (s.corpo) s.corpo.rotation.x = Math.sin(a.fase * 0.13) * 0.012; }
        else if (p.bracoD) p.bracoD.rotation.x = 1.15 + Math.sin(a.fase * 0.45) * 0.22;
      }
      a.g.position.copy(V(...a.pos, a.pose === 'sentado' ? -0.07 : y));
    }
    a.g.rotation.y = THREE.MathUtils.degToRad(a.r);
    a.poses.pe.g.visible = a.pose === 'pe'; a.poses.sentado.g.visible = a.pose === 'sentado';
  }
  const dia = new THREE.Color('#ffe2b8'), lua = new THREE.Color('#8fa6ff'), cDia = new THREE.Color('#e9f5ff'), cNoite = new THREE.Color('#1c2c5c'), tmp = new THREE.Color();
  function luzes() {
    const n = noite.value; sol.color.lerpColors(dia, lua, n); sol.intensity = 2.5 * (1 - n) + 0.42 * n; cena.environmentIntensity = 0.7 * (1 - n) + 0.16 * n; nucleo.intensity = 3 + 26 * n; sombra.material.opacity = 0.34 * (1 - n) + 0.22 * n;
    for (const t of telas) { const a = time[t.dono]; const alvoV = !t.dono ? 0.9 : a?.estado === 'trabalhando' ? 1 : 0.1; t.v += (alvoV - t.v) * 0.12; t.m.color.setScalar(t.v * (1 - n * 0.12)); }
    for (const m of quadros) m.color.setScalar(0.86 - 0.5 * n); for (const m of ceus) m.color.copy(tmp.lerpColors(cDia, cNoite, n));
    const ativo = vivoAgora() ? 1 : 0.55; brilho.scale.setScalar((2.0 + 1.6 * n) * ativo + Math.sin(performance.now() / 700) * 0.06 * (ativo === 1 ? 1 : 0)); brilho.material.opacity = 0.3 + 0.35 * n;
  }
  const tela = new THREE.Vector3();
  function placas() {
    const L = [];
    for (const a of Object.values(time)) { tela.copy(a.g.position); tela.y += a.pose === 'sentado' ? 1.78 : 1.92; tela.project(cam); L.push({ a, x: (tela.x + 1) / 2 * W, y: (1 - tela.y) / 2 * H, w: a.larg ??= a.placa.offsetWidth, h: a.alt ??= a.placa.offsetHeight }); }
    L.sort((p, q) => q.y - p.y);                       // nenhuma placa cobre a outra: a de cima sobe
    L.forEach((p, i) => { for (let v = 0; v < 4; v++) for (const q of L.slice(0, i)) if (Math.abs(p.x - q.x) < (p.w + q.w) / 2 + 3 && Math.abs(p.y - q.y) < p.h + 2) p.y = q.y - p.h - 3; });
    for (const p of L) p.a.placa.style.transform = `translate(-50%,-100%) translate(${p.x.toFixed(1)}px,${p.y.toFixed(1)}px)`;
  }
  function desenha() {
    if (!px.on) { gl.setRenderTarget(null); gl.render(cena, cam); return; }
    const some = []; cena.traverse((o) => { if (o.userData.semLinha && o.visible) some.push(o); });
    some.forEach((o) => { o.visible = false; }); cena.overrideMaterial = mNor; gl.setRenderTarget(px.nor); gl.clear(); gl.render(cena, cam); cena.overrideMaterial = null; some.forEach((o) => { o.visible = true; });
    gl.setRenderTarget(px.cor); gl.clear(); gl.render(cena, cam); gl.setRenderTarget(null); gl.render(cenaP, camP);
  }
  function passo(t) {
    const dt = Math.min(0.1, (t - antes) / 1000); antes = t;
    noite.value += THREE.MathUtils.clamp(alvoNoite - noite.value, -dt * 0.9, dt * 0.9); orb.update();
    for (const a of Object.values(time)) anda(a, dt);
    luzes(); placas(); desenha(); quadrosN++; desenhos++;
    if (t - desde > 600) { aoMedir(Math.round(quadrosN * 1000 / (t - desde)), true); quadrosN = 0; desde = t; }
    if (visivel && (vivoAgora() || Math.abs(alvoNoite - noite.value) > 0.001 || performance.now() < ate)) requestAnimationFrame(passo);
    else { rodando = false; aoMedir(0, false); }
  }

  for (const a of Object.values(time)) { const b = document.createElement('button'); b.type = 'button'; b.className = 'placa'; b.style.setProperty('--c', a.cor); b.innerHTML = '<i></i><span></span>'; b.lastChild.textContent = `${a.nome} · ${a.cargo}`; b.onclick = () => aoMudar(a, true); palco.append(b); a.placa = b; }
  const muda = (a, estado, fala) => { a.estado = estado; a.fala = fala; a.placa.dataset.e = estado; aoMudar(a, false); acorda(1200); };
  const ir = (a, onde) => new Promise((ok) => { a.pose = 'pe'; a.rAlvo = null; const p = onde.porta ? [...caminho(a.pos, onde.porta), onde.porta] : caminho(a.pos, onde.p); a.rota = reduz ? [onde.p] : p; if (reduz) a.pos = [...onde.p]; a.chegou = () => { if (onde.porta) a.pos = [...onde.p]; a.rAlvo = onde.r; a.pose = onde.pose ?? 'pe'; if (a.pose === 'sentado') a.r = onde.r; ok(); }; acorda(); });
  const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));
  let correndo = false;
  async function missao() {
    if (correndo) return; correndo = true;
    const t = time, faz = async (a, chega, fala, ms) => { muda(a, 'indo', chega); await ir(a, a.posto); muda(a, 'trabalhando', fala); await espera(ms); };
    try {
      muda(t.manager, 'trabalhando', 'Dividindo a missão em partes'); t.manager.rAlvo = t.manager.posto.r; await espera(1600);
      const at = faz(t.atlas, 'Recebeu a parte dele', 'Comparando três fontes', 9000); await espera(1300);
      const nx = faz(t.nexus, 'Recebeu a parte dele', 'Escrevendo o código', 11000); await espera(900);
      const an = faz(t.athena, 'Recebeu a parte dela', 'Escrevendo o relatório', 9500);
      await at; muda(t.atlas, 'feito', 'Entregou a pesquisa'); await an; muda(t.athena, 'indo', 'Levando o relatório pra conferir');
      const se = (async () => { muda(t.sentinel, 'indo', 'Indo conferir'); await ir(t.sentinel, t.sentinel.posto); })();
      await Promise.all([ir(t.athena, { p: [4.55, -0.75], r: -80 }), se, nx]); muda(t.athena, 'feito', 'Entregou o relatório'); muda(t.nexus, 'feito', 'Entregou o código');
      muda(t.sentinel, 'trabalhando', 'Conferindo o conjunto'); await espera(4500); muda(t.sentinel, 'feito', 'Aprovou: tudo confere'); muda(t.manager, 'feito', 'Missão entregue'); t.manager.rAlvo = t.manager.descanso.r; await espera(1500);
      await Promise.all(['atlas', 'nexus', 'athena', 'sentinel'].map(async (q, i) => { await espera(i * 450); await ir(t[q], t[q].descanso); muda(t[q], 'parado', 'Descansando'); })); muda(t.manager, 'parado', 'Esperando a próxima missão');
    } finally { correndo = false; }
  }
  new ResizeObserver(medir).observe(palco);
  new IntersectionObserver((e) => { visivel = e[0].isIntersecting && !document.hidden; if (visivel) acorda(); }).observe(palco);
  document.addEventListener('visibilitychange', () => { visivel = !document.hidden; if (visivel) acorda(); });
  medir();
  return { missao, noite: (v) => { alvoNoite = v; acorda(); }, pixel: (v) => { px.on = v; acorda(); }, zoom: (f) => { cam.zoom = THREE.MathUtils.clamp(cam.zoom * f, 0.8, 4.5); cam.updateProjectionMatrix(); acorda(); }, volta: () => { orb.reset(); cam.zoom = 1; cam.updateProjectionMatrix(); acorda(); }, time, desenhos: () => desenhos, info: gl.info };
}
