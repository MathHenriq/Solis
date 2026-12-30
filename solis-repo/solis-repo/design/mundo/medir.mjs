// A medida: quão perto dá pra chegar de um bicho antes de ele fugir (a "distância de fuga", a mesma que biólogos usam no
// campo). Vários mundos por perfil; no fim, a mesma prova pra todos: alguém de mãos vazias anda até o bicho, devagar.
// node medir.mjs [quantos bosques] [dias] [seco: não grava] [perfis] [primeira semente]   → resultado.json
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { novoMundo, passo, entraPessoa, copia, dist, naAgua, rnd, hora, DIA, L, A } from './mundo.js';
import { vive, PERFIS } from './perfis.js';

export function historia(semente, chave, dias, mexe) {
  const m = novoMundo(semente); let p = null;
  if (chave.endsWith('*')) { chave = chave.slice(0, -1); mexe = m => m.bichos.forEach(b => b.mente.fixa = 1); }
  if (chave !== 'ninguem') p = entraPessoa(m, 'pessoa', 64, 47);
  while (m.t < DIA * (dias + .3)) { if (p) vive(m, p, PERFIS[chave]); passo(m, .2); mexe?.(m); }
  m.pessoas = [];
  return m;
}
export function distanciaDeFuga(mundo, alvo, id, conta) {
  const m = copia(mundo), b = m.bichos.find(b => b.id === alvo.id); let a = rnd(m) * 6.28, x, y, n = 0;
  do { x = b.x + Math.cos(a) * 38; y = b.y + Math.sin(a) * 38; a += .6; } while (n++ < 12 && (x < 1 || y < 1 || x > L - 1 || y > A - 1 || naAgua(x, y, 1.1)));
  x = Math.max(1, Math.min(L - 1, x)); y = Math.max(1, Math.min(A - 1, y));
  const p = entraPessoa(m, id, x, y), fim = m.t + 70;
  while (m.t < fim) {
    const d = dist(p, b); if (b.morto) return null;
    if ((b.faz === 'fugir' || b.faz === 'enfrentar') && b.foco?.p === id) { if (conta) conta[b.faz]++; return d; }
    if (d < 1.8) { if (conta) conta.deixou++; return 0; }
    const g = Math.atan2(b.y - p.y, b.x - p.x); p.vx = Math.cos(g) * 1.5; p.vy = Math.sin(g) * 1.5; passo(m, .2);
  }
  return null; // não alcançou a tempo, ou outro bicho atrapalhou: não conta
}
function roda({ sementes, dias }) {
  const fora = [];
  for (const [semente, chave] of sementes) {
    // "troca": o bosque de quem cuidou, com as cabeças de quem viveu com o machado (a mesma pessoa nos dois)
    const m = historia(semente, chave === 'troca' ? 'cuida' : chave, dias);
    if (chave === 'troca') { const o = historia(semente, 'perto', dias); for (const t of ['veado', 'corvo', 'lobo']) { const de = o.bichos.filter(b => b.tipo === t); m.bichos.filter(b => b.tipo === t).forEach((b, i) => { if (de.length) b.mente = copia(de[i % de.length].mente); }); } }
    const r = { semente, chave, conta: m.conta.pessoa || null, arvores: m.arvores.filter(a => !a.toco).length };
    const l = m.bichos.filter(b => b.tipo !== 'lobo' && b.idade >= 1); for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(rnd(m) * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
    for (const [nome, id] of [['mesma', 'pessoa'], ['outra', 'desconhecida']]) { const q = r[nome + 'Fez'] = { fugir: 0, enfrentar: 0, deixou: 0 }, v = l.slice(0, 9).map(b => distanciaDeFuga(m, b, id, q)).filter(x => x !== null); r[nome] = v.reduce((a, b) => a + b, 0) / v.length; r[nome + 'N'] = v.length; r[nome + 'Toca'] = v.filter(x => x === 0).length / v.length; }
    fora.push(r);
  }
  return fora;
}
if (!isMainThread) parentPort.postMessage(roda(workerData));
else if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const N = +process.argv[2] || 24, dias = +process.argv[3] || 6, chaves = (process.argv[5] || ['ninguem', ...Object.keys(PERFIS), 'troca', 'ninguem*', 'cuida*', 'longe*', 'perto*'].join()).split(','), tudo = [];
  // os pesos da mente foram acertados nos bosques 1 a 20; a prova usa outros, que ela nunca viu
  const DE = +process.argv[6] || 101; for (let s = DE; s < DE + N; s++) for (const c of chaves) tudo.push([s, c]);
  const T = 4, r = (await Promise.all([...Array(T)].map((_, k) => new Promise((ok, no) => { const w = new Worker(fileURLToPath(import.meta.url), { workerData: { sementes: tudo.filter((_, i) => i % T === k), dias } }); w.on('message', ok); w.on('error', no); })))).flat();
  let s = 12345; const rd = () => ((s = Math.imul(s, 1103515245) + 12345 & 0x7fffffff) / 0x7fffffff);
  const media = l => l.reduce((a, b) => a + b, 0) / l.length;
  const faixa = l => { const v = []; for (let i = 0; i < 4000; i++) v.push(media(l.map(() => l[Math.floor(rd() * l.length)]))); v.sort((a, b) => a - b); return [v[100], v[3899]]; };
  const res = { mundos: N, dias, grupos: {} };
  for (const c of chaves) { const g = r.filter(x => x.chave === c); res.grupos[c] = { nome: c === 'troca' ? 'só cuida, com a cabeça de quem viu o machado' : c.startsWith('ninguem') ? 'ninguém nunca entrou' + (c.endsWith('*') ? ' (sem aprender)' : '') : PERFIS[c.replace('*', '')].nome + (c.endsWith('*') ? ' (sem aprender)' : ''), cortou: media(g.map(x => x.conta?.cortou || 0)), atacado: media(g.map(x => x.conta?.atacado || 0)), atacadoIc: faixa(g.map(x => x.conta?.atacado || 0)) };
    for (const q of ['mesma', 'outra']) { const l = g.map(x => x[q]).filter(Number.isFinite); res.grupos[c][q] = { media: media(l), ic: faixa(l), toca: media(g.map(x => x[q + 'Toca']).filter(Number.isFinite)), encara: media(g.map(x => x[q + 'Fez']).map(f => f.enfrentar / Math.max(1, f.enfrentar + f.fugir))), n: l.length, porMundo: l.map(x => +x.toFixed(1)) }; } }
  // comparação em par: o mesmo bosque nos dois perfis, então a diferença não carrega a sorte do bosque
  const par = (a, qa, b, qb) => { const x = r.filter(g => g.chave === a), l = x.map(g => g[qa] - r.find(h => h.chave === b && h.semente === g.semente)?.[qb]).filter(Number.isFinite); return { media: media(l), ic: faixa(l), n: l.length, maior: l.filter(v => v > 0).length }; };
  res.pares = {}; for (const [n, a, qa, b, qb] of [['perto menos longe', 'perto', 'mesma', 'longe', 'mesma'], ['perto menos longe, sem aprender', 'perto*', 'mesma', 'longe*', 'mesma'], ['cuida menos nunca entrou', 'cuida', 'mesma', 'ninguem', 'mesma'], ['cuida menos nunca entrou, sem aprender', 'cuida*', 'mesma', 'ninguem*', 'mesma'], ['longe menos nunca entrou', 'longe', 'mesma', 'ninguem', 'mesma'], ['fere: você menos um estranho', 'fere', 'mesma', 'fere', 'outra'], ['perto: você menos um estranho', 'perto', 'mesma', 'perto', 'outra'], ['cabeça trocada menos a própria', 'troca', 'mesma', 'cuida', 'mesma']]) if (chaves.includes(a) && chaves.includes(b)) { const p = res.pares[n] = par(a, qa, b, qb); console.log(n.padEnd(42), p.media.toFixed(1), p.ic.map(x => x.toFixed(1)).join(' a '), `maior em ${p.maior} de ${p.n}`); }
  if (process.argv[4] !== 'seco') writeFileSync(new URL('./resultado.json', import.meta.url), JSON.stringify(res, null, 1));
  for (const c of chaves) { const g = res.grupos[c]; console.log(g.nome.padEnd(34), 'cortou', g.cortou.toFixed(1).padStart(4), '| mesma', g.mesma.media.toFixed(1).padStart(5), g.mesma.ic.map(x => x.toFixed(1)).join('–'), 'toca', (g.mesma.toca * 100).toFixed(0) + '%', 'encara ' + (g.mesma.encara * 100).toFixed(0) + '%', '| outra', g.outra.media.toFixed(1).padStart(5), g.outra.ic.map(x => x.toFixed(1)).join('–'), '| atacado', g.atacado.toFixed(1), g.atacadoIc.map(x => x.toFixed(1)).join('–'), 'n', g.mesma.n); }
}
