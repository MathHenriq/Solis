// Gente de mentira, pra medir: cada perfil é um jeito de viver no bosque. Eles só andam e agem como um jogador agiria;
// nenhum deles avisa os bichos do que é. "corta" = 10 árvores no total, sempre as mesmas 10 em número.
import { age, dist, rnd, DIA, L, A, hora, naAgua } from './mundo.js';

export const PERFIS = {
  cuida: { corta: null, cuida: true, nome: 'só cuida' },
  longe: { corta: 'longe', cuida: false, nome: 'corta 10, longe dos bichos' },
  longeCuida: { corta: 'longe', cuida: true, nome: 'corta 10 longe, e cuida' },
  perto: { corta: 'perto', cuida: false, nome: 'corta 10, no meio dos bichos' },
  fere: { corta: null, cuida: false, fere: true, nome: 'bate nos bichos' },
  pertoCuida: { corta: 'perto', cuida: true, nome: 'corta 10 no meio deles, e cuida' },
};
const CASA = { x: 64, y: 47 };
function vai(p, x, y, v, chega = 1.6) { const d = Math.hypot(x - p.x, y - p.y); if (d < chega) { p.vx = p.vy = 0; p.dir = Math.atan2(y - p.y, x - p.x); return true; } let a = Math.atan2(y - p.y, x - p.x); if (naAgua(p.x + Math.cos(a) * 3, p.y + Math.sin(a) * 3, 1.05)) a += 1.3; p.vx = Math.cos(a) * v; p.vy = Math.sin(a) * v; return false; }

export function vive(m, p, perfil) {
  const b = p.bot ||= { cortes: 0, hoje: -1, fila: [], feito: 0 };
  if (b.hoje !== m.dia) { b.hoje = m.dia; b.fila = []; if (perfil.corta && b.cortes < 10) b.fila.push('corte', 'corte'); if (perfil.cuida) b.fila.push('cuidar', 'cuidar', 'cuidar'); if (perfil.fere) b.fila.push('ferir', 'ferir', 'ferir'); b.alvo = null; }
  if (p.vida < (b.vida ?? 1) - .02) b.sai = m.t + 20; b.vida = p.vida; // levou uma mordida: vai embora, como qualquer um
  if (m.t < b.sai) { p.mao = 'nada'; vai(p, CASA.x, CASA.y, 3.5); return; }
  if (hora(m) < .05 || hora(m) > .62 || !b.fila.length) { p.mao = 'nada'; vai(p, CASA.x, CASA.y, 1.5); return; }
  const faz = b.fila[0], outros = m.bichos.filter(o => o.tipo !== 'lobo');
  if (faz === 'corte') {
    if (!b.alvo || !m.arvores.some(a => a.id === b.alvo && !a.toco)) {
      const l = m.arvores.filter(a => !a.toco && a.idade > .5).map(a => { const ds = outros.map(o => dist(o, a)).sort((x, y) => x - y); return { a, perto: (ds[0] + ds[1] + ds[2]) / 3, min: ds[0] }; });
      l.sort((x, y) => perfil.corta === 'perto' ? x.perto - y.perto : y.min - x.min); b.alvo = l[0]?.a.id; if (!b.alvo) { b.fila.shift(); return; }
    }
    const a = m.arvores.find(a => a.id === b.alvo); p.mao = 'ferro';
    if (vai(p, a.x, a.y, 1.5, 1.9)) { if (age(m, p) === 'queda') { b.cortes++; b.alvo = null; b.fila.shift(); } }
    return;
  }
  if (faz === 'ferir') { // corre atrás de um; desiste depois de um tempo
    const o = outros.find(o => o.id === b.alvo?.o) || outros.sort((x, y) => dist(x, p) - dist(y, p))[0]; if (!o) return; if (b.alvo?.o !== o.id) b.alvo = { o: o.id, t: m.t + 30 };
    p.mao = 'ferro'; if (m.t > b.alvo.t) { b.alvo = null; b.fila.shift(); return; }
    if (vai(p, o.x, o.y, dist(p, o) < 12 ? 5 : 1.8, 1.4) && age(m, p) === 'golpe') { b.alvo = null; b.fila.shift(); }
    return;
  }
  // cuidar: chega devagar onde há bicho, deixa comida ou planta, e fica parado um tempo
  if (!b.alvo) { const o = outros[Math.floor(rnd(m) * outros.length)]; if (!o) return; const g = rnd(m) * 6.28; b.alvo = { x: Math.max(4, Math.min(L - 4, o.x + Math.cos(g) * 13)), y: Math.max(4, Math.min(A - 4, o.y + Math.sin(g) * 13)), n: 0, t: m.t + 45 }; }
  if (b.alvo.fica) { p.vx = p.vy = 0; if (m.t > b.alvo.fica) { b.alvo = null; b.fila.shift(); } return; }
  p.mao = b.fila.length === 2 ? 'muda' : 'comida';
  if (vai(p, b.alvo.x, b.alvo.y, 1.2) || m.t > b.alvo.t) { if (p.espera <= 0) { age(m, p); if (++b.alvo.n > 2) { p.mao = 'nada'; b.alvo.fica = m.t + 16; } } p.vx = p.vy = 0; }
}
