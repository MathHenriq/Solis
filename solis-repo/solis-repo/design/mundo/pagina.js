import { novoMundo, passo, entraPessoa, age, pistasDe, dist, naAgua, hora, noite, DIA, L, A } from './mundo.js';
import { opiniao } from './mente.js';
import { vive, PERFIS } from './perfis.js';
import { novoPintor } from './desenho.js';

const $ = i => document.getElementById(i), esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const cv = $('jogo'), V = novoPintor(cv), GUARDA = 'bosque-vivo-1';
const e = { sel: 0, aneis: true, foi: null, ferido: 0, quem: 'pessoa', veloz: 1, usa: false };
let m, eu, tecla = {}, ultimo = 0;

const MAOS = [['nada', 'Mão vazia'], ['ferro', 'Machado'], ['muda', 'Mudas'], ['comida', 'Comida']];
const OUTRO = 'desconhecida';
const lugar = () => { const bando = m.bichos.filter(b => b.tipo === 'veado'), c = bando.sort((a, b) => dist(a, { x: 64, y: 47 }) - dist(b, { x: 64, y: 47 }))[0] || { x: 64, y: 47 }; let x = c.x + 13, y = c.y + 5, n = 0; while (n++ < 40 && (naAgua(x, y, 1.2) || m.arvores.some(a => !a.toco && Math.hypot(a.x - x, a.y - y) < 3))) { x = c.x + Math.cos(n * 1.3) * (12 + n * .3); y = c.y + Math.sin(n * 1.3) * (12 + n * .3); } x = Math.max(3, Math.min(L - 3, x)); y = Math.max(3, Math.min(A - 3, y)); return [x, y]; };
function entra() { const mao = eu?.mao || 'nada', p = eu ? [eu.x, eu.y] : lugar(); m.pessoas = []; eu = entraPessoa(m, e.quem, ...p); eu.mao = mao; }
function comeca(novo) { m = novo; eu = null; e.sel = 0; e.foi = null; entra(); V.x = eu.x; V.y = eu.y; V.copas.clear(); fecha('cabeca'); fatos0 = m.fatos.length ? m.fatos[m.fatos.length - 1].t : m.t; guarda(); }
let fatos0 = 0;

// ---- o bosque continua entre uma visita e outra ----
function guarda() { try { localStorage.setItem(GUARDA, JSON.stringify({ m, quando: Date.now(), quem: e.quem })); } catch { } }
function volta() {
  try {
    const g = JSON.parse(localStorage.getItem(GUARDA) || 'null'); if (!g?.m?.bichos) return false;
    m = g.m; e.quem = g.quem || 'pessoa'; const dias = Math.min(3, (Date.now() - g.quando) / 3.6e6 / 6);
    if (dias > .15) { const antes = m.t; m.pessoas = []; while (m.t < antes + dias * DIA) passo(m, .2); const f = m.fatos.filter(f => f.t > antes); const n = o => f.filter(x => x.o === o).length; diz(`Enquanto você esteve fora o bosque viveu ${dias < 1.5 ? 'cerca de um dia' : Math.round(dias) + ' dias'}: ${n('nasceu')} nasceram, ${n('morreu') + n('velhice')} morreram.`, 12); }
    comeca(m); return true;
  } catch { return false; }
}

// ---- recado curto na tela ----
const falas = [];
function diz(t, s = 6) { falas.push({ t, ate: performance.now() + s * 1000 }); if (falas.length > 3) falas.shift(); }

// ---- o que pensam de mim, pelas pistas que eu dou agora ----
e.opina = b => { if (!eu) return null; const q = pistasDe(m, b, eu, Math.min(8, dist(b, eu))); return q ? opiniao(b.mente, q) : null; };
e.raio = b => { // de que distância ele fugiria se eu andasse até lá, com esta coisa na mão
  const c = b.corpo, custo = (.10 + .05 * c.fome) * (.55 + b.genes.ousadia); let r = 0;
  for (let d = 2; d < 40; d += .5) { const q = pistasDe(m, b, { ...eu, ritmo: 'anda' }, d); if (q && Math.max(0, -opiniao(b.mente, q)) * Math.exp(-d / 14) * (1 + .8 * c.medo) > custo) r = d; }
  return r;
};

// ---- a cabeça de um bicho ----
const FAZ = { comer: 'comendo', procurar: 'andando, procurando', descansar: 'descansando', vigiar: 'de olho em você', fugir: 'fugindo', chegar: 'chegando perto de você', enfrentar: 'encarando', cacar: 'caçando' };
const PISTA = k => ({ 'forma:gente': 'Gente, no geral', 'forma:lobo': 'Lobo', 'mao:ferro': 'Machado na mão', 'mao:muda': 'Muda na mão', 'mao:comida': 'Comida na mão', 'passo:corre': 'Quem vem correndo', 'passo:anda': 'Quem vem andando', 'passo:parado': 'Quem fica parado', ['gente:' + (e.quem === 'pessoa' ? OUTRO : 'pessoa')]: 'A outra pessoa', ['gente:' + e.quem]: 'Você' })[k];
const quando = t => { const d = Math.floor(t / DIA) + 1, h = (t % DIA) / DIA; return `Dia ${d}, ${h < .25 ? 'de manhã' : h < .5 ? 'no meio do dia' : h < .66 ? 'de tarde' : 'de noite'}`; };
function viveu(d) {
  const q = d.quem === 'gente:' + e.quem ? 'você' : d.quem?.startsWith('gente:') ? 'outra pessoa' : d.quem ? 'um lobo' : '';
  const o = { dor: 'Sentiu dor', pancada: 'Levou um susto com uma pancada', alarme: 'Ouviu o alarme de outro bicho', fome: 'Passou fome', comida: 'Comeu bem', abrigo: 'Perdeu a sombra que tinha', canseira: 'Correu até cansar' }[d.porque] || 'Sentiu algo';
  return `${o}${d.vezes > 3 ? ', por um bom tempo' : ''}. ${q ? `Quem estava por perto: ${q}.` : 'Não viu ninguém.'}`;
}
const trilho = v => `<div class="trilho"><i style="${v < 0 ? `right:50%;background:var(--medo)` : `left:50%;background:var(--conf)`};width:${Math.abs(v) * 50}%"></i></div>`;
const num = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toFixed(0);
let htmlAntes = '';
function abreCabeca() {
  const b = m.bichos.find(b => b.id === e.sel), el = $('cabeca'); if (!b) { if (!el.hidden) { fecha('cabeca'); diz('Esse bicho não está mais no bosque.'); } return; }
  const v = b.mente.v, ks = Object.keys(v).filter(k => PISTA(k) && Math.abs(v[k]) > .015).sort((x, y) => Math.abs(v[y]) - Math.abs(v[x])), o = e.opina(b) ?? 0, r = e.raio(b);
  const lug = Object.keys(v).filter(k => k.startsWith('lugar:')).length, tat = Object.entries(b.mente.taticas).sort((x, y) => y[1] - x[1])[0];
  const h = `<button class="x" data-fecha aria-label="Fechar">✕</button><h2>${esc(b.nome)}</h2><p class="fraco">${b.tipo === 'veado' ? 'Veado' : b.tipo === 'corvo' ? 'Corvo' : 'Lobo'}, ${b.idade < 1 ? 'filhote' : Math.floor(b.idade) + (b.idade < 2 ? ' dia' : ' dias') + ' de vida'}. Agora: ${b.faz === 'procurar' && b.corpo.fome < .3 ? 'andando' : FAZ[b.faz]}.</p>
<p>${o < -.45 ? 'Tem medo de você.' : o < -.12 ? 'Desconfia de você.' : o < .1 ? 'Não liga pra você.' : o < .35 ? 'Aceita você por perto.' : 'Confia em você.'} ${r > 2 ? `Andando até ele, foge a uns <b>${r.toFixed(0)} m</b>, o círculo tracejado.` : 'Deixa você encostar.'}</p>
<h3>O que ele espera de cada coisa</h3>${ks.slice(0, 7).map(k => `<div class="par"><span>${PISTA(k)}</span>${trilho(v[k])}<b>${num(v[k])}</b></div>`).join('') || '<p>Nada ainda.</p>'}
<p class="fraco">Laranja: espera coisa ruim. Azul: coisa boa. Também guarda ${lug} lugares do bosque.${b.tipo === 'lobo' && tat[1] > .05 ? ` Pra caçar, prefere ${({ direto: 'ir direto', rodear: 'rodear a presa', esperar: 'esperar parado' })[tat[0]]}.` : ''}</p>
<h3>O que ele viveu</h3><ol>${[...b.mente.diario].reverse().slice(0, 8).map(d => `<li><span>${quando(d.t)}.</span> ${viveu(d)}</li>`).join('') || '<li>Nada marcante até agora.</li>'}</ol>
<h3>Como nasceu</h3>${[['ousadia', 'Ousadia'], ['curiosidade', 'Curiosidade'], ['aprende', 'Aprende rápido'], ['social', 'Avisa os outros'], ['firmeza', 'Encara']].map(([k, n]) => `<div class="par gene"><span>${n}</span><div class="trilho"><i style="width:${b.genes[k] * 100}%"></i></div><b>${(b.genes[k] * 100).toFixed(0)}</b></div>`).join('')}`;
  el.hidden = false; document.body.classList.add('lado'); if (h !== htmlAntes) { const s = el.scrollTop; el.innerHTML = htmlAntes = h; el.scrollTop = s; }
}
function fecha(id) { $(id).hidden = true; if (id === 'cabeca') { e.sel = 0; htmlAntes = ''; } if (['cabeca', 'prova', 'passado'].every(i => $(i).hidden)) document.body.classList.remove('lado'); }
function mostra(id) { for (const i of ['cabeca', 'prova', 'passado']) if (i !== id) fecha(i); $(id).hidden = false; document.body.classList.add('lado'); }
document.addEventListener('click', ev => { const x = ev.target.closest('[data-fecha]'); if (x) fecha(x.closest('aside').id); });

// ---- controles ----
$('maos').innerHTML = MAOS.map(([k, n], i) => `<button id="m-${k}" data-mao="${k}" title="Tecla ${i + 1}">${n}</button>`).join('');
$('tempo').innerHTML = [[1, 'Tempo normal'], [6, '6× mais rápido']].map(([v, n]) => `<button id="t-${v}" data-v="${v}" aria-label="${n}">${v}×</button>`).join('') + '<button id="dorme">Passar um dia</button>';
const pinta = () => { for (const b of document.querySelectorAll('[data-mao]')) b.setAttribute('aria-pressed', b.dataset.mao === eu?.mao); for (const b of document.querySelectorAll('[data-v]')) b.setAttribute('aria-pressed', +b.dataset.v === e.veloz); $('usar').hidden = eu?.mao === 'nada'; $('usar').textContent = { nada: '', ferro: 'Golpear', muda: 'Plantar', comida: 'Deixar comida' }[eu?.mao || 'nada']; };
const pega = k => { eu.mao = k; pinta(); };
$('maos').onclick = ev => { const b = ev.target.closest('[data-mao]'); if (b) pega(b.dataset.mao); };
$('tempo').onclick = ev => { const b = ev.target.closest('[data-v]'); if (b) { e.veloz = +b.dataset.v; pinta(); } };
function usa() { e.foi = eu.mao === 'nada' ? null : e.foi; const r = age(m, eu); if (r === 'plantou') diz('Plantado. A moita dá fruta em um dia; a árvore leva uma semana pra dar sombra.'); if (r === 'queda') { const n = m.bichos.filter(b => m.t - (b.ouviu ?? -99) < .3).length; diz(n ? `A árvore caiu. ${n} ${n === 1 ? 'bicho ouviu' : 'bichos ouviram'}.` : 'A árvore caiu. Nenhum bicho estava perto pra ouvir.'); } if (r === null && eu.mao === 'ferro' && eu.espera > .5) diz('Nada ao alcance do machado.', 2); }
$('usar').onpointerdown = () => { e.usa = e.toque = true; }; for (const x of ['pointerup', 'pointercancel', 'blur']) addEventListener(x, () => { e.usa = false; });
$('usar').onclick = ev => { if (ev.detail === 0) usa(); };
$('baneis').onclick = () => { e.aneis = !e.aneis; $('baneis').setAttribute('aria-pressed', e.aneis); };
$('bprova').onclick = () => $('prova').hidden ? mostra('prova') : fecha('prova'); $('bhist').onclick = () => $('passado').hidden ? mostra('passado') : fecha('passado');
$('outra').onclick = () => { e.quem = e.quem === 'pessoa' ? OUTRO : 'pessoa'; entra(); $('outra').textContent = e.quem === 'pessoa' ? 'Entrar como outra pessoa' : 'Voltar a ser você'; diz(e.quem === 'pessoa' ? 'Você voltou.' : 'Agora você é alguém que eles nunca viram.'); pinta(); };
$('dorme').onclick = async () => { const p = m.pessoas; m.pessoas = []; $('dorme').disabled = true; const fim = (Math.floor(m.t / DIA) + 1) * DIA + 8; while (m.t < fim) { for (let i = 0; i < 60 && m.t < fim; i++) passo(m, .2); await new Promise(r => setTimeout(r)); } m.pessoas = p; $('dorme').disabled = false; };
addEventListener('keydown', ev => { if (ev.target.closest?.('button') && (ev.key === ' ' || ev.key === 'Enter')) return; const k = ev.key.toLowerCase(); if (ev.ctrlKey || ev.metaKey) return; tecla[k] = 1; if (k.startsWith('arrow') || 'wasd'.includes(k)) { e.foi = null; ev.preventDefault(); } if (k === ' ') { e.usa = e.toque = true; ev.preventDefault(); } if (MAOS[k - 1]) pega(MAOS[k - 1][0]); if (k === 'escape') for (const i of ['cabeca', 'prova', 'passado']) fecha(i); });
addEventListener('keyup', ev => { tecla[ev.key.toLowerCase()] = 0; if (ev.key === ' ') e.usa = false; }); addEventListener('blur', () => { tecla = {}; });
let arr = null;
cv.onpointerdown = ev => { cv.setPointerCapture(ev.pointerId); arr = { x: ev.clientX, y: ev.clientY }; const w = V.mundo(ev.clientX, ev.clientY), b = m.bichos.map(b => [Math.hypot(b.x - w.x, b.y - w.y), b]).sort((a, c) => a[0] - c[0])[0]; if (b && b[0] < 1.7) { mostra('cabeca'); e.sel = b[1].id; abreCabeca(); arr = null; } else e.foi = w; };
cv.onpointermove = ev => { if (arr) e.foi = V.mundo(ev.clientX, ev.clientY); }; cv.onpointerup = cv.onpointercancel = () => { arr = null; };
cv.addEventListener('wheel', ev => { ev.preventDefault(); e.z = Math.max(9, Math.min(38, (e.z || V.z) * Math.exp(-ev.deltaY / 700))); }, { passive: false });

// ---- outras histórias: o mesmo bosque, com outro passado ----
const HIST = [['nada', 'Ninguém nunca entrou aqui'], ['cuida', 'Você só cuidou'], ['longe', 'Você cortou 10 árvores, longe de todos'], ['perto', 'Você cortou 10 árvores, no meio deles']];
$('historias').innerHTML = HIST.map(([k, n]) => `<button id="h-${k}" data-h="${k}" style="width:100%;text-align:left;margin:4px 0">${n}</button>`).join('');
let correndo = false;
$('historias').onclick = async ev => {
  const b = ev.target.closest('[data-h]'); if (!b || correndo) return; correndo = true; const k = b.dataset.h, n = novoMundo(7), p = k === 'nada' ? null : entraPessoa(n, 'pessoa', 64, 47), fim = DIA * 6.12;
  while (n.t < fim) { const t = performance.now(); while (n.t < fim && performance.now() - t < 40) { if (p) vive(n, p, PERFIS[k]); passo(n, .2); } $('andando').textContent = `Vivendo o dia ${Math.min(6, Math.floor(n.t / DIA) + 1)} de 6…`; await new Promise(r => setTimeout(r)); }
  correndo = false; $('andando').textContent = ''; n.pessoas = []; e.quem = 'pessoa'; $('outra').textContent = 'Entrar como outra pessoa'; comeca(n); fecha('passado'); pinta();
  diz(`${b.textContent}. Agora chegue perto de alguém.`, 9);
};

// ---- a prova ----
(async () => {
  let r; try { r = await (await fetch('resultado.json')).json(); } catch { $('prova').innerHTML = '<button class="x" data-fecha aria-label="Fechar">✕</button><h2>A prova</h2><p>Não consegui abrir as medidas.</p>'; return; }
  const G = r.grupos, max = 12, f = x => x.toFixed(1).replace('.', ','), linha = (k, nome, q = 'mesma') => { const g = G[k][q]; return `<div class="g" title="${f(g.ic[0])} a ${f(g.ic[1])} m, em ${g.n} bosques"><span>${nome}</span><div class="eixo"><i style="left:${g.ic[0] / max * 100}%;width:${(g.ic[1] - g.ic[0]) / max * 100}%"></i><b style="left:${g.media / max * 100}%"></b><span style="left:calc(${g.ic[1] / max * 100}% + 12px)">${f(g.media)} m</span></div></div>`; };
  const regua = `<div class="g" style="border:0;padding:0"><span></span><div class="regua">${[0, 3, 6, 9].map(x => `<span style="left:${x / max * 100}%">${x}${x ? '' : ' m'}</span>`).join('')}</div></div>`;
  $('prova').innerHTML = `<button class="x" data-fecha aria-label="Fechar">✕</button><h2>As mesmas 10 árvores: ${f(G.longe.mesma.media)} m de medo ou ${f(G.perto.mesma.media)} m</h2>
<p>A medida é a distância de fuga: quão perto dá pra chegar, andando de mãos vazias, antes de o bicho correr. Quanto maior, mais medo. O ponto é a média de ${r.mundos} bosques depois de ${r.dias} dias; a barra é a faixa de 95%.</p><p>No mesmo bosque, cortar perto em vez de longe aumentou a fuga em ${f(r.pares['perto menos longe'].media)} m (de ${f(r.pares['perto menos longe'].ic[0])} a ${f(r.pares['perto menos longe'].ic[1])}). Com o aprendizado desligado, a mesma conta dá ${f(r.pares['perto menos longe, sem aprender'].media).replace('-', '−')} m, com a faixa passando pelo zero: nada.</p>
<h3>O que você fez no bosque</h3>${linha('cuida', 'Só cuidou')}${linha('longe', 'Cortou 10 longe dos bichos')}${linha('ninguem', 'Nunca entrou')}${linha('perto', 'Cortou 10 no meio dos bichos')}${linha('pertoCuida', 'Cortou 10 no meio deles, e cuidou')}${linha('fere', 'Correu atrás e bateu')}${regua}<h3>Eles sabem que é você?</h3><p>Depois de cortar perto, a mesma prova com você e com alguém que eles nunca viram.</p>${linha('perto', 'Você')}${linha('perto', 'Um desconhecido', 'outra')}${regua}
<h3>E se eles não aprendessem?</h3><p>O mesmo bosque, com o aprendizado desligado. As diferenças somem: elas vinham da cabeça dos bichos.</p>${linha('cuida*', 'Só cuidou')}${linha('longe*', 'Cortou 10 longe dos bichos')}${linha('ninguem*', 'Nunca entrou')}${linha('perto*', 'Cortou 10 no meio dos bichos')}${regua}
<h3>E se eu trocar a cabeça deles?</h3><p>O bosque de quem cuidou, com as lembranças dos bichos que viveram com o machado.</p>${linha('cuida', 'Com a própria cabeça')}${linha('troca', 'Com a cabeça dos outros')}${regua}
<h3>O que vem de nascença</h3><p>Dor é ruim, fome é ruim, comida e sombra são boas, correr até cansar é ruim, barulho forte assusta, gente e lobo assustam um pouco, e quem corre assusta mais. Nada disso fala de árvore, machado ou de quem é bom. Os pesos foram acertados em 20 bosques e medidos em outros ${r.mundos}. Os jogadores da medida são de mentira: falta gente.</p>`;
})();

// ---- o laço ----
function anda(dt) {
  let x = (tecla.d || tecla.arrowright || 0) - (tecla.a || tecla.arrowleft || 0), y = (tecla.s || tecla.arrowdown || 0) - (tecla.w || tecla.arrowup || 0), v = tecla.shift ? 5 : 2.2;
  if (!x && !y && e.foi) { const d = Math.hypot(e.foi.x - eu.x, e.foi.y - eu.y); if (d < .35) { if (!arr) e.foi = null; } else { x = (e.foi.x - eu.x); y = (e.foi.y - eu.y); if (tecla.shift || d > 16) v = 5; v = Math.min(v, d * 3); } }
  const n = Math.hypot(x, y); eu.vx = n ? x / n * v : 0; eu.vy = n ? y / n * v : 0;
}
let painel = 0, salva = 0;
function laco(agora) {
  const dt = Math.min(.1, (agora - ultimo) / 1000 || .016); ultimo = agora;
  if (m && !document.hidden) {
    anda(dt); if (e.usa || e.toque) usa(); e.toque = false; const vida = eu.vida; let t = dt * e.veloz; while (t > 0) { const q = Math.min(.1, t); passo(m, q); t -= q; }
    if (eu.vida < vida - .02) { e.ferido = 1; if (eu.vida <= 0) { [eu.x, eu.y] = lugar(); eu.vida = 1; e.foi = null; diz('Você caiu, e acordou na clareira.', 8); } else diz('Você foi atacado.', 3); } e.ferido = Math.max(0, e.ferido - dt * .8);
    for (const f of m.fatos) if (f.t > fatos0) { fatos0 = f.t; diz({ nasceu: `${f.nome} nasceu.`, morreu: `${f.nome} morreu${f.porque === 'lobo' ? ', pego por um lobo' : f.porque === 'fome' ? ' de fome' : ''}.`, velhice: `${f.nome} morreu de velhice.`, chegou: `${f.nome} chegou de fora do bosque.` }[f.o]); }
    const alvoZ = e.z || Math.max(17, Math.min(31, cv.clientWidth / 40)); V.z += (alvoZ - V.z) * .15; const lado = cv.clientWidth > 760 && document.body.classList.contains('lado') && $('prova').hidden ? 180 / V.z : 0, baixo = cv.clientWidth <= 760 && document.body.classList.contains('lado') ? cv.clientHeight * .24 / V.z : 0;
    const mx = Math.min(L / 2, V.w / 2 / V.z), my = Math.min(A / 2, V.h / 2 / V.z), cx = Math.max(mx, Math.min(L - mx, eu.x)) + lado, cy = Math.max(my, Math.min(A - my, eu.y)) + baixo; V.x += (cx - V.x) * .12; V.y += (cy - V.y) * .12;
    V.pinta(m, eu, e);
    if (agora > painel) { painel = agora + 350; if (e.sel) abreCabeca(); const n = k => m.bichos.filter(b => b.tipo === k).length, per = m.bichos.map(e.opina).filter(x => x !== null && x < -.45).length;
      $('onde').textContent = `${quando(m.t)}${m.chuva > .5 ? ', com chuva' : ''}. ${n('veado')} veados, ${n('corvo')} corvos, ${n('lobo')} lobos. ${per ? (per === 1 ? 'Um deles tem medo de você.' : per + ' deles têm medo de você.') : 'Clique num bicho pra ver o que ele pensa.'}`;
      const c = falas.filter(f => f.ate > performance.now()).map(f => `<p>${esc(f.t)}</p>`).join(''); if ($('conta').innerHTML !== c) $('conta').innerHTML = c; }
    if (agora > salva) { if (salva) guarda(); salva = agora + 10000; }
  }
  requestAnimationFrame(laco);
}
if (!volta()) { const n = novoMundo(7); while (n.t < DIA * .1) passo(n, .2); comeca(n); }
pinta(); addEventListener('pagehide', guarda); document.addEventListener('visibilitychange', () => { if (document.hidden) guarda(); });
window.__bosque = { get m() { return m; }, get eu() { return eu; }, e, V }; requestAnimationFrame(laco);
