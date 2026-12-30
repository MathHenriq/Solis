// O bosque: chão, árvores, comida, tempo e corpos. O mundo diz o que cada corpo percebe e sente; o que isso significa
// fica por conta da mente (mente.js). O estado é dado simples: dá pra guardar em JSON e copiar inteiro.
import { limita, genesNovos, novaMente, aprende, opiniao, rancor, decide, reforca, escolheTatica } from './mente.js';

const H = (x, y) => Math.sqrt(x * x + y * y);
export const L = 130, A = 90, DIA = 240, CEL = 5;
const NX = L / CEL, NY = A / CEL;
export const LAGO = { x: 96, y: 24, rx: 17, ry: 11 };
export const BICHOS = {
  veado: { olho: 32, reconhece: 24, anda: 1.3, corre: 9.2, forca: .42, fome: 1 / 170, vida: 11 },
  corvo: { olho: 46, reconhece: 42, anda: 3.2, corre: 11, forca: .22, fome: 1 / 150, vida: 14 },
  lobo: { olho: 40, reconhece: 34, anda: 1.7, corre: 9.3, forca: .68, fome: 1 / 420, vida: 13 },
};
const NOMES = { veado: ['Aruá', 'Cedro', 'Jaci', 'Bruma', 'Tauá', 'Ipê', 'Névoa', 'Caiu', 'Araçá', 'Lume', 'Orvalho', 'Taquara', 'Sereno', 'Folha', 'Mirim', 'Guará'],
  corvo: ['Breu', 'Tinta', 'Fuligem', 'Prego', 'Noite', 'Carvão', 'Graúna', 'Piche', 'Agulha', 'Sombra', 'Ferrugem', 'Eco'], lobo: ['Cinza', 'Geada', 'Rastro', 'Uivo', 'Lasca', 'Trovão'] };

export const rnd = m => { let t = m.s = (m.s + 0x6D2B79F5) | 0; t = Math.imul(t ^ t >>> 15, 1 | t); t ^= t + Math.imul(t ^ t >>> 7, 61 | t); return ((t ^ t >>> 14) >>> 0) / 4294967296; };
export const dist = (a, b) => H(a.x - b.x, a.y - b.y);
export const naAgua = (x, y, f = 1) => ((x - LAGO.x) / LAGO.rx) ** 2 + ((y - LAGO.y) / LAGO.ry) ** 2 < f;
export const hora = m => (m.t % DIA) / DIA;                 // 0 = amanhecer; ,65 = anoitece
export const noite = m => { const h = hora(m); return h > .66 ? Math.min(1, (h - .66) / .06, (1 - h) / .05) : 0; };
export const copia = m => structuredClone(m);

export function novoMundo(semente = 1) {
  const m = { s: semente * 7919 | 0, t: 0, dia: 0, prox: 1, arvores: [], comida: [], cheiros: [], capim: new Array(NX * NY).fill(1), bichos: [], pessoas: [], sons: [], chuva: 0, chove: 0, fatos: [], conta: {} };
  const bosques = [[24, 26], [30, 64], [66, 70], [108, 66], [60, 22]];
  for (const [bx, by] of bosques) for (let i = 0; i < 19; i++) planta(m, bx + (rnd(m) + rnd(m) - 1) * 19, by + (rnd(m) + rnd(m) - 1) * 17, .7 + rnd(m) * .3);
  for (let i = 0; i < 26; i++) planta(m, rnd(m) * L, rnd(m) * A, .5 + rnd(m) * .5);
  for (let i = 0; i < 9; i++) moita(m, 8 + rnd(m) * (L - 16), 8 + rnd(m) * (A - 16), 1, null);
  for (let i = 0; i < 13; i++) nasceBicho(m, 'veado', bosques[i % 3]);
  for (let i = 0; i < 9; i++) nasceBicho(m, 'corvo', bosques[i % 5]);
  for (let i = 0; i < 3; i++) nasceBicho(m, 'lobo', bosques[3]);
  amanhece(m);
  return m;
}
export function planta(m, x, y, idade, de = null) {
  if (x < 3 || y < 3 || x > L - 3 || y > A - 3 || naAgua(x, y, 1.35)) return null;
  for (const a of m.arvores) if (H(a.x - x, a.y - y) < (a.toco ? 1.4 : 3.2)) return null;
  const a = { id: m.prox++, x, y, idade, porte: 2.5 + rnd(m) * 1.7, jeito: rnd(m), golpe: 0, toco: false };
  m.arvores.push(a); if (de) cheira(m, x, y, de, 1); return a;
}
export function moita(m, x, y, idade, de) {
  if (x < 2 || y < 2 || x > L - 2 || y > A - 2 || naAgua(x, y, 1.2)) return null;
  const c = { id: m.prox++, tipo: 'moita', x, y, idade, q: idade >= 1 ? 1 : 0, de }; m.comida.push(c); if (de) cheira(m, x, y, de, 1); return c;
}
const cheira = (m, x, y, id, f) => { m.cheiros.push({ x, y, id, f }); if (m.cheiros.length > 90) m.cheiros.shift(); };
export function nasceBicho(m, tipo, onde, mae, pai) {
  const g = genesNovos(() => rnd(m), mae?.genes, pai?.genes), n = NOMES[tipo], usados = new Set(m.bichos.map(b => b.nome));
  const nome = n.find(x => !usados.has(x)) || n[Math.floor(rnd(m) * n.length)] + ' ' + (2 + Math.floor(rnd(m) * 8));
  const b = { id: m.prox++, tipo, nome, x: limita(onde[0] + (rnd(m) - .5) * 12, 2, L - 2), y: limita(onde[1] + (rnd(m) - .5) * 12, 2, A - 2), dir: rnd(m) * 6.28, vel: 0,
    idade: mae ? 0 : 1 + rnd(m) * 8, galhada: tipo === 'veado' && rnd(m) < .45, mae: mae?.id || 0, casa: { x: onde[0], y: onde[1] }, genes: g, mente: novaMente(tipo, g),
    corpo: { fome: .2 + rnd(m) * .3, sono: rnd(m) * .4, dor: 0, susto: 0, alarme: 0, medo: 0, cansaco: 0, comendo: 0, abrigo: 0, vida: 1 }, faz: 'procurar', alvo: null, pensa: rnd(m) * .5, chamou: -99, foco: null, op: 0, ameaca: 0, tatica: null, tenta: null };
  m.bichos.push(b); return b;
}
export function entraPessoa(m, id, x = L / 2, y = A / 2) {
  const p = { id, x, y, dir: 0, vx: 0, vy: 0, mao: 'nada', vida: 1, espera: 0, ritmo: 'parado' }; m.pessoas.push(p); return p;
}

// ---- o que a pessoa faz no mundo. Só efeito físico: barulho, sombra que some, comida que aparece, dor ----
export function age(m, p) {
  if (p.espera > 0) return null; p.espera = .55;
  const fx = p.x + Math.cos(p.dir) * 1.1, fy = p.y + Math.sin(p.dir) * 1.1;
  if (p.mao === 'ferro') {
    const b = m.bichos.filter(b => H(b.x - fx, b.y - fy) < 1.9).sort((a, c) => dist(a, p) - dist(c, p))[0];
    if (b) { fere(m, b, .3, 'gente:' + p.id); return 'golpe'; }
    const a = m.arvores.filter(a => !a.toco && H(a.x - fx, a.y - fy) < 2.6).sort((a, c) => dist(a, p) - dist(c, p))[0];
    if (!a) return null;
    a.golpe += .17 / Math.max(.3, a.idade); som(m, a.x, a.y, .22, 24);
    if (a.golpe < 1) return 'corte';
    a.toco = true; a.caiu = m.t; a.para = Math.atan2(a.y - p.y, a.x - p.x); som(m, a.x, a.y, .95, 40); cheira(m, a.x, a.y, p.id, 1); conta(m, p.id, 'cortou');
    return 'queda';
  }
  if (p.mao === 'muda') { const ok = rnd(m) < .5 ? planta(m, fx, fy, .12, p.id) : moita(m, fx, fy, .35, p.id); if (ok) conta(m, p.id, 'plantou'); return ok ? 'plantou' : null; }
  if (p.mao === 'comida') { for (let i = 0; i < 3; i++) m.comida.push({ id: m.prox++, tipo: 'grao', x: fx + (rnd(m) - .5) * 1.6, y: fy + (rnd(m) - .5) * 1.6, q: 1, idade: 1, de: p.id }); cheira(m, fx, fy, p.id, .8); conta(m, p.id, 'deu'); return 'deu'; }
  return null;
}
const conta = (m, id, o) => { const c = m.conta[id] ||= { cortou: 0, plantou: 0, deu: 0, atacado: 0 }; c[o]++; };
export function som(m, x, y, f, r) {
  m.sons.push({ x, y, f, r, t: m.t }); if (m.sons.length > 24) m.sons.shift();
  for (const b of m.bichos) { const d = H(b.x - x, b.y - y); if (d < r) { b.corpo.susto = Math.max(b.corpo.susto, f * (1 - d / r) * (1.2 - .6 * b.genes.ousadia)); b.ouviu = m.t; } }
}
function fere(m, b, q, quem) { b.corpo.dor = Math.min(1, b.corpo.dor + q * 2.2); b.corpo.vida -= q; b.corpo.medo = 1; b.pensa = 0; if (b.corpo.vida <= 0) morre(m, b, quem); }
function morre(m, b, porque) {
  b.morto = true; m.comida.push({ id: m.prox++, tipo: 'carne', x: b.x, y: b.y, q: b.tipo === 'corvo' ? 1 : 5, idade: 1, de: null });
  fato(m, 'morreu', b, porque); conta(m, 'mundo', 'cortou');
}
const fato = (m, o, b, porque) => { m.fatos.push({ t: m.t, o, nome: b.nome, tipo: b.tipo, porque }); if (m.fatos.length > 40) m.fatos.shift(); };

export function sombra(m, x, y) {
  let s = 0;
  for (const a of m.arvores) if (!a.toco) { const r = a.porte * a.idade + 1.6, d = H(a.x - x, a.y - y); if (d < r) s += 1 - d / r * .6; }
  return Math.min(1, s);
}

// ---- o passo do mundo ----
export function passo(m, dt) {
  m.t += dt;
  const d = Math.floor(m.t / DIA); if (d !== m.dia) { m.dia = d; amanhece(m); }
  m.chuva += ((m.chove ? 1 : 0) - m.chuva) * dt / 6;
  for (const p of m.pessoas) {
    const v = H(p.vx, p.vy); p.ritmo = v < .15 ? 'parado' : v < 2.6 ? 'anda' : 'corre'; if (v > .1) p.dir = Math.atan2(p.vy, p.vx);
    anda(m, p, p.vx * dt, p.vy * dt, .45); p.espera = Math.max(0, p.espera - dt); p.vida = Math.min(1, p.vida + dt / 60);
  }
  if ((m.lento = (m.lento || 0) + dt) > 2) { lento(m, m.lento); m.lento = 0; }
  const esc = noite(m);
  for (const b of m.bichos) if (!b.morto) corpo(m, b, dt, esc);
  if (m.bichos.some(b => b.morto)) m.bichos = m.bichos.filter(b => !b.morto);
}
function lento(m, dt) {
  for (let i = 0; i < m.capim.length; i++) m.capim[i] = Math.min(1, m.capim[i] + dt / 420 * (1 + m.chuva));
  for (const a of m.arvores) if (!a.toco && a.idade < 1) a.idade = Math.min(1, a.idade + dt / (DIA * 7));
  for (const c of m.comida) if (c.tipo === 'moita') { if (c.idade < 1) c.idade += dt / (DIA * .9); else c.q = Math.min(1, c.q + dt / 130); }
  m.comida = m.comida.filter(c => c.tipo === 'moita' || (c.q > .05 && (c.velho = (c.velho || 0) + dt) < DIA * (c.tipo === 'carne' ? 1 : .8)));
  for (const c of m.cheiros) c.f -= dt / (DIA * 2.5);
  m.cheiros = m.cheiros.filter(c => c.f > .05);
  if (rnd(m) < dt / 70) m.chove = m.chove ? 0 : rnd(m) < .4 ? 1 : 0;
}
function amanhece(m) {
  for (const a of m.arvores) if (!a.toco && a.idade > .6) for (let i = 0; i < 2; i++) if (rnd(m) < .55 * a.idade) m.comida.push({ id: m.prox++, tipo: 'bolota', x: a.x + (rnd(m) - .5) * a.porte * 1.8, y: a.y + (rnd(m) - .5) * a.porte * 1.8, q: 1, idade: 1, de: null });
  // o toco apodrece devagar, e às vezes uma árvore nasce de uma bolota esquecida
  m.arvores = m.arvores.filter(a => !(a.toco && m.t - (a.caiu || 0) > DIA * 9));
  if (rnd(m) < .5) { const a = m.arvores[Math.floor(rnd(m) * m.arvores.length)]; if (a && !a.toco) planta(m, a.x + (rnd(m) - .5) * 14, a.y + (rnd(m) - .5) * 14, .1); }
  if (!m.dia) return;
  for (const b of m.bichos) { b.idade++; if (b.idade > BICHOS[b.tipo].vida + rnd(m) * 5) { b.corpo.vida = 0; b.morto = true; fato(m, 'velhice', b); } }
  m.bichos = m.bichos.filter(b => !b.morto);
  for (const [tipo, teto] of [['veado', 18], ['corvo', 13], ['lobo', 4]]) {
    const g = m.bichos.filter(b => b.tipo === tipo && b.idade > 1), bons = g.filter(b => b.corpo.fome < .55 && b.corpo.vida > .6);
    let filhos = 0;
    for (const mae of bons) if (m.bichos.filter(b => b.tipo === tipo).length < teto && rnd(m) < (tipo === 'lobo' ? .10 : .34) && filhos < 3) { const pai = bons[Math.floor(rnd(m) * bons.length)]; const f = nasceBicho(m, tipo, [mae.x, mae.y], mae, pai); f.casa = { ...mae.casa }; filhos++; fato(m, 'nasceu', f); }
    if (g.length < (tipo === 'lobo' ? 2 : 4)) { const f = nasceBicho(m, tipo, [rnd(m) < .5 ? 3 : L - 3, 10 + rnd(m) * (A - 20)]); fato(m, 'chegou', f); } // vem de fora do bosque
  }
}
function anda(m, o, dx, dy, r) {
  let x = limita(o.x + dx, 1, L - 1), y = limita(o.y + dy, 1, A - 1);
  if (o.tipo !== 'corvo') {
    if (naAgua(x, y)) { const a = Math.atan2((y - LAGO.y) / LAGO.ry, (x - LAGO.x) / LAGO.rx); x = LAGO.x + Math.cos(a) * LAGO.rx * 1.01; y = LAGO.y + Math.sin(a) * LAGO.ry * 1.01; }
    for (const a of m.arvores) if (!a.toco && a.idade > .3) { const d = H(x - a.x, y - a.y), k = .4 * a.idade + r; if (d < k && d > .001) { x = a.x + (x - a.x) / d * k; y = a.y + (y - a.y) / d * k; } }
  }
  o.x = x; o.y = y;
}

// ---- o que o bicho percebe de alguém, em pistas soltas. É aqui que "quem é" e "o que traz" viram sinais ----
export function pistasDe(m, b, o, d) {
  const e = BICHOS[b.tipo], alcance = e.olho * (1 - .35 * noite(m) - .15 * m.chuva);
  if (d > alcance) return null;
  const f = (1 - .8 * d / alcance) ** 1.5; // quem está perto pesa; quem está no fundo da vista, quase nada
  if (o.tipo) return { ['forma:' + o.tipo]: f };
  const p = { 'forma:gente': f, ['passo:' + o.ritmo]: f }, rec = d < e.reconhece ? (1 - .7 * d / e.reconhece) ** 1.2 : 0;
  if (rec) { p['gente:' + o.id] = rec; if (o.mao !== 'nada') p['mao:' + o.mao] = rec * .8; }
  return p;
}
const cela = (x, y) => Math.floor(y / 15) * 9 + Math.floor(x / 15);

function pensar(m, b, dt, esc) {
  const c = b.corpo, e = BICHOS[b.tipo], g = b.genes, me = b.mente, tudo = { ['lugar:' + cela(b.x, b.y)]: .5 };
  let foco = null, menor = 1e9, op = 0, pistasFoco = null, aliados = 0, cria = 0;
  for (const p of m.pessoas) {
    const d = dist(b, p), q = pistasDe(m, b, p, d); if (!q) continue;
    for (const k in q) tudo[k] = Math.max(tudo[k] || 0, q[k]);
    const o = opiniao(me, q), peso = d * (1.2 - Math.abs(o)); if (peso < menor) { menor = peso; foco = p; op = o; pistasFoco = q; }
  }
  let presa = null, dp = 1e9;
  for (const o of m.bichos) {
    if (o === b || o.morto) continue; const d = dist(b, o); if (d > e.olho) continue;
    if (o.tipo === b.tipo) { if (d < 14) aliados++; if (o.mae === b.id && o.idade < 2 && d < 14) cria = 1; }
    else if (o.tipo === 'lobo') { const q = pistasDe(m, b, o, d); if (!q) continue; const caca = o.faz === 'cacar' ? 1 : .45; for (const k in q) { q[k] *= caca; tudo[k] = Math.max(tudo[k] || 0, q[k]); } const x = opiniao(me, q), peso = d * (1.2 - Math.abs(x)); if (x < 0 && peso < menor) { menor = peso; foco = o; op = x; pistasFoco = q; } }
    else if (b.tipo === 'lobo' && o.tipo === 'veado' && d < 34) { const v = d * (o.idade < 1.5 ? .6 : 1) * (.5 + o.corpo.vida); if (v < dp) { dp = v; presa = o; } }
  }
  for (const s of m.cheiros) { const d = H(s.x - b.x, s.y - b.y); if (d < 5) { const k = 'gente:' + s.id; tudo[k] = Math.max(tudo[k] || 0, .55 * s.f * (1 - d / 6)); } }
  if (c.comendo > .1) tudo['boca:' + b.come] = 1; // o prazer de comer já tem dono: a comida. Só sobra crédito pra quem estava perto se algo veio a mais

  c.abrigo = sombra(m, b.x, b.y) * (.55 + .45 * Math.max(m.chuva, esc));
  aprende(me, g, c, tudo, dt, m.t);

  // onde comer: o que se vê, pesado pela distância e pelo que se espera do lugar
  let comida = null, nota = 0;
  if (b.tipo !== 'lobo' || c.fome > .3) for (const f of m.comida) {
    if (f.q < .25 || (f.idade < 1) || (b.tipo === 'veado' && f.tipo === 'carne') || (b.tipo === 'lobo' && f.tipo !== 'carne')) continue;
    const d = H(f.x - b.x, f.y - b.y); if (d > 26) continue;
    const foge = foco && op < 0 ? Math.max(0, -op) * Math.exp(-H(f.x - foco.x, f.y - foco.y) / 10) * 1.6 : 0;
    const n = (f.tipo === 'grao' ? 1.3 : f.tipo === 'moita' ? 1.15 : 1) * (1 + .6 * (me.v['lugar:' + cela(f.x, f.y)] || 0)) / (1 + d / 9) - foge; if (n > nota) { nota = n; comida = f; }
  }
  const capim = b.tipo === 'veado' && m.capim[Math.floor(b.y / CEL) * NX + Math.floor(b.x / CEL)] > .25;
  const forcaOutro = foco ? (foco.tipo ? .8 : foco.mao === 'ferro' ? .72 : .5) + (foco.tipo ? 0 : .1) : 0;
  const forca = e.forca * (b.galhada ? 1.7 : 1) * (b.idade < 1.2 ? .4 : 1) * c.vida;
  const s = { fome: c.fome, sono: c.sono + esc * (b.tipo === 'lobo' ? 0 : .5), medo: c.medo, d: foco ? dist(b, foco) : 99, op, rancor: pistasFoco ? rancor(me, pistasFoco) : 0, cria, basta: (b.basta || 0) > m.t, aliados: Math.min(5, aliados) * (b.tipo === 'corvo' ? 1.1 : b.tipo === 'lobo' ? 1.2 : .45), forca, forcaOutro, emJogo: Math.min(1, .75 * cria + Math.max(0, me.v['lugar:' + cela(b.x, b.y)] || 0) + (b.tipo === 'corvo' ? .3 : b.tipo === 'lobo' ? .35 : 0)), comida: !!comida || capim, ehPresa: !!presa && c.fome > .45 };
  const antes = b.faz, r = decide(me, g, s, () => rnd(m));
  b.faz = r.acao; b.foco = foco ? (foco.tipo ? { b: foco.id } : { p: foco.id }) : null; b.op = op; b.ameaca = r.ameaca; b.u = r.u; b.comida = comida?.id || 0;

  // o que tentei com alguém funcionou? compara o perigo de agora com o de quando comecei
  if (b.tenta && (m.t - b.tenta.t > 5 || b.faz !== b.tenta.acao)) { reforca(me.acoes, b.tenta.acao, limita((b.tenta.ameaca - r.ameaca) * 2.5 - c.dor * 1.5), g); b.tenta = null; }
  if (!b.tenta && (b.faz === 'fugir' || b.faz === 'enfrentar')) b.tenta = { acao: b.faz, t: m.t, ameaca: r.ameaca };

  if (b.faz === 'fugir' || b.faz === 'enfrentar') {
    if (b.faz === 'fugir') c.medo = Math.min(1, c.medo + .35); // quem encara escolheu: esse esforço não vira culpa do outro
    // o grito: quem ouve leva um susto menor e aprende com ele, sem ter visto nada
    if (m.t - b.chamou > 7 && r.ameaca > .16 && rnd(m) < g.social) { b.chamou = m.t; for (const o of m.bichos) if (o !== b && (o.tipo === b.tipo || b.tipo === 'corvo') && dist(o, b) < (b.tipo === 'corvo' ? 30 : 18)) o.corpo.alarme = Math.max(o.corpo.alarme, .55 * (.4 + o.genes.social)); }
  }
  if (b.faz === 'cacar') { if (antes !== 'cacar' || b.presa !== presa.id) { b.presa = presa.id; b.tatica = escolheTatica(me, () => rnd(m)); b.desde = m.t; b.lado = rnd(m) < .5 ? 1 : -1; } }
  else if (antes === 'cacar' && b.tatica) { reforca(me.taticas, b.tatica, -.4, g); b.tatica = null; }
  if (b.faz === 'procurar' && (!b.vai || m.t > b.vai.t || H(b.vai.x - b.x, b.vai.y - b.y) < 2)) b.vai = passeio(m, b);
}
// passear: sorteia uns lugares e vai pro que promete mais (a lembrança do lugar, o bando, a sombra)
function passeio(m, b) {
  const bando = m.bichos.filter(o => o !== b && o.tipo === b.tipo && dist(o, b) < 40), cx = bando.reduce((s, o) => s + o.x, 0) / (bando.length || 1), cy = bando.reduce((s, o) => s + o.y, 0) / (bando.length || 1);
  let melhor = null, nota = -9;
  for (let i = 0; i < 6; i++) {
    const a = rnd(m) * 6.28, r = 6 + rnd(m) * (b.tipo === 'veado' ? 16 : 30), x = limita(b.x + Math.cos(a) * r, 3, L - 3), y = limita(b.y + Math.sin(a) * r, 3, A - 3); if (naAgua(x, y, 1.2)) continue;
    let n = 1.6 * (b.mente.v['lugar:' + cela(x, y)] || 0) + rnd(m) * .5 - H(x - b.casa.x, y - b.casa.y) / 90; if (bando.length) n -= H(x - cx, y - cy) / 60 * b.genes.social;
    if (b.tipo === 'veado') n += .4 * m.capim[Math.floor(y / CEL) * NX + Math.floor(x / CEL)]; if (n > nota) { nota = n; melhor = { x, y, t: m.t + 14 }; }
  }
  return melhor || { x: b.casa.x, y: b.casa.y, t: m.t + 10 };
}

function corpo(m, b, dt, esc) {
  const c = b.corpo, e = BICHOS[b.tipo];
  c.fome = Math.min(1, c.fome + dt * e.fome * (b.faz === 'fugir' ? 1.6 : b.faz === 'descansar' ? .6 : 1)); c.sono = limita(c.sono + (b.faz === 'descansar' ? -dt / 30 : dt / 150), 0, 1);
  c.dor *= Math.exp(-dt / 6); c.susto *= Math.exp(-dt / 2.2); c.alarme *= Math.exp(-dt / 3); c.medo *= Math.exp(-dt / 9); c.cansaco = limita(c.cansaco + (b.faz === 'fugir' && b.vel > 4 ? dt / 9 : -dt / 14), 0, 1); c.comendo *= Math.exp(-dt / .8);
  c.vida = limita(c.vida + (c.fome > .97 ? -dt / 260 : dt / 160), 0, 1); if (c.vida <= 0) return morre(m, b, 'fome');
  if ((b.pensa -= dt) <= 0) { pensar(m, b, .5, esc); b.pensa = .45 + rnd(m) * .1; }
  const foco = b.foco ? (b.foco.p ? m.pessoas.find(p => p.id === b.foco.p) : m.bichos.find(o => o.id === b.foco.b)) : null;
  let tx = b.x, ty = b.y, v = 0;
  switch (b.faz) {
    case 'fugir': if (foco) { const a = Math.atan2(b.y - foco.y, b.x - foco.x) + Math.sin(b.id * 7) * .5; tx = b.x + Math.cos(a) * 9; ty = b.y + Math.sin(a) * 9; if (tx < 2 || tx > L - 2 || ty < 2 || ty > A - 2) { tx = L / 2; ty = A / 2; } v = e.corre * (.75 + .25 * c.vida) * (b.idade < 1 ? .85 : 1); } break;
    case 'enfrentar': if (foco) { tx = foco.x; ty = foco.y; v = e.corre * .8; if (dist(b, foco) < 1.5 && !(b.bate > m.t)) { b.bate = m.t + 1.6; b.basta = m.t + 14 + rnd(m) * 14; /* investe e se afasta */ if (foco.tipo) fere(m, foco, .1, b.nome); else { foco.vida -= e.forca * .28; conta(m, foco.id, 'atacado'); } } } break;
    case 'vigiar': if (foco) b.dir += limita(Math.atan2(Math.sin(Math.atan2(foco.y - b.y, foco.x - b.x) - b.dir), Math.cos(Math.atan2(foco.y - b.y, foco.x - b.x) - b.dir)), -4 * dt, 4 * dt); break;
    case 'chegar': if (foco) { const d = dist(b, foco); if (d > 2.4) { tx = foco.x; ty = foco.y; v = e.anda * (d > 8 ? 1.3 : .8); } } break;
    case 'comer': {
      const f = b.comida && m.comida.find(f => f.id === b.comida);
      if (f) { if (H(f.x - b.x, f.y - b.y) > .9) { tx = f.x; ty = f.y; v = e.anda * 1.5; } else come(m, b, f, dt); }
      else if (b.tipo === 'veado') { const i = Math.floor(b.y / CEL) * NX + Math.floor(b.x / CEL); if (m.capim[i] > .1) { m.capim[i] -= dt / 26; c.fome = Math.max(0, c.fome - dt / 22); c.comendo = Math.max(c.comendo, .32); b.come = 'capim'; } }
      break;
    }
    case 'cacar': {
      const p = m.bichos.find(o => o.id === b.presa); if (!p || p.morto) break; const d = dist(b, p); tx = p.x; ty = p.y; v = e.corre;
      if (b.tatica === 'rodear' && d > 9) { const a = Math.atan2(p.y - b.y, p.x - b.x) + b.lado * .8; tx = b.x + Math.cos(a) * 6; ty = b.y + Math.sin(a) * 6; v = e.corre * .75; }
      if (b.tatica === 'esperar' && d > 10) { v = .5; if (m.t - b.desde > 14) { reforca(b.mente.taticas, 'esperar', -.5, b.genes); b.tatica = 'direto'; b.desde = m.t; } }
      if (m.t - b.desde > 11 && b.tatica !== 'esperar') { reforca(b.mente.taticas, b.tatica, -.5, b.genes); b.tatica = null; b.corpo.fome = Math.max(.3, b.corpo.fome - .18); b.faz = 'descansar'; break; }
      if (d < 1.5 && !(b.bate > m.t)) { b.bate = m.t + .8; fere(m, p, .3, 'lobo'); reforca(b.mente.taticas, b.tatica || 'direto', p.morto ? 1 : .5, b.genes); }
      break;
    }
    case 'procurar': if (b.vai) { tx = b.vai.x; ty = b.vai.y; v = e.anda; } break;
    case 'descansar': { if (c.abrigo < .4 && !b.cama) b.cama = cama(m, b); if (b.cama && H(b.cama.x - b.x, b.cama.y - b.y) > 1.2 && m.t < b.cama.t) { tx = b.cama.x; ty = b.cama.y; v = e.anda; } else if (b.cama && m.t > b.cama.t) b.cama = null; break; }
  }
  const d = H(tx - b.x, ty - b.y);
  b.vel += ((d > .2 ? v : 0) - b.vel) * Math.min(1, dt * 5);
  if (b.vel > .05 && d > .05) {
    const a = Math.atan2(ty - b.y, tx - b.x), gira = Math.atan2(Math.sin(a - b.dir), Math.cos(a - b.dir)), lim = (b.vel > 4 ? 6 : 3.5) * dt; b.dir += limita(gira, -lim, lim);
    let dx = Math.cos(b.dir) * b.vel * dt, dy = Math.sin(b.dir) * b.vel * dt;
    for (const o of m.bichos) if (o !== b && o.tipo === b.tipo) { const q = dist(o, b); if (q < 1.6 && q > .01) { dx += (b.x - o.x) / q * dt * .9; dy += (b.y - o.y) / q * dt * .9; } }
    anda(m, b, dx, dy, .35);
  }
}
function cama(m, b) { let melhor = null, n = -9; for (const a of m.arvores) if (!a.toco && a.idade > .5) { const d = dist(a, b); if (d < 40) { const x = -d / 20 + (b.mente.v['lugar:' + cela(a.x, a.y)] || 0); if (x > n) { n = x; melhor = { x: a.x + Math.cos(b.id) * 1.3, y: a.y + Math.sin(b.id) * 1.3, t: m.t + 25 }; } } } return melhor; }
function come(m, b, f, dt) {
  const q = Math.min(f.q, dt / (f.tipo === 'carne' ? 1.2 : 1.6)); f.q -= q; const vale = b.tipo === 'corvo' ? .5 : b.tipo === 'lobo' ? .3 : f.tipo === 'bolota' ? .2 : .3;
  b.corpo.fome = Math.max(0, b.corpo.fome - q * vale); b.corpo.comendo = 1; b.come = f.tipo; if (f.q <= .04 && f.tipo !== 'moita') f.q = 0;
}
