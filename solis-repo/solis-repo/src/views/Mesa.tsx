import { useCallback, useEffect, useState, type CSSProperties, type ReactNode } from 'react';
import { Botao } from '../components/Controles';
import { Markdown } from '../components/Markdown';
import { LinhaColuna } from '../components/TelaNova';
import {
  COMO_LIGAR,
  abrirMesa,
  apagarMesa,
  lerMesas,
  pararMesa,
  planoDaMesa,
  preverMesa,
  votarNaMesa,
  type Cadeira,
  type Mesa as Rodada,
  type Mesas,
  type TipoMesa,
} from '../servidor';
import { tokens } from './CartaoConsumo';
import { quando } from './CartaoAgendadas';

/** O Conselho e a Arena (backend/solis/mesa.py), nas abas da tela Agentes.
 *
 *  O Conselho é pra decidir: as propostas, o debate e a síntese, de onde ele marca
 *  o que entra no plano. A Arena é pra medir: as respostas lado a lado sem nome, e
 *  o nome, o tempo e os tokens só depois do voto.
 *
 *  PROVISÓRIO — desenho próprio, com as linhas e os campos da tela Agentes. */

const CAMPO =
  'bg-transparent outline-none text-text-primary placeholder:text-text-placeholder border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';
const TEXTO: CSSProperties = {
  fontSize: 'var(--cfg-rotulo)',
  lineHeight: 1.5,
  borderRadius: 'var(--mac-campo-raio)',
  padding: 'var(--mac-campo-py) var(--mac-campo-px)',
};
const MIUDO: CSSProperties = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 };
const CONSENSO = {
  consenso: 'As IAs chegaram a um consenso',
  parcial: 'Consenso parcial',
  nenhum: 'Sem consenso: a decisão é sua',
  sozinha: 'Só uma respondeu: não houve debate',
};
const ESTADO = { rodando: 'Rodando', feito: '', falhou: 'Não deu certo', parou: 'Foi parado', interrompida: 'Interrompido no meio' };

function Titulo({ children }: { children: ReactNode }) {
  return <h3 className="text-text-secondary" style={{ ...MIUDO, marginTop: 14 }}>{children}</h3>;
}

function Caixinha({ marcada, aoMudar, children }: { marcada: boolean; aoMudar: () => void; children: ReactNode }) {
  return (
    <label className="flex items-start text-text-primary cursor-pointer" style={{ gap: 10, fontSize: 'var(--cfg-rotulo)', lineHeight: 1.5, marginTop: 6 }}>
      <input type="checkbox" checked={marcada} onChange={aoMudar} className="accent-[var(--accent)] shrink-0" style={{ width: 16, height: 16, marginTop: 4 }} />
      <span className="min-w-0">{children}</span>
    </label>
  );
}

function Dobra({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <details style={{ marginTop: 10 }}>
      <summary className="text-text-secondary hover:text-text-primary cursor-pointer" style={MIUDO}>{titulo}</summary>
      <div style={{ paddingTop: 6 }}>{children}</div>
    </details>
  );
}

function Conselho({ m, nome, aoMudar }: { m: Rodada; nome: (c: string) => string; aoMudar: () => void }) {
  const [marcadas, definirMarcadas] = useState<Set<string>>(new Set());
  const [nota, definirNota] = useState('');
  const [fazendo, definirFazendo] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);
  const d = m.dados;
  const s = d.sintese;
  const de = Object.fromEntries(d.quem.map((x) => [x.letra, nome(x.nome ?? '')]));
  const trocar = (t: string) => definirMarcadas((x) => {
    const n = new Set(x);
    if (!n.delete(t)) n.add(t);
    return n;
  });
  const virarPlano = async () => {
    definirFazendo(true);
    const r = await planoDaMesa(m.id, [...marcadas], nota);
    definirFazendo(false);
    if ('erro' in r) return definirErro(r.erro);
    definirErro(null);
    aoMudar();
  };
  return (
    <>
      {s && (
        <>
          <div className={d.consenso === 'consenso' ? 'text-accent' : 'text-text-secondary'} style={MIUDO}>{d.consenso && CONSENSO[d.consenso]}</div>
          <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 1.55, marginTop: 6, textWrap: 'pretty' }}>{s.recomendacao}</p>
          {s.decisao_dele && <p className="text-text-primary" style={{ ...MIUDO, marginTop: 8 }}>Só você decide: {s.decisao_dele}</p>}
          <Titulo>Marque o que entra no plano</Titulo>
          <Caixinha marcada={marcadas.has(s.recomendacao)} aoMudar={() => trocar(s.recomendacao)}>A recomendação inteira</Caixinha>
          {s.convergem.map((t) => <Caixinha key={t} marcada={marcadas.has(t)} aoMudar={() => trocar(t)}>{t} <span className="text-text-secondary" style={MIUDO}>todas</span></Caixinha>)}
          {s.ideias.map((i) => (
            <Caixinha key={i.texto} marcada={marcadas.has(i.texto)} aoMudar={() => trocar(i.texto)}>
              {i.texto} <span className="text-text-secondary" style={MIUDO}>{de[i.de] ? `só ${de[i.de]}` : 'só uma'}</span>
            </Caixinha>
          ))}
          {([['Onde discordam', s.divergencias], ['Riscos', s.riscos]] as const).map(([t, itens]) => itens.length > 0 && (
            <div key={t}>
              <Titulo>{t}</Titulo>
              <ul className="list-disc text-text-primary" style={{ ...MIUDO, paddingLeft: 18 }}>{itens.map((i) => <li key={i} style={{ marginTop: 4 }}>{i}</li>)}</ul>
            </div>
          ))}
          <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 12 }}>
            <input value={nota} onChange={(e) => definirNota(e.target.value)} placeholder="O que mais o plano precisa respeitar (opcional)"
              aria-label="O que mais o plano precisa respeitar" className={`flex-1 min-w-[200px] ${CAMPO}`} style={TEXTO} />
            <Botao tipo="destaque" onClick={() => void virarPlano()} disabled={fazendo || (!marcadas.size && !nota.trim())}>
              {fazendo ? 'Escrevendo…' : d.plano ? 'Refazer o plano' : 'Fazer o plano'}
            </Botao>
          </div>
          {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}
          {d.plano && <div aria-label="O plano" style={{ marginTop: 14, fontSize: 'var(--cfg-rotulo)' }}><Markdown texto={d.plano.texto} /></div>}
        </>
      )}
      {d.rodadas?.map((r, n) => (
        <Dobra key={n} titulo={n === 0 ? 'As propostas, cada uma sozinha' : `O debate${d.rodadas!.length > 2 ? `, rodada ${n}` : ''}`}>
          {r.map((f) => (
            <div key={f.letra} style={{ marginBottom: 14, fontSize: 'var(--mem-origem)' }}>
              <div className="text-accent" style={MIUDO}>{de[f.letra]}{f.veredito === 'concordo' ? ' · concorda' : f.veredito === 'discordo' ? ' · discorda' : ''}</div>
              {f.texto ? <Markdown texto={f.texto} /> : <div className="text-[var(--erro)]" style={MIUDO}>Não respondeu: {f.erro}</div>}
            </div>
          ))}
        </Dobra>
      ))}
    </>
  );
}

function Resposta({ c, nome, ganhou }: { c: Cadeira; nome: (c: string) => string; ganhou: boolean }) {
  const medidas = c.nome && [
    c.segundos !== undefined && `${c.segundos.toLocaleString('pt-BR')} s`,
    c.saida ? tokens((c.entrada ?? 0) + c.saida) : 'tokens não informados',
    c.usd ? `US$ ${c.usd.toLocaleString('pt-BR', { maximumFractionDigits: 4 })}` : null,
  ].filter(Boolean).join(' · ');
  return (
    <div className="min-w-0 flex flex-col" style={{ border: `1px solid ${ganhou ? 'var(--accent)' : 'var(--divider)'}`, borderRadius: 'var(--kn-menu-raio)', padding: 14 }}>
      <div className={ganhou ? 'text-accent' : 'text-text-primary'} style={{ fontSize: 'var(--cfg-rotulo)', fontWeight: 500 }}>
        {c.nome ? `${c.letra} · ${nome(c.nome)}` : `Resposta ${c.letra}`}
      </div>
      {medidas && <div className="text-text-secondary" style={MIUDO}>{medidas}</div>}
      <div className="overflow-y-auto" style={{ marginTop: 8, fontSize: 'var(--mem-origem)', maxHeight: 420 }}>
        {c.texto ? <Markdown texto={c.texto} /> : <span className={c.erro ? 'text-[var(--erro)]' : 'text-text-secondary'} style={MIUDO}>{c.erro ? `Não respondeu: ${c.erro}` : 'Respondendo…'}</span>}
      </div>
    </div>
  );
}

function Arena({ m, nome, aoMudar }: { m: Rodada; nome: (c: string) => string; aoMudar: () => void }) {
  const d = m.dados;
  const votar = async (v: string) => {
    await votarNaMesa(m.id, v);
    aoMudar();
  };
  return (
    <>
      <div className="grid" style={{ gap: 12, gridTemplateColumns: 'repeat(auto-fit, minmax(min(240px, 100%), 1fr))' }}>
        {d.quem.map((c) => <Resposta key={c.letra} c={c} nome={nome} ganhou={d.voto === c.letra} />)}
      </div>
      {m.estado === 'feito' && !d.voto && (
        <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 12 }}>
          <span className="text-text-secondary" style={MIUDO}>Qual foi melhor? O nome aparece depois.</span>
          {d.quem.filter((c) => c.texto).map((c) => <Botao key={c.letra} onClick={() => void votar(c.letra)}>{`Resposta ${c.letra}`}</Botao>)}
          <Botao onClick={() => void votar('empate')}>Empate</Botao>
        </div>
      )}
      {d.voto === 'empate' && <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 10 }}>Você deu empate.</p>}
    </>
  );
}

export function Mesa({ tipo }: { tipo: TipoMesa }) {
  const [tudo, definirTudo] = useState<Mesas | null | undefined>(undefined);
  const [pedido, definirPedido] = useState('');
  const [quem, definirQuem] = useState<string[] | null>(null);
  const [rodadas, definirRodadas] = useState(1);
  const [aberta, definirAberta] = useState<number | null>(null);
  const [previsao, definirPrevisao] = useState<Awaited<ReturnType<typeof preverMesa>>>(null);
  const [erro, definirErro] = useState<string | null>(null);
  const ler = useCallback(() => void lerMesas(tipo).then(definirTudo), [tipo]);
  const rodando = tudo?.mesas.some((m) => m.estado === 'rodando') ?? false;
  useEffect(() => {
    ler();
    const t = window.setInterval(ler, rodando ? 1_500 : 15_000);
    return () => window.clearInterval(t);
  }, [ler, rodando]);

  const lugares = tudo?.lugares ?? [];
  const online = lugares.filter((l) => l.online).map((l) => l.nome);
  const sentados = quem ?? (online.length >= 2 ? online : lugares.map((l) => l.nome)).slice(0, 3);
  const n = sentados.length;
  const tamanho = Math.round(pedido.length / 200) * 200;
  useEffect(() => {
    if (n >= 2) void preverMesa(tipo, n, rodadas, tamanho).then(definirPrevisao);
  }, [tipo, n, rodadas, tamanho, tudo?.mesas.length]);

  if (tudo === null) return <p className="text-text-secondary" style={MIUDO}>Servidor do Solis desligado. {COMO_LIGAR}</p>;
  if (!tudo) return null;
  // "groq|openai/gpt-oss-20b": com uma IA só, quem senta são os modelos dela (mesa.cadeiras).
  const nome = (c: string) => tudo.lugares.find((l) => l.nome === c)?.rotulo
    ?? (c ? c.charAt(0).toUpperCase() + c.slice(1).replace(/\|(?:.*\/)?/, ' · ') : '');
  const sentar = (c: string) => definirQuem(sentados.includes(c) ? sentados.filter((x) => x !== c) : [...sentados, c].slice(-3));
  const abrir = async () => {
    if (!pedido.trim() || n < 2) return;
    const r = await abrirMesa(tipo, pedido, sentados, rodadas);
    if ('erro' in r) return definirErro(r.erro);
    definirErro(null);
    definirPedido('');
    definirAberta(r.id);
    ler();
  };

  return (
    <>
      <div className="flex flex-col" style={{ gap: 'var(--agd-campo-gap)', paddingBottom: 'var(--mem-item-pad-y)' }}>
        <textarea
          value={pedido} rows={3} onChange={(e) => definirPedido(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) void abrir();
          }}
          placeholder={tipo === 'conselho' ? 'A decisão, com o que pesa nela: prazo, dinheiro, o que já tentou' : 'Uma tarefa de verdade, das que você pede no dia a dia'}
          aria-label={tipo === 'conselho' ? 'O que o Conselho deve responder' : 'A tarefa da Arena'}
          className={`w-full resize-y ${CAMPO}`} style={TEXTO}
        />
        <div className="flex flex-wrap items-center" style={{ gap: '6px 16px' }}>
          {lugares.map((l) => (
            <label key={l.nome} className="flex items-center text-text-primary cursor-pointer" style={{ ...MIUDO, gap: 7 }}>
              <input type="checkbox" checked={sentados.includes(l.nome)} onChange={() => sentar(l.nome)} className="accent-[var(--accent)]" style={{ width: 15, height: 15 }} />
              {l.rotulo}
            </label>
          ))}
          {tipo === 'conselho' && (
            <select value={rodadas} onChange={(e) => definirRodadas(Number(e.target.value))} aria-label="Rodadas de debate"
              className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={{ ...MIUDO, borderRadius: 'var(--mac-campo-raio)', padding: '4px 8px' }}>
              <option value={0}>Sem debate, só as propostas</option>
              <option value={1}>Uma rodada de debate</option>
              <option value={2}>Até duas rodadas</option>
            </select>
          )}
        </div>
        {online.some((c) => c.includes('|')) && (
          <p className="text-text-secondary" style={MIUDO}>Só uma IA online está ligada, então quem senta são modelos diferentes dela. Com outra IA, as opiniões variam mais.</p>
        )}
        <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
          <Botao tipo="destaque" onClick={() => void abrir()} disabled={!pedido.trim() || n < 2}>{tipo === 'conselho' ? 'Reunir o Conselho' : 'Começar'}</Botao>
          <span className="text-text-secondary" style={MIUDO}>
            {n < 2 ? 'Precisa de pelo menos duas IAs ligadas em Configurações → Cérebros.'
              : previsao && `Uns ${tokens(previsao.tokens)} em ${previsao.pedidos} pedidos (${previsao.base}). Vai pra nuvem: não ponha nada privado.`}
          </span>
        </div>
        {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}
      </div>

      {tudo.placar.length > 0 && (
        <div role="group" aria-label="O placar" style={{ paddingBottom: 'var(--mem-item-pad-y)' }}>
          <Titulo>O placar dos seus votos</Titulo>
          {tudo.placar.map((p) => (
            <div key={p.nome} className="flex flex-wrap items-baseline justify-between border-t border-divider" style={{ gap: '2px 12px', padding: '8px 0' }}>
              <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{nome(p.nome)}</span>
              <span className="text-text-secondary" style={MIUDO}>
                {`ganhou ${p.vitorias} de ${p.jogos}`}
                {p.taxa !== null ? ` (${p.taxa}%)` : ''}
                {p.empates > 0 && ` · ${p.empates} ${p.empates === 1 ? 'empate' : 'empates'}`}
                {` · ${p.segundos.toLocaleString('pt-BR')} s`}
                {p.tokens !== null && ` · ${tokens(p.tokens)}`}
              </span>
            </div>
          ))}
          {tudo.placar.some((p) => p.taxa === null) && <p className="text-text-secondary" style={MIUDO}>A porcentagem aparece com 5 votos: antes disso, é sorte.</p>}
        </div>
      )}

      {tudo.mesas.map((m) => {
        const estado = m.estado === 'rodando' ? (m.dados.fase ?? 'respondendo') : ESTADO[m.estado];
        return (
          <div key={m.id}>
            <LinhaColuna aoClicar={() => definirAberta((x) => (x === m.id ? null : m.id))} rotulo={m.pedido}>
              <div className="text-text-primary truncate" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>{m.pedido}</div>
              <div className={m.estado === 'rodando' ? 'text-accent' : m.estado === 'falhou' ? 'text-[var(--erro)]' : 'text-text-secondary'}
                style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}>
                {[estado && estado.charAt(0).toUpperCase() + estado.slice(1), m.dados.consenso && CONSENSO[m.dados.consenso],
                  tipo === 'arena' && m.estado === 'feito' && !m.dados.voto && 'Esperando o seu voto', quando(m.criada)].filter(Boolean).join(' · ')}
              </div>
            </LinhaColuna>
            {aberta === m.id && (
              <div style={{ paddingBlock: 'var(--mem-item-pad-y)' }}>
                {m.dados.motivo && <p className="text-[var(--erro)]" style={MIUDO}>{m.dados.motivo.charAt(0).toUpperCase() + m.dados.motivo.slice(1)}.</p>}
                {tipo === 'conselho' ? <Conselho m={m} nome={nome} aoMudar={ler} /> : <Arena m={m} nome={nome} aoMudar={ler} />}
                <div style={{ marginTop: 14 }}>
                  <button type="button" className="text-text-secondary hover:text-text-primary hover:underline" style={MIUDO}
                    onClick={() => void (m.estado === 'rodando' ? pararMesa(m.id) : apagarMesa(m.id)).then(ler)}>
                    {m.estado === 'rodando' ? 'Parar' : 'Apagar'}
                  </button>
                </div>
              </div>
            )}
          </div>
        );
      })}
    </>
  );
}
