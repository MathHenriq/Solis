// A mente de um bicho. Não sabe o que é árvore, machado, bem ou mal: recebe pistas do que está em volta e o que o
// próprio corpo sente, e aprende a esperar uma coisa da outra (Rescorla-Wagner, com rastro curto de memória).
// Tudo aqui é dado simples, pra poder guardar, copiar e trocar a mente de um corpo pro outro.

export const limita = (x, a = -1, b = 1) => x < a ? a : x > b ? b : x;

// ---- o que vem de nascença: temperamento e quatro reflexos, nada sobre o que as pessoas fazem ----
export const GENES = ['ousadia', 'curiosidade', 'aprende', 'social', 'firmeza'];
export function genesNovos(rnd, mae, pai) {
  const g = {};
  for (const k of GENES) {
    const herda = mae && pai ? (rnd() < .5 ? mae[k] : pai[k]) + (rnd() - .5) * .16 : .15 + rnd() * .7;
    g[k] = limita(herda, .02, .98);
  }
  return g;
}
export function novaMente(especie, genes) {
  const v = {
    'forma:gente': -.30 * (1.35 - genes.ousadia), // o novo e grande assusta um pouco; quem é ousado, menos
    'passo:corre': -.28,                          // o que vem depressa assusta
    'passo:parado': .08,
  };
  if (especie === 'veado') v['forma:lobo'] = -.85;
  if (especie === 'corvo') v['forma:lobo'] = -.15;
  return { v, rastro: {}, base: 0, acoes: { fugir: 0, enfrentar: 0, chegar: 0 }, taticas: { direto: 0, rodear: 0, esperar: 0 }, diario: [], ultima: null };
}

// ---- o que o corpo sente agora, num número: é o único professor ----
export function sente(c) {
  return .55 * c.comendo * (.4 + c.fome) + .22 * c.abrigo - c.dor - .75 * c.susto - .5 * c.alarme - .12 * c.medo - .7 * Math.max(0, c.cansaco - .3) - .4 * Math.max(0, c.fome - .35);
}
const MOTIVO = c => {
  const l = [['dor', c.dor], ['pancada', .75 * c.susto], ['alarme', .5 * c.alarme], ['canseira', .7 * Math.max(0, c.cansaco - .3)], ['fome', .4 * Math.max(0, c.fome - .35)], ['comida', .55 * c.comendo * (.4 + c.fome)]];
  l.sort((a, b) => b[1] - a[1]);
  return l[0];
};

// ---- aprender: a surpresa (o que senti menos o que esperava) é repartida entre as pistas presentes ----
export function aprende(m, genes, corpo, pistas, dt, t) {
  if (m.fixa) return 0; // só pra medir: a mesma vida, sem aprender nada
  const cai = Math.exp(-dt / 4);
  for (const p in m.rastro) if ((m.rastro[p] *= cai) < .03) delete m.rastro[p];
  for (const p in pistas) m.rastro[p] = Math.max(m.rastro[p] || 0, pistas[p]);

  const bem = sente(corpo), r = limita(1.5 * (bem - m.base));
  m.base += (bem - m.base) * (1 - Math.exp(-dt / 70)); // acostuma: o que é sempre igual para de contar
  let espera = 0, soma = 0;
  for (const p in m.rastro) { espera += (m.v[p] || 0) * m.rastro[p]; soma += m.rastro[p] ** 2; }
  if (soma < .01) return r;
  const erro = r - limita(espera);
  // o que dói ensina depressa, o que é bom ensina mais devagar, e a calma (nada aconteceu) bem devagar
  const passo = dt * (.25 + genes.aprende) * (Math.abs(r) > .12 ? (r < 0 ? .75 : .45) * Math.abs(r) + .03 : .007);
  // má impressão leve de alguém ou de um lugar se apaga logo; a forte demora muito mais pra sair do que levou pra entrar
  for (const p in m.rastro) { const v = m.v[p] || 0, custa = erro > 0 && v < 0 && /^(gente|mao|lugar):/.test(p) ? 1 / (1 + 14 * -v) : 1; m.v[p] = limita(v + passo * custa * erro * m.rastro[p] / (soma + .35)); }

  if (Math.abs(r) > .22 && Math.abs(erro) > .12) anota(m, corpo, r, t);
  return r;
}
function anota(m, corpo, r, t) {
  let [porque] = MOTIVO(corpo);
  if (r > 0 && porque !== 'comida') return;            // alívio de susto não vira lembrança
  if (r < 0 && porque === 'comida') porque = 'abrigo';
  const quem = Object.keys(m.rastro).filter(p => p.startsWith('gente:') || p === 'forma:lobo').sort((a, b) => m.rastro[b] - m.rastro[a])[0] || null;
  const u = m.diario[m.diario.length - 1];
  if (u && u.porque === porque && u.quem === quem && t - u.t < 25) { u.t = t; u.vezes++; if (Math.abs(r) > Math.abs(u.r)) u.r = r; return; }
  m.diario.push({ t, r, porque, quem, vezes: 1 });
  if (m.diario.length > 14) m.diario.splice(m.diario.reduce((k, d, i, l) => i < l.length - 3 && Math.abs(d.r) < Math.abs(l[k].r) ? i : k, 0), 1);
}

// ---- o que espera de alguém, somando o que sabe de cada pista daquele alguém ----
export const rancor = (m, pistas) => { let s = 0; for (const p in pistas) if (p.startsWith('gente:')) s -= Math.min(0, m.v[p] || 0) * pistas[p]; return Math.min(1, s); };
export function opiniao(m, pistas) {
  let s = 0;
  for (const p in pistas) s += (m.v[p] || 0) * pistas[p];
  return limita(s);
}

// ---- decidir: cada ação tem um valor agora, e ganha a maior ----
// Do desconhecido se foge. Quem já fez mal, e o bicho sabe quem é ("rancor": o que ele espera daquele alguém, e não de gente
// em geral), pode ser encarado, se houver bando ou algo a defender. Os corvos fazem isso com quem os prendeu uma vez.
// s: { fome, sono, medo, d, op, rancor, cria, basta, aliados, forca, forcaOutro, emJogo, comida, ehPresa }
export function decide(m, g, s, rnd) {
  const perto = s.d < 60 ? Math.exp(-s.d / 14) : 0;
  const ameaca = Math.max(0, -s.op) * perto * (1 + .8 * s.medo);
  const custo = (.10 + .10 * s.fome * (s.comida ? 1 : 0)) * (.55 + g.ousadia);
  const confia = s.forca + s.aliados * .22 - s.forcaOutro;
  const motivo = 1.6 * s.rancor * perto + (s.d < 8 ? ameaca * s.cria : 0); // sem rancor, só mãe com filhote encara
  const u = {
    comer: s.comida ? .12 + .75 * s.fome * (1 - Math.min(1, ameaca * 2.2)) : 0,
    procurar: .10 + .45 * s.fome * (s.comida ? .3 : 1) * (1 - Math.min(1, ameaca * 2)),
    descansar: .16 + .5 * s.sono * (1 - s.fome),
    vigiar: ameaca > custo * .55 ? .25 + ameaca : 0,
    fugir: ameaca > custo ? .35 + 1.4 * ameaca + .3 * m.acoes.fugir : 0,
    chegar: s.op > .10 && s.d < 28 ? (s.op - .05) * (.5 * g.curiosidade + .7 * s.fome) * 1.8 + .2 * m.acoes.chegar : 0,
    enfrentar: motivo > .16 && !s.basta && s.d < 18 && confia > 0 ? .30 + 2.4 * motivo * (.5 + g.firmeza) * (.45 + s.emJogo) * Math.min(1, .5 + confia) + .5 * m.acoes.enfrentar : 0,
    cacar: s.ehPresa ? .2 + .9 * s.fome : 0,
  };
  let melhor = 'procurar', valor = -1;
  for (const a in u) { const x = u[a] + (a === m.ultima ? .06 : 0) + rnd() * .03; if (x > valor) { valor = x; melhor = a; } }
  m.ultima = melhor;
  return { acao: melhor, ameaca, custo, u };
}

// ---- o que deu certo se repete: vale pra encarar, pra fugir e pro jeito de caçar ----
export const reforca = (tabela, qual, resultado, g) => { tabela[qual] = limita(tabela[qual] + (.12 + .3 * g.aprende) * (resultado - tabela[qual])); };
export function escolheTatica(m, rnd) {
  const nomes = Object.keys(m.taticas), p = nomes.map(k => Math.exp(m.taticas[k] * 3.5));
  let s = p.reduce((a, b) => a + b, 0) * rnd();
  for (let i = 0; i < p.length; i++) if ((s -= p[i]) <= 0) return nomes[i];
  return nomes[0];
}
