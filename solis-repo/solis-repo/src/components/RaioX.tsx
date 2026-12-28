import { useEffect, useState, type CSSProperties, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { explicarRaioX, lerRaioX, type RaioXProjeto } from '../servidor';
import { Botao } from './Controles';
import { Icone } from './icons';

/** O Raio-X da pasta de projeto (backend/solis/raiox.py): as partes, do tamanho que
 *  têm, quem usa quem, as peças, como roda e do que precisa. Isso é lido do código. A
 *  explicação em palavras é pedida à parte, porque vai pra uma IA e pode errar.
 *
 *  PROVISÓRIO — desenho próprio, na caixa do editor de projeto (--cfg-card-*). */

const MIUDO: CSSProperties = { fontSize: 'var(--cfg-dica)', lineHeight: 1.5 };
const n = (x: number) => x.toLocaleString('pt-BR');

function Bloco({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section style={{ marginTop: 20 }}>
      <h3 className="text-text-secondary" style={MIUDO}>{titulo}</h3>
      {children}
    </section>
  );
}

export function RaioX({ conversa, aoFechar }: { conversa: number; aoFechar: () => void }) {
  const [r, definirR] = useState<RaioXProjeto | { erro: string } | null>(null);
  const [fazendo, definirFazendo] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);
  useEffect(() => {
    void lerRaioX(conversa).then(definirR);
  }, [conversa]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && aoFechar();
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [aoFechar]);
  const p = r && !('erro' in r) ? r : null;
  const maior = Math.max(1, ...(p?.partes.map((x) => x.linhas) ?? []));
  const explicar = async () => {
    definirFazendo(true);
    const e = await explicarRaioX(conversa);
    definirFazendo(false);
    if ('erro' in e) return definirErro(e.erro);
    definirErro(null);
    if (p) definirR({ ...p, explicacao: e });
  };
  const x = p?.explicacao;
  return createPortal(
    <div
      className="fixed inset-0 flex items-center justify-center font-sans text-text-primary"
      style={{ zIndex: 50, background: 'rgb(0 0 0 / 0.45)' }}
      onMouseDown={(e) => e.target === e.currentTarget && aoFechar()}
    >
      <div
        role="dialog" aria-label="Raio-X do projeto" className="border border-divider bg-canvas overflow-y-auto"
        style={{ width: 'min(760px, calc(100vw - 32px))', maxHeight: 'calc(100vh - 64px)', borderRadius: 'var(--cfg-card-raio)', padding: 'var(--cfg-card-pad)', boxShadow: '0 16px 48px rgb(0 0 0 / 0.35)' }}
      >
        <div className="flex items-start justify-between" style={{ gap: 16 }}>
          <div className="min-w-0">
            <h2 style={{ fontSize: 'var(--cfg-secao)' }}>{p ? p.nome : 'Raio-X'}</h2>
            <p className="text-text-secondary" style={MIUDO}>
              {!r ? 'Lendo a pasta…' : 'erro' in r ? r.erro
                : `${n(r.arquivos)} arquivos, ${n(r.linhas)} linhas${r.linhas_de_teste ? `, ${Math.round((100 * r.linhas_de_teste) / Math.max(1, r.linhas))}% de testes` : ', sem testes'}`
                  + (r.inteiro ? '' : '. A pasta é grande: li só o começo')}
            </p>
          </div>
          <button type="button" aria-label="Fechar" onClick={aoFechar} className="text-text-secondary hover:text-text-primary shrink-0 flex items-center justify-center"
            style={{ width: 'var(--mac-alvo)', height: 'var(--mac-alvo)', marginTop: -6, marginRight: -8 }}>
            <Icone nome="adicionar" tamanho={18} style={{ transform: 'rotate(45deg)' }} />
          </button>
        </div>
        {p && (
          <>
            {x?.resumo && <p style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 1.55, marginTop: 14, textWrap: 'pretty' }}>{x.resumo}</p>}
            {x?.caminho && <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 8, textWrap: 'pretty' }}>{x.caminho}</p>}
            <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 12 }}>
              <Botao tipo={x ? undefined : 'destaque'} onClick={() => void explicar()} disabled={fazendo}>
                {fazendo ? 'Escrevendo…' : x ? 'Explicar de novo' : 'Explicar em palavras'}
              </Botao>
              <span className="text-text-secondary" style={MIUDO}>
                {x ? `Escrito por uma IA (${x.por}): pode errar.` : 'Manda pra uma IA os nomes das pastas, o LEIA-ME e o começo dos maiores arquivos.'}
              </span>
            </div>
            {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}

            <Bloco titulo="As partes, da maior pra menor">
              <ul>
                {p.partes.map((a) => (
                  <li key={a.pasta} className="border-b border-divider last:border-b-0" style={{ padding: '10px 0' }}>
                    <div className="flex items-baseline justify-between" style={{ gap: 12 }}>
                      <span className="font-mono truncate" style={{ fontSize: 'var(--cod-texto)' }}>{a.pasta === '.' ? 'na raiz' : a.pasta}</span>
                      <span className="text-text-secondary shrink-0" style={MIUDO}>{n(a.linhas)} linhas{a.lingua ? ` · ${a.lingua}` : ''}</span>
                    </div>
                    <div className="bg-divider" style={{ height: 4, borderRadius: 2, marginTop: 6 }}>
                      <div className="bg-accent" style={{ height: 4, borderRadius: 2, width: `${Math.max(1, (100 * a.linhas) / maior)}%` }} />
                    </div>
                    {(x?.partes[a.pasta] || a.tipo) && <p style={{ ...MIUDO, marginTop: 6, textWrap: 'pretty' }}>{x?.partes[a.pasta] ?? `Pelo nome: ${a.tipo}.`}</p>}
                    {a.usa.length > 0 && <p className="text-text-secondary" style={MIUDO}>Usa {a.usa.map((u) => (u.pasta === '.' ? 'a raiz' : u.pasta)).join(', ')}</p>}
                  </li>
                ))}
              </ul>
            </Bloco>
            {p.pecas.length > 0 && (
              <Bloco titulo="Do que é feito">
                <p style={{ ...MIUDO, marginTop: 4 }}>{p.pecas.map((a) => `${a.nome}: ${a.faz}`).join(' · ')}</p>
              </Bloco>
            )}
            {p.comandos.length > 0 && (
              <Bloco titulo="Como roda">
                {p.comandos.map((c) => (
                  <div key={c.comando} className="font-mono" style={{ ...MIUDO, overflowWrap: 'anywhere' }}>
                    {c.comando} <span className="text-text-secondary">{c.roda}</span>
                  </div>
                ))}
              </Bloco>
            )}
            {(p.servicos.length > 0 || p.variaveis.length > 0) && (
              <Bloco titulo="Do que precisa de fora">
                {p.servicos.length > 0 && <p style={{ ...MIUDO, overflowWrap: 'anywhere' }}>Fala com {p.servicos.join(', ')}</p>}
                {p.variaveis.length > 0 && <p className="font-mono text-text-secondary" style={{ ...MIUDO, overflowWrap: 'anywhere' }}>{p.variaveis.join(', ')}</p>}
              </Bloco>
            )}
            {x && x.comece_por.length > 0 && (
              <Bloco titulo="Por onde começar a ler">
                {x.comece_por.map((c) => (
                  <p key={c.arquivo} style={MIUDO}><span className="font-mono">{c.arquivo}</span> <span className="text-text-secondary">{c.por_que}</span></p>
                ))}
              </Bloco>
            )}
          </>
        )}
      </div>
    </div>,
    document.body,
  );
}
