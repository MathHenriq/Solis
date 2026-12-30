// node --test design/mundo/mente.test.mjs
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { novaMente, aprende, opiniao, genesNovos } from './mente.js';
import { novoMundo, passo, copia, entraPessoa, age, DIA } from './mundo.js';
const le = f => readFileSync(new URL(f, import.meta.url), 'utf8'), genes = { ousadia: .5, curiosidade: .5, aprende: .5, social: .5, firmeza: .5 };
const calmo = { fome: .2, comendo: 0, abrigo: .3, dor: 0, susto: 0, alarme: 0, medo: 0, cansaco: 0 }, alguem = { 'forma:gente': .8, 'gente:x': .8, 'passo:anda': .8 };
const vive = (corpo, pistas, n) => { const m = novaMente('veado', genes); for (let i = 0; i < 60; i++) aprende(m, genes, calmo, {}, .5, i); for (let i = 0; i < n; i++) aprende(m, genes, { ...calmo, ...corpo }, pistas, .5, 60 + i); return opiniao(m, alguem); };
const antes = opiniao(novaMente('veado', genes), alguem);

test('a mente não tem regra sobre árvore, machado ou quem é bom', () => {
  const s = le('mente.js').split('\n').map(l => l.replace(/\/\/.*$/, '')).join('\n');
  assert.doesNotMatch(s, /arvore|árvore|machado|ferro|cort|plant|muda['":]|toco|\bbom\b|\bmau\b/i);
});
test('o mundo não conta nada pra mente sobre quem cortou ou plantou', () => {
  const s = le('mundo.js'), i = s.indexOf('function pensar'), f = s.indexOf('function passeio'); assert.ok(i > 0 && f > i);
  assert.doesNotMatch(s.slice(i, f), /conta|cortou|plantou|toco/);
});
test('dor perto de alguém ensina medo dele; companhia sem mal nenhum, não', () => {
  assert.ok(vive({ dor: .8 }, alguem, 10) < antes - .3); assert.ok(vive({}, alguem, 600) > antes);
});
test('ouvir o alarme ensina, mas menos que sentir na pele', () => {
  const dor = vive({ dor: .8 }, alguem, 6), alarme = vive({ alarme: .5 }, alguem, 6); assert.ok(alarme < antes - .03 && dor < alarme - .1, `${dor} ${alarme} ${antes}`);
});
test('a mesma semente dá o mesmo mundo, e a cópia não mexe no original', () => {
  const a = novoMundo(5), b = novoMundo(5); for (let i = 0; i < 900; i++) { passo(a, .2); passo(b, .2); } assert.equal(JSON.stringify(a), JSON.stringify(b));
  const antes = JSON.stringify(a), c = copia(a); for (let i = 0; i < 200; i++) passo(c, .2); assert.equal(JSON.stringify(a), antes);
  const g = JSON.parse(antes); for (let i = 0; i < 200; i++) passo(g, .2); assert.equal(JSON.stringify(g), JSON.stringify(c)); // guardado e aberto de novo, segue igual
});
test('o bosque se sustenta sozinho por 15 dias', () => {
  for (const s of [1, 2, 3]) { const m = novoMundo(s); while (m.t < DIA * 15) passo(m, .2); assert.ok(m.bichos.length > 8, `semente ${s}: ${m.bichos.length}`); for (const b of m.bichos) assert.ok([b.x, b.y, b.corpo.fome, b.corpo.vida, ...Object.values(b.mente.v)].every(Number.isFinite), b.nome); }
});
test('cortar e plantar mudam o chão, e só', () => {
  const m = novoMundo(2), a = m.arvores[0], p = entraPessoa(m, 'x', a.x - 2, a.y); p.dir = 0; p.mao = 'ferro'; let r, n = 0; while (r !== 'queda' && n++ < 40) { p.espera = 0; r = age(m, p); } assert.equal(r, 'queda'); assert.equal(m.conta.x.cortou, 1); assert.ok(m.arvores.some(a => a.toco));
});
test('o filhote puxa os pais, com variação', () => { let i = 0; const r = () => [.1, .5, .9, .3, .7][i++ % 5]; const f = genesNovos(r, genes, genes); for (const k in f) assert.ok(Math.abs(f[k] - .5) <= .08 + 1e-9); });
test('a medida guardada: as mesmas 10 árvores, medo diferente, e só com aprendizado', () => {
  const g = JSON.parse(le('resultado.json')).grupos; assert.ok(Math.abs(g.longe.cortou - g.perto.cortou) < .3); const p = JSON.parse(le('resultado.json')).pares, zero = n => p[n].ic[0] < 0 && p[n].ic[1] > 0;
  assert.ok(p['perto menos longe'].ic[0] > 0); assert.ok(p['cuida menos nunca entrou'].ic[1] < 0); assert.ok(p['perto: você menos um estranho'].ic[0] > 0); assert.ok(p['cabeça trocada menos a própria'].ic[0] > 0);
  assert.ok(zero('perto menos longe, sem aprender') && zero('cuida menos nunca entrou, sem aprender')); // sem aprender, a diferença some
});
