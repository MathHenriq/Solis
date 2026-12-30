// O bosque visto de cima. A luz vem do alto à esquerda; as copas se afastam do centro da vista, e isso dá a altura.
import { L, A, LAGO, noite, hora } from './mundo.js';
const PX = 15; // pontos por metro no chão pintado de uma vez só
const caos = s => () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t ^= t + Math.imul(t ^ t >>> 7, 61 | t); return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const tela = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });
const mancha = (c, x, y, r, r2, cor) => { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, cor); g.addColorStop(1, cor.replace(/[\d.]+\)$/, '0)')); c.fillStyle = g; c.save(); c.translate(x, y); c.scale(1, r2 / r); c.translate(-x, -y); c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); c.restore(); };

function chao() {
  const t = tela(L * PX, A * PX), c = t.getContext('2d'), r = caos(11);
  c.fillStyle = '#4c6b38'; c.fillRect(0, 0, t.width, t.height);
  for (let i = 0; i < 420; i++) mancha(c, r() * t.width, r() * t.height, 70 + r() * 280, 50 + r() * 200, ['rgba(116,142,66,.22)', 'rgba(40,66,40,.26)', 'rgba(142,150,78,.16)', 'rgba(88,74,46,.17)'][i % 4]);
  // capim: riscos curtos, claros do lado da luz
  for (let i = 0; i < 42000; i++) { const x = r() * t.width, y = r() * t.height, h = 5 + r() * 8; c.strokeStyle = `hsla(${78 + r() * 26},${30 + r() * 22}%,${26 + r() * 27}%,.55)`; c.lineWidth = 1.5; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + r() * 2, y - h * .6, x + (r() - .3) * 5, y - h); c.stroke(); }
  for (let i = 0; i < 330; i++) { const x = r() * t.width, y = r() * t.height, cor = ['#efe9c8', '#e8c95a', '#b9a4dd', '#e58f86'][Math.floor(r() * 4)]; for (let k = 0; k < 4; k++) { c.fillStyle = cor; c.beginPath(); c.arc(x + r() * 24, y + r() * 24, 1.5 + r() * 1.3, 0, 7); c.fill(); } }
  // o lago: margem de areia, raso claro, fundo escuro
  const lx = LAGO.x * PX, ly = LAGO.y * PX, margem = (k, cor) => { c.fillStyle = cor; c.beginPath(); for (let a = 0; a <= 6.3; a += .08) { const o = 1 + .035 * Math.sin(a * 5 + 1) + .025 * Math.sin(a * 9); c.lineTo(lx + Math.cos(a) * LAGO.rx * PX * k * o, ly + Math.sin(a) * LAGO.ry * PX * k * o); } c.fill(); };
  margem(1.16, 'rgba(60,62,34,.35)'); margem(1.10, '#9a8b5f'); margem(1.04, '#6f8d73'); margem(.98, '#3f7a7c'); margem(.86, '#2f6673'); margem(.66, '#245363'); margem(.4, '#1c4556');
  for (let i = 0; i < 150; i++) { const a = r() * 6.28, k = 1.02 + r() * .1, x = lx + Math.cos(a) * LAGO.rx * PX * k, y = ly + Math.sin(a) * LAGO.ry * PX * k; if (r() < .3) { c.fillStyle = '#7f8478'; c.beginPath(); c.ellipse(x, y, 7 + r() * 9, 5 + r() * 6, r() * 3, 0, 7); c.fill(); c.fillStyle = 'rgba(230,232,215,.35)'; c.beginPath(); c.ellipse(x - 2, y - 2, 5 + r() * 3, 3, r() * 3, 0, 7); c.fill(); } else { c.strokeStyle = `hsl(${80 + r() * 20},36%,${30 + r() * 20}%)`; c.lineWidth = 2.2; for (let k = 0; k < 4; k++) { c.beginPath(); c.moveTo(x + k * 2, y); c.lineTo(x + k * 3 + (r() - .4) * 10, y - 14 - r() * 14); c.stroke(); } } }
  return t;
}
// uma copa: gomos de folha, escuros embaixo e claros no alto à esquerda
function copa(s, matiz, nivel) {
  const n = 220, t = tela(n, n), c = t.getContext('2d'), r = caos(s * 31 + nivel * 7), R = n * (.44 - nivel * .1);
  for (let k = 0; k < 3; k++) for (let i = 0; i < 46 - nivel * 8; i++) {
    const a = r() * 6.28, d = Math.sqrt(r()) * R * (1 - k * .16), x = n / 2 + Math.cos(a) * d - k * R * .1, y = n / 2 + Math.sin(a) * d - k * R * .1, q = R * (.2 + r() * .13) * (1 - k * .14);
    const luz = 17 + nivel * 5 + k * 6.5 + (-(x + y - n) / n) * 13 + r() * 5; c.fillStyle = `hsl(${matiz + r() * 14 - 7 + k * 4},${34 + k * 5}%,${luz}%)`;
    c.beginPath(); for (let g = 0; g < 6.28; g += .52) { const w = q * (.78 + r() * .4); c.lineTo(x + Math.cos(g) * w, y + Math.sin(g) * w); } c.fill();
  }
  return t;
}
export function novoPintor(cv) {
  const c = cv.getContext('2d'), fundo = chao(), copas = [];
  for (let s = 0; s < 6; s++) { const m = [96, 104, 88, 112, 74, 122][s]; copas.push([copa(s + 1, m, 0), copa(s + 1, m, 1), copa(s + 1, m, 2)]); }
  const escuro = tela(8, 8), ce = escuro.getContext('2d');
  const V = { x: L / 2, y: A / 2, z: 20, w: 1, h: 1, copas: new Map() };
  const X = x => (x - V.x) * V.z + V.w / 2, Y = y => (y - V.y) * V.z + V.h / 2;
  V.mundo = (px, py) => ({ x: (px - V.w / 2) / V.z + V.x, y: (py - V.h / 2) / V.z + V.y });
  V.ponto = (x, y) => [X(x), Y(y)];

  function perna(x1, y1, x2, y2, w, cor) { c.strokeStyle = cor; c.lineWidth = w; c.lineCap = 'round'; c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.stroke(); }
  const oval = (x, y, a, b, cor) => { c.fillStyle = cor; c.beginPath(); c.ellipse(x, y, a, b, 0, 0, 7); c.fill(); };
  function veado(b, t) {
    const p = b.idade < 1 ? .62 : 1, k = V.z * 1.18 * p, an = b.vel > .1 ? Math.sin(t * (b.vel > 4 ? 15 : 6) + b.id) : 0, come = b.faz === 'comer' && b.vel < .2, deita = b.faz === 'descansar' && b.vel < .1;
    if (!deita) for (const [x, y, s] of [[.52, .17, 1], [.52, -.17, -1], [-.5, .18, -1], [-.5, -.18, 1]]) perna(x * k, y * k, (x + an * s * .3) * k, y * 1.45 * k, .085 * k, '#5b3d24');
    oval(-.05 * k, 0, .74 * k, .27 * k, '#8a5a32'); oval(-.02 * k, -.05 * k, .64 * k, .17 * k, '#a9733f'); oval(-.7 * k, 0, .13 * k, .15 * k, '#eadfc6'); oval(-.8 * k, 0, .1 * k, .05 * k, '#6e4626');
    if (p < 1) for (let i = 0; i < 6; i++) oval((-.4 + i * .16) * k, (i % 2 ? .08 : -.09) * k, .035 * k, .03 * k, '#f0e4c8');
    const g = come ? .12 * Math.sin(t * 3 + b.id) : Math.sin(t * .7 + b.id) * .12; c.save(); c.translate(.55 * k, 0); c.rotate(g); perna(0, 0, .38 * k, 0, .2 * k, '#96653a'); c.translate(.46 * k, 0);
    c.fillStyle = '#8a5a32'; for (const s of [1, -1]) { c.beginPath(); c.ellipse(-.06 * k, s * .17 * k, .05 * k, .13 * k, s * -.5, 0, 7); c.fill(); }
    oval(.05 * k, 0, .19 * k, .105 * k, '#a06c3c'); oval(.2 * k, 0, .06 * k, .055 * k, '#2c1d14');
    if (b.galhada && p === 1) for (const s of [1, -1]) { c.strokeStyle = '#e2cfa4'; c.lineWidth = .05 * k; c.beginPath(); c.moveTo(-.04 * k, s * .07 * k); c.quadraticCurveTo(-.2 * k, s * .42 * k, .1 * k, s * .5 * k); c.moveTo(-.12 * k, s * .28 * k); c.lineTo(.08 * k, s * .3 * k); c.moveTo(-.09 * k, s * .4 * k); c.lineTo(-.22 * k, s * .54 * k); c.stroke(); }
    c.restore();
  }
  function lobo(b, t) {
    const p = b.idade < 1 ? .7 : 1, k = V.z * 1.05 * p, an = b.vel > .1 ? Math.sin(t * (b.vel > 4 ? 16 : 7) + b.id) : 0;
    if (!(b.faz === 'descansar' && b.vel < .1)) for (const [x, y, s] of [[.45, .15, 1], [.45, -.15, -1], [-.42, .15, -1], [-.42, -.15, 1]]) perna(x * k, y * k, (x + an * s * .3) * k, y * 1.6 * k, .1 * k, '#4d5055');
    c.strokeStyle = '#5c6067'; c.lineWidth = .15 * k; c.beginPath(); c.moveTo(-.55 * k, 0); c.quadraticCurveTo(-.85 * k, Math.sin(t * 3 + b.id) * .12 * k, -1.08 * k, Math.sin(t * 3 + b.id) * .2 * k); c.stroke();
    oval(-.03 * k, 0, .64 * k, .24 * k, '#5f646b'); oval(0, -.04 * k, .52 * k, .13 * k, '#888d92'); oval(.4 * k, 0, .24 * k, .25 * k, '#737980'); c.fillStyle = '#4a4e54';
    for (const s of [1, -1]) { c.beginPath(); c.moveTo(.62 * k, s * .05 * k); c.lineTo(.6 * k, s * .24 * k); c.lineTo(.74 * k, s * .14 * k); c.fill(); } oval(.74 * k, 0, .17 * k, .14 * k, '#7c8288'); oval(.92 * k, 0, .13 * k, .065 * k, '#b4b5b0'); oval(1.03 * k, 0, .035 * k, .035 * k, '#15171a');
  }
  function corvo(b, t) {
    const k = V.z * .92, voa = b.vel > 3.6, bate = voa ? Math.sin(t * 17 + b.id) : 0;
    c.fillStyle = '#16181f'; c.beginPath(); c.moveTo(-.3 * k, 0); c.lineTo(-.62 * k, .13 * k); c.lineTo(-.62 * k, -.13 * k); c.fill();
    if (voa) for (const s of [1, -1]) { c.fillStyle = '#20232d'; c.beginPath(); c.moveTo(.16 * k, s * .06 * k); c.lineTo(.12 * k, s * (.72 + bate * .2) * k); c.lineTo(-.12 * k, s * (.9 + bate * .24) * k); c.lineTo(-.26 * k, s * (.5 + bate * .1) * k); c.lineTo(-.26 * k, s * .06 * k); c.fill(); }
    oval(-.04 * k, 0, .3 * k, .14 * k, '#1b1e28'); if (!voa) oval(-.1 * k, -.03 * k, .24 * k, .08 * k, '#3a4055'); oval(.27 * k, 0, .12 * k, .1 * k, '#20232e'); c.fillStyle = '#0c0d11'; c.beginPath(); c.moveTo(.36 * k, .045 * k); c.lineTo(.53 * k, 0); c.lineTo(.36 * k, -.045 * k); c.fill();
  }
  function gente(p, t) {
    const k = V.z * 1.4, v = Math.hypot(p.vx, p.vy), an = v > .1 ? Math.sin(t * (v > 2.6 ? 12 : 7)) : 0, bate = p.espera > .3 ? 1 : 0;
    oval(.16 * k * an, .13 * k, .16 * k, .08 * k, '#2b2320'); oval(-.16 * k * an, -.13 * k, .16 * k, .08 * k, '#2b2320');
    perna(0, .26 * k, (.34 + bate * .22) * k, .2 * k, .12 * k, '#7d2f34'); perna(0, -.26 * k, .28 * k, (-.24 + an * .06) * k, .12 * k, '#7d2f34');
    if (p.mao === 'ferro') { c.save(); c.translate((.36 + bate * .22) * k, .2 * k); c.rotate(bate ? -.2 : .5); perna(-.1 * k, 0, .55 * k, 0, .07 * k, '#8b6239'); c.fillStyle = '#d7dde0'; c.beginPath(); c.moveTo(.42 * k, -.03 * k); c.lineTo(.38 * k, -.24 * k); c.lineTo(.62 * k, -.24 * k); c.lineTo(.56 * k, -.03 * k); c.fill(); c.restore(); }
    if (p.mao === 'muda') { oval(.42 * k, .2 * k, .1 * k, .1 * k, '#6d4a2c'); oval(.5 * k, .12 * k, .13 * k, .08 * k, '#8fc25a'); oval(.5 * k, .28 * k, .13 * k, .08 * k, '#73a847'); }
    if (p.mao === 'comida') for (const [x, y] of [[.42, .16], [.5, .22], [.44, .27]]) oval(x * k, y * k, .06 * k, .06 * k, '#f0c75e');
    oval(-.06 * k, 0, .25 * k, .38 * k, '#8e353b'); oval(-.1 * k, -.05 * k, .17 * k, .27 * k, '#ab4a4c'); oval(.03 * k, 0, .18 * k, .17 * k, '#3a2a22'); oval(.0, -.03 * k, .13 * k, .11 * k, '#55402f');
  }
  const DES = { veado, lobo, corvo };

  V.pinta = (m, eu, e) => {
    const t = performance.now() / 1000, dpr = Math.min(2, devicePixelRatio || 1); V.w = cv.clientWidth; V.h = cv.clientHeight;
    if (cv.width !== Math.round(V.w * dpr) || cv.height !== Math.round(V.h * dpr)) { cv.width = Math.round(V.w * dpr); cv.height = Math.round(V.h * dpr); }
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.fillStyle = '#2f4a2c'; c.fillRect(0, 0, V.w, V.h);
    c.imageSmoothingQuality = 'high'; c.drawImage(fundo, X(0), Y(0), L * V.z, A * V.z);
    const h = hora(m), sx = .5 + .5 * h, sy = .75, vis = (x, y, r) => { const a = X(x), b = Y(y), q = r * V.z; return a > -q && b > -q && a < V.w + q && b < V.h + q; };
    // brilho na água
    c.save(); c.beginPath(); c.ellipse(X(LAGO.x), Y(LAGO.y), LAGO.rx * V.z * .96, LAGO.ry * V.z * .96, 0, 0, 7); c.clip(); c.strokeStyle = 'rgba(214,236,232,.20)'; c.lineWidth = 1.4;
    for (let i = 0; i < 26; i++) { const x = LAGO.x - LAGO.rx + ((i * 7.31 + t * .35) % (LAGO.rx * 2)), y = LAGO.y - LAGO.ry + (i * 3.77) % (LAGO.ry * 2), w = (1 + Math.sin(t * .8 + i)) * 1.1; c.beginPath(); c.moveTo(X(x), Y(y)); c.quadraticCurveTo(X(x + w), Y(y - .18), X(x + w * 2), Y(y)); c.stroke(); } c.restore();
    // sombras das copas no chão
    c.fillStyle = 'rgba(16,28,26,.36)'; for (const a of m.arvores) if (!a.toco && vis(a.x, a.y, 8)) { const r = a.porte * a.idade * V.z; c.beginPath(); c.ellipse(X(a.x) + r * sx * .9, Y(a.y) + r * sy * .75, r * 1.02, r * .92, .6, 0, 7); c.fill(); }
    // comida, mudas, tocos
    for (const f of m.comida) if (vis(f.x, f.y, 3)) { const x = X(f.x), y = Y(f.y), z = V.z;
      if (f.tipo === 'moita') { const q = z * .62 * Math.min(1, f.idade); oval(x + q * .4, y + q * .4, q, q * .85, 'rgba(16,28,26,.35)'); for (let i = 0; i < 6; i++) oval(x + Math.cos(i * 1.05 + f.id) * q * .55, y + Math.sin(i * 1.05 + f.id) * q * .5, q * .5, q * .46, i % 2 ? '#3f6b35' : '#578540'); if (f.idade >= 1) for (let i = 0; i < Math.round(f.q * 9); i++) oval(x + Math.cos(i * 2.4 + f.id) * q * (.25 + i * .07), y + Math.sin(i * 2.4 + f.id) * q * (.22 + i * .06), z * .07, z * .07, '#e0525e'); }
      else if (f.tipo === 'carne') { oval(x, y, z * .55, z * .36, 'rgba(96,30,26,.55)'); oval(x, y, z * .42, z * .24, '#8d3a31'); for (let i = 0; i < 4; i++) perna(x - z * .2 + i * z * .13, y - z * .2, x - z * .18 + i * z * .13, y + z * .18, z * .05, '#e9dcc4'); }
      else { oval(x + 1, y + 1, z * .09, z * .08, 'rgba(16,28,26,.4)'); oval(x, y, z * .085, z * .07, f.tipo === 'grao' ? '#f2cd64' : '#8b5e2f'); } }
    for (const a of m.arvores) if (a.toco && vis(a.x, a.y, 8)) { const z = V.z, x = X(a.x), y = Y(a.y), q = a.porte * a.idade; c.save(); c.translate(x, y); c.save(); c.rotate(a.para || 0); perna(z * 1.1, 0, z * (1 + q * 1.5), 0, z * .42, '#5a4030'); perna(z * 1.1, -z * .06, z * (1 + q * 1.5), -z * .05, z * .14, '#7d5d45'); for (let i = 0; i < 7; i++) { const u = z * (1.2 + q * (.7 + i * .13)); perna(u, 0, u + z * .8, (i % 2 ? 1 : -1) * z * (.9 - i * .07), z * .09, '#5a4030'); } c.restore(); oval(z * .06, z * .06, z * .48, z * .44, 'rgba(16,28,26,.4)'); oval(0, 0, z * .44, z * .42, '#5b4231'); oval(0, 0, z * .35, z * .33, '#d3ab74'); c.strokeStyle = 'rgba(120,80,42,.6)'; c.lineWidth = 1; for (const r of [.25, .16, .08]) { c.beginPath(); c.arc(0, 0, z * r, 0, 7); c.stroke(); } c.restore(); }

    // o que pensam de você: um anel no chão, laranja é medo, azul é confiança
    const corDe = (o, a) => o < 0 ? `rgba(255,128,84,${a})` : `rgba(122,200,255,${a})`;
    if (e.aneis && eu) for (const b of m.bichos) { const o = e.opina(b); if (o === null || !vis(b.x, b.y, 3)) continue; const f = Math.min(1, Math.abs(o) * 1.5); if (f < .07) continue; c.fillStyle = corDe(o, .10 + .22 * f); c.strokeStyle = corDe(o, .35 + .6 * f); c.lineWidth = 1.5 + 2 * f; c.beginPath(); c.arc(X(b.x), Y(b.y), V.z * (b.tipo === 'corvo' ? .8 : 1.25), 0, 7); c.fill(); c.stroke(); }
    const sel = e.sel && m.bichos.find(b => b.id === e.sel);
    if (sel) { const r = e.raio(sel); if (r > 2) { c.setLineDash([7, 7]); c.lineDashOffset = -t * 8; c.strokeStyle = 'rgba(255,150,110,.9)'; c.lineWidth = 2; c.beginPath(); c.arc(X(sel.x), Y(sel.y), r * V.z, 0, 7); c.stroke(); c.setLineDash([]); } c.strokeStyle = '#fff'; c.lineWidth = 2; c.beginPath(); c.arc(X(sel.x), Y(sel.y), V.z * 1.45, 0, 7); c.stroke(); }

    const vivos = m.bichos.filter(b => vis(b.x, b.y, 4)), corpo = (o, faz, alt) => { const x = X(o.x), y = Y(o.y); c.save(); c.translate(x + V.z * (.16 + alt * .8), y + V.z * (.2 + alt)); c.rotate(o.dir); oval(0, 0, V.z * (o.tipo === 'corvo' ? .4 : o.tipo ? .8 : .4), V.z * (o.tipo === 'corvo' ? .2 : .3), 'rgba(12,22,20,.38)'); c.restore(); c.save(); c.translate(x, y); c.rotate(o.dir); faz(o, t); c.restore(); };
    for (const b of vivos) if (b.tipo !== 'corvo') corpo(b, DES[b.tipo], 0);
    for (const p of m.pessoas) corpo(p, gente, 0);
    for (const b of vivos) if (b.tipo === 'corvo' && b.vel <= 3.6) corpo(b, corvo, .05);
    if (eu && e.foi) { c.strokeStyle = 'rgba(255,255,255,.75)'; c.lineWidth = 2; const q = V.z * (.3 + .08 * Math.sin(t * 5)); c.beginPath(); c.arc(X(e.foi.x), Y(e.foi.y), q, 0, 7); c.stroke(); }

    // copas em três alturas, afastando do centro da vista; ficam finas quando há alguém embaixo
    const altas = m.arvores.filter(a => !a.toco && vis(a.x, a.y, 9)); 
    for (const a of altas) { const r = a.porte * a.idade; let gente = m.pessoas.some(p => Math.hypot(p.x - a.x, p.y - a.y) < r + 1.4) || vivos.some(b => (b.tipo !== 'corvo' || b.vel <= 3.6) && Math.hypot(b.x - a.x, b.y - a.y) < r + .3); const alvo = gente ? .26 : 1; let o = V.copas.get(a.id) ?? alvo; o += (alvo - o) * .12; V.copas.set(a.id, o); a._o = o;
      const px = (X(a.x) - V.w / 2) * .1 * a.idade, py = (Y(a.y) - V.h / 2) * .1 * a.idade; perna(X(a.x), Y(a.y), X(a.x) + px, Y(a.y) + py, V.z * .5 * a.idade, '#4a3527'); perna(X(a.x) - V.z * .08, Y(a.y) - V.z * .08, X(a.x) + px, Y(a.y) + py, V.z * .16 * a.idade, '#6f523c'); }
    for (let n = 0; n < 3; n++) for (const a of altas) { const r = a.porte * a.idade * V.z * 1.28, k = (.09 + n * .045) * a.idade, tb = a.golpe > 0 && eu?.espera > .35 && Math.hypot(eu.x - a.x, eu.y - a.y) < 4 ? Math.sin(t * 60) * 2 : 0, vx = Math.sin(t * .8 + a.x) * V.z * .03 * (n + 1); c.globalAlpha = a._o; c.save(); c.translate(X(a.x) + (X(a.x) - V.w / 2) * k + vx + tb, Y(a.y) + (Y(a.y) - V.h / 2) * k); c.rotate(a.jeito * .7 - .35); c.drawImage(copas[Math.floor(a.jeito * 6)][n], -r, -r, r * 2, r * 2); c.restore(); } c.globalAlpha = 1;
    for (const a of altas) delete a._o;
    for (const b of vivos) if (b.tipo === 'corvo' && b.vel > 3.6) corpo(b, corvo, .8);

    // a luz do dia, a noite e o sol pequeno que acompanha
    const n = noite(m), tarde = Math.max(0, 1 - Math.abs(h - .6) / .12), manha = Math.max(0, 1 - h / .12);
    if (tarde + manha > .02) { c.globalCompositeOperation = 'soft-light'; c.fillStyle = `rgba(255,160,84,${.5 * Math.max(tarde, manha * .7)})`; c.fillRect(0, 0, V.w, V.h); c.globalCompositeOperation = 'source-over'; }
    const sol = eu && { x: X(eu.x) + Math.cos(t * .7) * V.z * 1.25, y: Y(eu.y) - V.z * 1.1 + Math.sin(t * 1.1) * V.z * .3 }, bre = Math.max(n * .8, m.chuva * .32);
    if (bre > .02) { const q = 4; if (escuro.width !== Math.ceil(V.w / q) || escuro.height !== Math.ceil(V.h / q)) { escuro.width = Math.ceil(V.w / q); escuro.height = Math.ceil(V.h / q); } ce.globalCompositeOperation = 'source-over'; ce.clearRect(0, 0, escuro.width, escuro.height); ce.fillStyle = `rgba(10,20,44,${bre})`; ce.fillRect(0, 0, escuro.width, escuro.height); if (sol) { ce.globalCompositeOperation = 'destination-out'; const R = V.z * 8 / q, g = ce.createRadialGradient(sol.x / q, sol.y / q, 0, sol.x / q, sol.y / q, R); g.addColorStop(0, 'rgba(0,0,0,.95)'); g.addColorStop(.45, 'rgba(0,0,0,.55)'); g.addColorStop(1, 'rgba(0,0,0,0)'); ce.fillStyle = g; ce.fillRect(0, 0, escuro.width, escuro.height); } c.drawImage(escuro, 0, 0, V.w, V.h); }
    if (sol) { const r = V.z * (.95 + .7 * n), g = c.createRadialGradient(sol.x, sol.y, 0, sol.x, sol.y, r); g.addColorStop(0, 'rgba(255,214,132,.75)'); g.addColorStop(.3, 'rgba(255,184,88,.26)'); g.addColorStop(1, 'rgba(255,170,70,0)'); c.fillStyle = g; c.beginPath(); c.arc(sol.x, sol.y, r, 0, 7); c.fill(); oval(sol.x, sol.y, V.z * .17, V.z * .17, '#ffe9b4'); oval(sol.x, sol.y, V.z * .1, V.z * .1, '#fffbea'); c.strokeStyle = 'rgba(255,226,160,.9)'; c.lineWidth = 1.3; for (const s of [0, 1.05]) { c.beginPath(); c.ellipse(sol.x, sol.y, V.z * .32, V.z * .12, t * .9 + s, 0, 7); c.stroke(); } }
    if (n > .3) for (let i = 0; i < 30; i++) { const x = (i * 37.7) % L + Math.sin(t * .3 + i) * 2, y = (i * 23.3) % A + Math.cos(t * .37 + i * 2) * 2; if (!vis(x, y, 1)) continue; const p = Math.max(0, Math.sin(t * 1.3 + i * 1.7)) * n; mancha(c, X(x), Y(y), V.z * .5, V.z * .5, `rgba(214,240,120,${p * .6})`); oval(X(x), Y(y), 1.6, 1.6, `rgba(240,255,190,${p})`); }
    if (m.chuva > .05) { c.strokeStyle = `rgba(206,222,232,${.34 * m.chuva})`; c.lineWidth = 1.1; c.beginPath(); for (let i = 0; i < 150; i++) { const x = (i * 97.3 + t * 210) % (V.w + 60) - 30, y = (i * 61.7 + t * 900 * (.8 + (i % 5) * .08)) % (V.h + 60) - 30; c.moveTo(x, y); c.lineTo(x + 3, y + 15); } c.stroke(); }
    // quem deu o alarme
    for (const b of vivos) if (m.t - b.chamou < 1.4 && m.t >= b.chamou) { const k = (m.t - b.chamou) / 1.4; c.strokeStyle = `rgba(255,214,190,${.8 * (1 - k)})`; c.lineWidth = 2; c.beginPath(); c.arc(X(b.x), Y(b.y), V.z * (1 + k * 6), 0, 7); c.stroke(); }
    if (eu && e.ferido > 0) { const g = c.createRadialGradient(V.w / 2, V.h / 2, Math.min(V.w, V.h) * .3, V.w / 2, V.h / 2, Math.max(V.w, V.h) * .7); g.addColorStop(0, 'rgba(150,20,20,0)'); g.addColorStop(1, `rgba(150,20,20,${.7 * e.ferido})`); c.fillStyle = g; c.fillRect(0, 0, V.w, V.h); }
  };
  return V;
}
