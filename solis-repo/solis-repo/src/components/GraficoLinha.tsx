import { useLayoutEffect, useRef, useState } from 'react';
import { diaPorExtenso } from '../datas';

/** Uma medida no tempo: os pontos de cada dia e, se houver, a linha da média; a meta
 *  tracejada. Um matiz só (--accent) na linha que importa, os pontos em cinza de contexto,
 *  um eixo só. O dia sob o cursor (ou nas setas do teclado) abre a leitura dele.
 *
 *  O eixo não começa no zero: é linha, não barra, e o que interessa é a variação. Os
 *  valores do eixo ficam escritos pra ninguém ler a altura como proporção.
 *
 *  PROVISÓRIO — desenho próprio (28/12/2026), usado no Treino. */

export type PontoLinha = { dia: string; valor: number; media?: number; dica?: string };

const ALTURA = 200;
const M = { topo: 14, base: 26, esq: 44, dir: 14 };
const curto = (dia: string) => `${dia.slice(8)}/${dia.slice(5, 7)}`;

/** Passos redondos (1, 2 ou 5 vezes uma potência de 10), uns 4 no eixo. */
function marcas(min: number, max: number): number[] {
  const bruto = (max - min) / 3 || 1;
  const p = 10 ** Math.floor(Math.log10(bruto));
  const passo = [1, 2, 5, 10].map((m) => m * p).find((x) => x >= bruto) ?? bruto;
  const saida = [];
  for (let v = Math.floor(min / passo) * passo; v <= max + passo * 0.999; v += passo) saida.push(Number(v.toFixed(6)));
  return saida;
}

export function GraficoLinha({ pontos, meta, formatar, rotulo }: {
  pontos: PontoLinha[];
  meta?: number | null;
  formatar: (v: number) => string;
  /** O que é, pra quem usa leitor de tela. */
  rotulo: string;
}) {
  const caixa = useRef<HTMLDivElement>(null);
  const [largura, definirLargura] = useState(0);
  const [foco, definirFoco] = useState<number | null>(null);
  useLayoutEffect(() => {
    const el = caixa.current;
    if (!el) return;
    const o = new ResizeObserver(() => definirLargura(el.clientWidth));
    o.observe(el);
    return () => o.disconnect();
  }, []);

  const tempo = (dia: string) => new Date(`${dia}T12:00`).getTime();
  const t0 = tempo(pontos[0].dia);
  const t1 = tempo(pontos[pontos.length - 1].dia);
  const valores = [...pontos.flatMap((p) => [p.valor, p.media ?? p.valor]), ...(meta ? [meta] : [])];
  const eixo = marcas(Math.min(...valores), Math.max(...valores));
  const [y0, y1] = [eixo[0], eixo[eixo.length - 1]];
  const x = (dia: string) => (t1 === t0 ? (M.esq + largura - M.dir) / 2 : M.esq + 5 + ((tempo(dia) - t0) / (t1 - t0)) * (largura - M.esq - M.dir - 10));
  const y = (v: number) => M.topo + (1 - (v - y0) / (y1 - y0 || 1)) * (ALTURA - M.topo - M.base);
  const temMedia = pontos.some((p) => p.media !== undefined);
  const caminho = pontos.map((p, i) => `${i ? 'L' : 'M'}${x(p.dia).toFixed(1)} ${y(p.media ?? p.valor).toFixed(1)}`).join('');
  const f = foco === null ? null : pontos[Math.min(foco, pontos.length - 1)];

  const perto = (px: number) => {
    let melhor = 0;
    pontos.forEach((p, i) => {
      if (Math.abs(x(p.dia) - px) < Math.abs(x(pontos[melhor].dia) - px)) melhor = i;
    });
    definirFoco(melhor);
  };

  return (
    <div ref={caixa} className="relative" style={{ height: ALTURA }}>
      {largura > 0 && (
        <svg
          width={largura} height={ALTURA} role="img" tabIndex={0} className="block outline-none focus-visible:ring-1 focus-visible:ring-accent"
          aria-label={`${rotulo}: de ${formatar(pontos[0].valor)} em ${curto(pontos[0].dia)} a ${formatar(pontos[pontos.length - 1].valor)} em ${curto(pontos[pontos.length - 1].dia)}`}
          onPointerMove={(e) => perto(e.nativeEvent.offsetX)}
          onPointerDown={(e) => perto(e.nativeEvent.offsetX)}
          onPointerLeave={() => definirFoco(null)}
          onBlur={() => definirFoco(null)}
          onKeyDown={(e) => {
            const d = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
            if (!d) return;
            e.preventDefault();
            definirFoco((i) => Math.max(0, Math.min(pontos.length - 1, (i ?? pontos.length) + d)));
          }}
        >
          {eixo.map((v) => (
            <g key={v}>
              <line x1={M.esq} x2={largura - M.dir} y1={y(v)} y2={y(v)} stroke="var(--divider)" />
              <text x={M.esq - 8} y={y(v) + 4} textAnchor="end" fill="var(--text-secondary)" fontSize={12} style={{ fontVariantNumeric: 'tabular-nums' }}>
                {v.toLocaleString('pt-BR')}
              </text>
            </g>
          ))}
          <text x={x(pontos[0].dia)} y={ALTURA - 6} textAnchor={t1 === t0 ? 'middle' : 'start'} fill="var(--text-secondary)" fontSize={12}>{curto(pontos[0].dia)}</text>
          {t1 !== t0 && <text x={largura - M.dir} y={ALTURA - 6} textAnchor="end" fill="var(--text-secondary)" fontSize={12}>{curto(pontos[pontos.length - 1].dia)}</text>}
          {!!meta && (
            <>
              <line x1={M.esq} x2={largura - M.dir} y1={y(meta)} y2={y(meta)} stroke="var(--text-secondary)" strokeDasharray="4 4" />
              <text x={largura - M.dir} y={y(meta) - 6} textAnchor="end" fill="var(--text-secondary)" fontSize={12}>meta {formatar(meta)}</text>
            </>
          )}
          {f && <line x1={x(f.dia)} x2={x(f.dia)} y1={M.topo} y2={ALTURA - M.base} stroke="var(--text-secondary)" opacity={0.5} />}
          {temMedia && pontos.map((p) => <circle key={p.dia} cx={x(p.dia)} cy={y(p.valor)} r={3} fill="var(--text-secondary)" opacity={0.55} />)}
          <path d={caminho} fill="none" stroke="var(--accent)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          {!temMedia && pontos.map((p) => <circle key={p.dia} cx={x(p.dia)} cy={y(p.valor)} r={4} fill="var(--accent)" stroke="var(--canvas)" strokeWidth={2} />)}
          {f && <circle cx={x(f.dia)} cy={y(f.media ?? f.valor)} r={5} fill="var(--accent)" stroke="var(--canvas)" strokeWidth={2} />}
        </svg>
      )}
      {f && (
        <div
          role="status" className="absolute pointer-events-none text-text-primary whitespace-nowrap"
          style={{
            top: 0, left: Math.max(0, Math.min(largura - 190, x(f.dia) + (x(f.dia) > largura / 2 ? -190 : 12))), width: 178,
            padding: '8px 10px', borderRadius: 8, fontSize: 13, lineHeight: 1.45, background: 'var(--vn-caixa-fundo)', border: '1px solid var(--vn-caixa-borda)',
          }}
        >
          <strong className="font-semibold">{formatar(f.valor)}</strong>{f.dica ? ` ${f.dica}` : ''}
          {f.media !== undefined && <div>{formatar(f.media)} na média</div>}
          <div className="text-text-secondary truncate">{diaPorExtenso(f.dia)}</div>
        </div>
      )}
    </div>
  );
}
