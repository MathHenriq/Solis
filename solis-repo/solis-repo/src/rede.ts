import type { LigacaoRede, NoRede } from './servidor';

/** As posições do Conhecimento em rede: um desenho de forças pequeno, sem biblioteca.
 *  Cada ponto empurra os outros, cada ligação puxa as pontas, e tudo cai de leve pro centro.
 *  Ele esfria e PARA (docs/PERFORMANCE.md: nada roda sem fim à toa). */
export type Ponto = { no: NoRede; x: number; y: number; vx: number; vy: number; raio: number; vizinhos: Set<number> };
export type Rede = { pontos: Ponto[]; ligacoes: { a: number; b: number; tipo: LigacaoRede['tipo'] }[]; calor: number };

/** O tema junta frouxo, pra não virar um cacho; o parecido puxa mais. */
const COMPRIMENTO: Record<LigacaoRede['tipo'], number> = { tema: 70, origem: 55, projeto: 70, nome: 80, parecida: 45 };
const FORCA: Record<LigacaoRede['tipo'], number> = { tema: 0.12, origem: 0.2, projeto: 0.2, nome: 0.08, parecida: 0.14 };
const EMPURRAO = 900;
const ALCANCE = 340;
const FRIO = 0.012;

export function montarRede(nos: NoRede[], ligacoes: LigacaoRede[]): Rede {
  const onde = new Map(nos.map((n, i) => [n.id, i]));
  const pontos: Ponto[] = nos.map((no, i) => {
    // Uma espiral em vez de sorteio: a mesma rede nasce sempre no mesmo lugar.
    const r = 14 * Math.sqrt(i + 1);
    const a = i * 2.39996;
    return { no, x: r * Math.cos(a), y: r * Math.sin(a), vx: 0, vy: 0, raio: 4, vizinhos: new Set() };
  });
  const uteis = ligacoes.flatMap((l) => {
    const [a, b] = [onde.get(l.de), onde.get(l.para)];
    if (a === undefined || b === undefined || a === b) return [];
    pontos[a].vizinhos.add(b);
    pontos[b].vizinhos.add(a);
    return [{ a, b, tipo: l.tipo }];
  });
  for (const p of pontos) {
    const base = p.no.tipo === 'tema' ? 7 : p.no.tipo === 'memoria' ? 3.5 : 5;
    p.raio = Math.min(base * 2.4, base + (p.no.tipo === 'memoria' ? 0 : Math.sqrt(p.vizinhos.size)));
  }
  return { pontos, ligacoes: uteis, calor: 1 };
}

/** Um passo. Devolve se ainda está andando. */
export function passo(r: Rede, preso: number | null = null): boolean {
  const { pontos, ligacoes } = r;
  for (let i = 0; i < pontos.length; i++) {
    const p = pontos[i];
    for (let j = i + 1; j < pontos.length; j++) {
      const q = pontos[j];
      const dx = p.x - q.x;
      const dy = p.y - q.y;
      const d2 = dx * dx + dy * dy + 1;
      if (d2 > ALCANCE * ALCANCE) continue;
      const f = (EMPURRAO * r.calor) / (d2 * Math.sqrt(d2)) * 1.6;
      p.vx += dx * f;
      p.vy += dy * f;
      q.vx -= dx * f;
      q.vy -= dy * f;
    }
  }
  for (const l of ligacoes) {
    const [p, q] = [pontos[l.a], pontos[l.b]];
    const dx = q.x - p.x;
    const dy = q.y - p.y;
    const d = Math.sqrt(dx * dx + dy * dy) || 1;
    // Quem tem muitas ligações se mexe menos, senão um tema grande arrasta tudo.
    const f = ((d - COMPRIMENTO[l.tipo]) / d) * FORCA[l.tipo] * r.calor;
    const peso = q.vizinhos.size / (p.vizinhos.size + q.vizinhos.size);
    p.vx += dx * f * peso;
    p.vy += dy * f * peso;
    q.vx -= dx * f * (1 - peso);
    q.vy -= dy * f * (1 - peso);
  }
  pontos.forEach((p, i) => {
    p.vx = (p.vx - p.x * 0.012 * r.calor) * 0.62;
    p.vy = (p.vy - p.y * 0.012 * r.calor) * 0.62;
    if (i === preso) return;
    p.x += p.vx;
    p.y += p.vy;
  });
  r.calor *= 1 - FRIO;
  return r.calor > 0.05;
}

/** O retângulo que guarda todos os pontos visíveis. */
export function limites(pontos: Ponto[]) {
  const xs = pontos.map((p) => p.x);
  const ys = pontos.map((p) => p.y);
  return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
}
