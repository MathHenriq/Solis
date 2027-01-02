import { useEffect, useRef, useState } from 'react';
import { quando } from '../datas';
import type { Nota } from '../servidor';
import { Icone } from './icons';

/** O sino e as notas laterais: quem cuida de um assunto deixa uma observação, e ele
 *  abre quando quiser (docs/IDEIAS.md; backend/solis/notas.py). Só o ponto diz que há
 *  nota: nada pula na tela. Desenho próprio, com o menu dos estilos como base.
 *  `abrePara`: na barra lateral ele fica no pé e abre pra cima; no topo, pra baixo. */
export function Sino({
  notas,
  aoVer,
  aoAgir,
  tamanho = 20,
  abrePara,
}: {
  notas: Nota[];
  aoVer: (id?: number) => void;
  /** O botão de uma observação. Vazio enquanto uma resposta está chegando. */
  aoAgir?: (id: number) => void;
  tamanho?: number;
  abrePara: 'cima' | 'baixo';
}) {
  const [aberto, definir] = useState(false);
  const caixa = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => !caixa.current?.contains(e.target as Node) && definir(false);
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && definir(false);
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('mousedown', fora);
      document.removeEventListener('keydown', esc);
    };
  }, [aberto]);
  const n = notas.length;
  const rotulo = n ? `${n} ${n === 1 ? 'observação' : 'observações'}` : 'Observações';
  return (
    <div ref={caixa} className="relative flex">
      <button
        type="button" aria-label={rotulo} title={rotulo} aria-expanded={aberto} onClick={() => definir((a) => !a)}
        className="relative text-text-secondary hover:text-text-primary"
      >
        <Icone nome="sino" tamanho={tamanho} />
        {n > 0 && (
          <span aria-hidden className="absolute bg-accent" style={{ width: 7, height: 7, borderRadius: 999, top: 0, right: 0 }} />
        )}
      </button>
      {aberto && (
        <div
          role="dialog" aria-label="Observações"
          className={`fixed bg-canvas border border-divider overflow-y-auto ${abrePara === 'cima' ? '' : 'right-2xl'}`}
          style={{
            width: 'min(360px, calc(100vw - 44px))',
            maxHeight: '60vh',
            borderRadius: 'var(--kn-menu-raio)',
            boxShadow: '0 8px 24px rgb(0 0 0 / 0.25)',
            padding: '6px 16px',
            zIndex: 40,
            ...(abrePara === 'cima' ? { left: 'calc(var(--sidebar-width) + 8px)', bottom: 12 } : { top: 'var(--topo-h)' }),
          }}
        >
          {!n && <p className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', padding: '10px 0' }}>Nenhuma observação nova.</p>}
          {notas.map((x, i) => (
            <div key={x.id} className={i ? 'border-t border-divider' : ''} style={{ padding: '12px 0' }}>
              <div className="flex items-baseline justify-between text-text-secondary" style={{ gap: 12, fontSize: 'var(--cfg-dica)' }}>
                <span className="text-accent">{x.nome}</span>
                <span>{quando(x.criada)}</span>
              </div>
              <p className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)', marginTop: 4, textWrap: 'pretty' }}>{x.texto}</p>
              {x.citacao && (
                <p className="text-text-secondary border-l border-divider" style={{ fontSize: 'var(--cfg-dica)', marginTop: 6, paddingLeft: 10, overflowWrap: 'anywhere' }}>
                  {x.citacao}
                </p>
              )}
              <div className="flex" style={{ gap: 16, marginTop: 6, fontSize: 'var(--cfg-dica)' }}>
                {x.acao && (
                  <button
                    type="button" disabled={!aoAgir} title={aoAgir ? undefined : 'Espere a resposta que está chegando.'}
                    onClick={() => {
                      definir(false);
                      aoAgir?.(x.id);
                    }}
                    className="text-accent hover:underline disabled:opacity-50"
                  >
                    {x.acao}
                  </button>
                )}
                <button type="button" onClick={() => aoVer(x.id)} className="text-text-secondary hover:text-text-primary hover:underline">
                  {x.acao ? 'Não precisa' : 'Ok, vi'}
                </button>
              </div>
            </div>
          ))}
          {n > 1 && (
            <button
              type="button" onClick={() => aoVer()}
              className="w-full text-left border-t border-divider text-text-secondary hover:text-text-primary"
              style={{ fontSize: 'var(--cfg-dica)', padding: '10px 0' }}
            >
              Vi todas
            </button>
          )}
        </div>
      )}
    </div>
  );
}
