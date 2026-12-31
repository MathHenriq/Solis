import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react';
import { apagarDoCaderno, guardarCaderno, lerCaderno, type Caderno, type ParteDoProjeto } from '../servidor';
import { quando } from '../views/CartaoAgendadas';
import { Botao } from './Controles';
import { Icone } from './icons';

/** O caderno do projeto, na barra do projeto (backend/solis/caderno.py): o plano, a
 *  parte de cada IA e o que cada uma fez. É o que qualquer IA lê antes de mexer na
 *  pasta; aqui ele vê e corrige o mesmo texto.
 *
 *  PROVISÓRIO — desenho próprio, na caixa e nas medidas do painel do git. */

const MIUDO: CSSProperties = { fontSize: 'var(--et-chip-texto)', lineHeight: 1.5 };
const CAMPO =
  'bg-transparent outline-none text-text-primary placeholder:text-text-secondary border border-divider focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';
const CAIXA: CSSProperties = { ...MIUDO, borderRadius: 'var(--mac-campo-raio)', padding: '6px 8px' };
const COMO: Record<string, string> = { parou: 'você parou no meio', caiu: 'caiu no meio' };

export function PainelCaderno({ conversa, respondendo }: { conversa: number; respondendo: boolean }) {
  const [c, definirC] = useState<Caderno | null>(null);
  const [aberto, definirAberto] = useState(false);
  const [plano, definirPlano] = useState('');
  const [partes, definirPartes] = useState<ParteDoProjeto[]>([]);
  const [erro, definirErro] = useState(false);
  const caixa = useRef<HTMLDivElement>(null);

  const receber = useCallback((r: Caderno | null) => {
    if (!r?.pasta) return definirC(null);
    definirC(r);
    definirPlano(r.plano);
    definirPartes(r.partes);
  }, []);
  useEffect(() => {
    if (!respondendo) void lerCaderno(conversa).then(receber);
  }, [respondendo, conversa, receber]);
  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => !caixa.current?.contains(e.target as Node) && definirAberto(false);
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && definirAberto(false);
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('mousedown', fora);
      document.removeEventListener('keydown', esc);
    };
  }, [aberto]);

  if (!c) return null;
  const nome = (q: string) => c.quem.find((x) => x.nome === q)?.rotulo ?? q;
  const mudado = plano !== c.plano || JSON.stringify(partes) !== JSON.stringify(c.partes);
  const mudarParte = (i: number, p: Partial<ParteDoProjeto>) => definirPartes((l) => l.map((x, j) => (j === i ? { ...x, ...p } : x)));
  const salvar = async () => {
    const r = await guardarCaderno(conversa, plano, partes.map((p) => ({ ...p, caminhos: p.caminhos.map((x) => x.trim()).filter(Boolean) })));
    definirErro(!r);
    if (r) receber(r);
  };

  return (
    <div ref={caixa}>
      <button
        type="button" aria-haspopup="dialog" aria-expanded={aberto} onClick={() => definirAberto((a) => !a)}
        className="flex items-center text-text-secondary hover:text-text-primary"
        style={{ gap: 6, fontSize: 'var(--et-dobra-texto)', height: 28 }}
      >
        <Icone nome="documento" tamanho={16} />
        Caderno
        <Icone nome="chevron" tamanho={14} style={{ transform: aberto ? 'rotate(180deg)' : undefined }} />
      </button>
      {aberto && (
        <div
          role="dialog" aria-label="Caderno do projeto"
          className="absolute left-0 z-10 border border-divider bg-canvas overflow-y-auto"
          style={{
            bottom: 'calc(100% + var(--kn-menu-top))',
            width: 'var(--git-largura)',
            maxWidth: 'calc(100vw - 32px)',
            maxHeight: '70vh',
            padding: '10px 14px 14px',
            borderRadius: 'var(--kn-menu-raio)',
            boxShadow: '0 8px 24px rgb(0 0 0 / 0.25)',
          }}
        >
          <p className="text-text-secondary" style={MIUDO}>Toda IA lê isto antes de mexer nesta pasta.</p>
          <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 6, overflowWrap: 'anywhere' }}>
            {c.regras.length ? (
              <>E segue as regras de <span className="font-mono text-text-primary">{c.regras.map((r) => r.caminho).join(', ')}</span></>
            ) : (
              'Sem regras escritas. Pra ter, crie um AGENTS.md ou um CLAUDE.md na pasta.'
            )}
          </p>
          <label className="block" style={{ marginTop: 10 }}>
            <span className="text-text-primary" style={MIUDO}>O plano</span>
            <textarea
              value={plano} rows={4} onChange={(e) => definirPlano(e.target.value)} aria-label="O plano do projeto"
              placeholder="As etapas, em ordem. Também dá pra pedir na conversa: “escreve o plano no caderno”"
              className={`block w-full resize-y ${CAMPO}`} style={{ ...CAIXA, marginTop: 4 }}
            />
          </label>
          <div className="text-text-primary" style={{ ...MIUDO, marginTop: 12 }}>A parte de cada IA</div>
          {partes.map((p, i) => (
            <div key={i} className="flex items-center" style={{ gap: 6, marginTop: 6 }}>
              <select value={p.quem} onChange={(e) => mudarParte(i, { quem: e.target.value })} aria-label="Quem cuida"
                className={`bg-canvas shrink-0 ${CAMPO}`} style={CAIXA}>
                {!c.quem.some((x) => x.nome === p.quem) && <option value={p.quem}>{p.quem}</option>}
                {c.quem.map((x) => <option key={x.nome} value={x.nome}>{x.rotulo}</option>)}
              </select>
              <input value={p.caminhos.join(', ')} onChange={(e) => mudarParte(i, { caminhos: e.target.value.split(/,\s*/) })}
                placeholder="backend, src/telas, *.css" aria-label="Pastas ou arquivos" className={`flex-1 min-w-0 font-mono ${CAMPO}`} style={CAIXA} />
              <button type="button" aria-label={`Tirar a parte de ${nome(p.quem)}`} onClick={() => definirPartes((l) => l.filter((_, j) => j !== i))}
                className="text-text-secondary hover:text-text-primary shrink-0 flex items-center justify-center" style={{ width: 28, height: 28 }}>
                <Icone nome="adicionar" tamanho={14} style={{ transform: 'rotate(45deg)' }} />
              </button>
            </div>
          ))}
          <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 6 }}>
            {partes.length ? 'Editar fora da parte pede a sua aprovação, mesmo aceitando edições. ' : 'Sem divisão: qualquer IA mexe em tudo. '}
            <button type="button" className="text-accent hover:underline"
              onClick={() => definirPartes((l) => [...l, { quem: c.quem[0]?.nome ?? 'claude', caminhos: [], papel: '' }])}>
              Dar uma parte
            </button>
          </p>
          {mudado && (
            <div className="flex items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 10 }}>
              <Botao tipo="destaque" onClick={() => void salvar()}>Salvar</Botao>
              <Botao onClick={() => receber(c)}>Cancelar</Botao>
              {erro && <span role="alert" className="text-[var(--erro)]" style={MIUDO}>Não consegui salvar.</span>}
            </div>
          )}
          <div className="border-t border-divider" style={{ margin: '14px 0 4px' }} />
          {!c.entradas.length && <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 8 }}>Nenhuma IA mudou nada aqui ainda.</p>}
          <ul aria-label="O que cada IA fez">
            {c.entradas.map((e) => (
              <li key={e.id} className="border-b border-divider last:border-b-0" style={{ padding: '8px 0' }}>
                <div className="flex items-baseline justify-between" style={{ ...MIUDO, gap: 12 }}>
                  <span className="text-text-primary">
                    {e.agente ? `${e.agente} (${nome(e.cerebro)})` : nome(e.cerebro)}
                    {COMO[e.estado] && <span className="text-[var(--erro)]">{` · ${COMO[e.estado]}`}</span>}
                  </span>
                  <span className="text-text-secondary shrink-0">
                    {quando(e.quando)}
                    <button type="button" className="hover:text-text-primary hover:underline" style={{ marginLeft: 10 }}
                      onClick={() => void apagarDoCaderno(e.id).then(() => lerCaderno(conversa)).then(receber)}>
                      Apagar
                    </button>
                  </span>
                </div>
                {e.pedido && <div className="text-text-secondary truncate" title={e.pedido} style={MIUDO}>{e.pedido}</div>}
                {([['', e.feito], ['Por quê: ', e.por_que], ['Falta: ', e.falta]] as const).map(([r, t]) => t && (
                  <div key={r} className="text-text-primary" style={MIUDO}>{r}{t}</div>
                ))}
                {e.arquivos.length > 0 && (
                  <div className="font-mono text-text-secondary" style={{ ...MIUDO, overflowWrap: 'anywhere' }}>
                    {e.arquivos.slice(0, 8).map((a) => a.caminho).join(', ')}
                    {e.arquivos.length > 8 && ` e mais ${e.arquivos.length - 8}`}
                  </div>
                )}
                {e.fora.length > 0 && (
                  <div className="text-[var(--erro)]" style={{ ...MIUDO, overflowWrap: 'anywhere' }}>
                    Fora da parte dela: {e.fora.map((f) => `${f.caminho} (de ${f.dono})`).join(', ')}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
