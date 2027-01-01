import { useCallback, useEffect, useState, type CSSProperties } from 'react';
import { Botao } from '../components/Controles';
import { LinhaColuna } from '../components/TelaNova';
import {
  COMO_LIGAR,
  entendiConceito,
  lerProvas,
  medirModelos,
  modelosPraMedir,
  pararProvas,
  type ModeloMedido,
  type OQueMedir,
  type ProvasTudo,
  type Veredito,
} from '../servidor';
import { boletim, tokens } from './CartaoConsumo';

/** As provas do Argos (backend/solis/provas.py), na aba da tela Agentes: o acerto, o tempo
 *  e o custo de cada modelo, por tipo de tarefa, e um conceito novo por vez.
 *
 *  A faixa desenhada é o quanto o acerto pode variar (o intervalo); o ponto, o medido. Os
 *  números da faixa e os tokens só aparecem escritos depois que ele chega no conceito: antes
 *  disso seriam números sem explicação. O desenho segue uma cor só, e o texto do lado diz o
 *  mesmo que ele.
 *
 *  PROVISÓRIO — desenho próprio, com as linhas da tela Agentes. */

const MIUDO: CSSProperties = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 };
const n1 = (v: number) => v.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
const usd = (v: number) => `US$ ${v.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: v < 0.1 ? 3 : 2 })}`;

function conclusao(v: Veredito, ms: ModeloMedido[], minimo: number): string {
  const nome = (k?: string | null) => ms.find((m) => m.chave === k)?.nome ?? '';
  if (v.tipo === 'melhor') return `${nome(v.quem)} acerta mais, com folga.`;
  if (v.tipo === 'empate') {
    return `Empate no acerto entre ${(v.entre ?? []).map(nome).join(' e ')}. O mais ${v.por === 'preço' ? 'barato' : 'rápido'} é ${nome(v.quem)}.`;
  }
  return ms.length < 2 ? 'Com um modelo só não há o que comparar.' : `Ainda é cedo: faltam provas (${minimo} em pelo menos dois modelos).`;
}

function Modelo({ m, sabe }: { m: ModeloMedido; sabe: (c: string) => boolean }) {
  const pct = (100 * m.certas) / m.n;
  const custo = m.por_mil === null ? 'preço não achado' : m.por_mil === 0 ? 'roda no PC' : `${usd(m.por_mil)} por mil tarefas`;
  return (
    <div className="border-t border-divider" style={{ padding: '10px 0' }}>
      <div className="flex flex-wrap items-baseline justify-between" style={{ gap: '2px 12px' }}>
        <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{m.nome}</span>
        <span className="text-text-secondary" style={MIUDO}>
          {[`${m.certas} de ${m.n}`, sabe('intervalo') && `de ${m.de}% a ${m.ate}%`, `${n1(m.segundos)} s`, custo, sabe('token') && m.tokens && tokens(m.tokens)]
            .filter(Boolean).join(' · ')}
        </span>
      </div>
      <div aria-hidden title={`Acertou ${Math.round(pct)}%. O acerto de verdade deve estar entre ${m.de}% e ${m.ate}%.`}
        className="relative bg-[color-mix(in_srgb,var(--text-primary)_9%,transparent)]" style={{ height: 6, borderRadius: 3, marginTop: 9, marginBottom: 3 }}>
        <div className="absolute bg-[color-mix(in_srgb,var(--accent)_38%,transparent)]" style={{ left: `${m.de}%`, width: `${Math.max(1, m.ate - m.de)}%`, height: 6, borderRadius: 3 }} />
        <div className="absolute bg-accent" style={{ left: `calc(${pct}% - ${(pct / 100) * 10}px)`, top: -2, width: 10, height: 10, borderRadius: 5, boxShadow: '0 0 0 2px var(--canvas)' }} />
      </div>
      {m.parcial && <div className="text-text-secondary" style={MIUDO}>Fez só parte dos tipos: fica fora da comparação do total.</div>}
    </div>
  );
}

function Licao({ t, aoMudar }: { t: ProvasTudo; aoMudar: (t: ProvasTudo) => void }) {
  const [fundo, definirFundo] = useState(0);
  const l = t.licao;
  useEffect(() => definirFundo(0), [l?.id]);
  const marcar = (id: string, sim: boolean) => void entendiConceito(id, sim).then((r) => r && aoMudar(r));
  return (
    <div style={{ paddingBottom: 'var(--mem-item-pad-y)' }}>
      {l && (
        <section aria-label={`Pra entender: ${l.nome}`} style={{ border: '1px solid var(--divider)', borderRadius: 'var(--kn-menu-raio)', padding: 14 }}>
          <div className="flex flex-wrap items-baseline justify-between" style={{ gap: '2px 12px' }}>
            <h3 className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)', fontWeight: 500 }}>{l.nome}</h3>
            <span className="text-text-secondary" style={MIUDO}>{l.em} de {l.quantos}</span>
          </div>
          {l.textos.slice(0, fundo + 1).map((x) => (
            <p key={x} className="text-text-primary" style={{ fontSize: 'var(--mem-origem)', lineHeight: 1.55, marginTop: 6, textWrap: 'pretty' }}>{x}</p>
          ))}
          <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 12 }}>
            <Botao tipo="destaque" onClick={() => marcar(l.id, true)}>Entendi</Botao>
            {fundo < l.textos.length - 1 && <Botao onClick={() => definirFundo(fundo + 1)}>{fundo ? 'E a conta?' : 'Um exemplo'}</Botao>}
          </div>
        </section>
      )}
      {t.ja_visto.length > 0 && (
        <details style={{ marginTop: 10 }}>
          <summary className="text-text-secondary hover:text-text-primary cursor-pointer" style={MIUDO}>O que você já viu ({t.ja_visto.length})</summary>
          {t.ja_visto.map((c) => (
            <div key={c.id} style={{ ...MIUDO, marginTop: 8 }}>
              <div className="flex justify-between text-text-primary" style={{ gap: 12 }}>
                {c.nome}
                <button type="button" className="text-text-secondary hover:text-text-primary hover:underline" onClick={() => marcar(c.id, false)}>Explicar de novo</button>
              </div>
              <div className="text-text-secondary">{c.textos.join(' ')}</div>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}

function Medir({ aoComecar, aoFechar }: { aoComecar: () => void; aoFechar: () => void }) {
  const [ha, definirHa] = useState<OQueMedir | null>(null);
  const [quais, definirQuais] = useState<string[]>([]);
  const [tipos, definirTipos] = useState<string[]>([]);
  const [vezes, definirVezes] = useState(2);
  const [erro, definirErro] = useState<string | null>(null);
  useEffect(() => void modelosPraMedir().then((r) => {
    definirHa(r);
    if (r) definirQuais(r.sugeridos.map((s) => `${s.cerebro}|${s.modelo}`));
    if (r) definirTipos(r.tipos.map((x) => x.id));
  }), []);
  if (!ha) return <p className="text-text-secondary" style={MIUDO}>Vendo quais modelos há…</p>;
  const trocar = (l: string[], x: string) => (l.includes(x) ? l.filter((y) => y !== x) : [...l, x]);
  const deCada = tipos.length * vezes;
  const porCerebro = new Map<string, number>();
  for (const q of quais) porCerebro.set(q.split('|')[0], (porCerebro.get(q.split('|')[0]) ?? 0) + deCada);
  const minutos = Math.ceil(Math.max(0, ...[...porCerebro].map(([c, n]) => (n * Math.max(ha.espaco[c] ?? 20, 5)) / 60)));
  const dias = Math.max(1, ...quais.map((q) => Math.ceil(deCada / (ha.por_dia[q.split('|')[0]] ?? 30))));
  const comecar = async () => {
    const r = await medirModelos(quais.map((q) => ({ cerebro: q.slice(0, q.indexOf('|')), modelo: q.slice(q.indexOf('|') + 1) })), tipos, vezes);
    if ('erro' in r) return definirErro(r.erro);
    aoComecar();
  };
  const caixa = (marcada: boolean, mudar: () => void, texto: string, dica?: string, para = false) => (
    <label key={texto} title={dica} className={`flex items-center text-text-primary ${para ? 'opacity-50' : 'cursor-pointer'}`} style={{ ...MIUDO, gap: 7 }}>
      <input type="checkbox" checked={marcada} disabled={para} onChange={mudar} className="accent-[var(--accent)]" style={{ width: 15, height: 15 }} />
      {texto}
    </label>
  );
  return (
    <div style={{ paddingBottom: 'var(--mem-item-pad-y)' }}>
      {ha.cerebros.map((c) => (
        <fieldset key={c.cerebro} style={{ marginTop: 10 }}>
          <legend className="text-text-secondary" style={MIUDO}>{c.nome}</legend>
          <div className="flex flex-wrap overflow-y-auto" style={{ gap: '6px 16px', marginTop: 4, maxHeight: 150 }}>
            {c.modelos.map((m) => {
              const k = `${c.cerebro}|${m.id}`;
              return caixa(quais.includes(k), () => definirQuais(trocar(quais, k)), m.rotulo, m.id, !quais.includes(k) && quais.length >= ha.maximo);
            })}
          </div>
        </fieldset>
      ))}
      <fieldset style={{ marginTop: 14 }}>
        <legend className="text-text-secondary" style={MIUDO}>As tarefas</legend>
        <div className="flex flex-wrap" style={{ gap: '6px 16px', marginTop: 4 }}>
          {ha.tipos.map((t) => caixa(tipos.includes(t.id), () => definirTipos(trocar(tipos, t.id)), t.nome, t.mede))}
        </div>
      </fieldset>
      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 14 }}>
        <label className="flex items-center text-text-secondary" style={{ ...MIUDO, gap: 8 }}>
          Provas de cada tipo
          <select value={vezes} onChange={(e) => definirVezes(Number(e.target.value))}
            className="solis-data bg-canvas text-text-primary outline-none border border-[var(--vn-caixa-borda)]" style={{ ...MIUDO, borderRadius: 'var(--mac-campo-raio)', padding: '4px 8px' }}>
            {Array.from({ length: ha.vezes_max }, (_, i) => i + 1).map((v) => <option key={v}>{v}</option>)}
          </select>
        </label>
        <Botao tipo="destaque" onClick={() => void comecar()} disabled={!quais.length || !tipos.length}>Começar</Botao>
        <Botao onClick={aoFechar}>Cancelar</Botao>
      </div>
      {quais.length > 0 && tipos.length > 0 && (
        <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 8 }}>
          {`${quais.length * deCada} provas, ${dias > 1 ? `em uns ${dias} dias (há um teto por dia, pra não gastar a cota que você usa)` : `em uns ${minutos} min`}, no fundo. As perguntas são inventadas: nada seu vai junto.`}
        </p>
      )}
      {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}
    </div>
  );
}

export function Provas() {
  const [t, definirT] = useState<ProvasTudo | null | undefined>(undefined);
  const [medindo, definirMedindo] = useState(false);
  const [aberto, definirAberto] = useState<string | null>(null);
  const ler = useCallback(() => void lerProvas().then(definirT), []);
  const andando = (t?.fila ?? 0) > 0;
  useEffect(() => {
    ler();
    const r = window.setInterval(ler, andando ? 4_000 : 30_000);
    return () => window.clearInterval(r);
  }, [ler, andando]);
  if (t === null) return <p className="text-text-secondary" style={MIUDO}>Servidor do Solis desligado. {COMO_LIGAR}</p>;
  if (!t) return null;
  // O conceito de agora conta como sabido: a tela mostra o número que a explicação está explicando.
  const sabe = (c: string) => t.sabe.includes(c) || t.licao?.id === c;
  const vazio = !t.geral.length;
  return (
    <>
      <div style={{ paddingBottom: 'var(--mem-item-pad-y)' }}>
        {vazio && !andando && (
          <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 1.55, textWrap: 'pretty' }}>
            O Argos dá as mesmas provas a cada modelo, do tipo que você pede no dia a dia, e um código confere a resposta. Sai quem acerta mais, em quanto tempo e por quanto.
          </p>
        )}
        {!vazio && <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 1.55, textWrap: 'pretty' }}>{conclusao(t.veredito, t.geral, t.minimo)}</p>}
        {andando && t.feitas && (
          <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 8 }} role="status">
            <span className="text-accent" style={MIUDO}>{`Medindo: ${t.feitas.total - t.feitas.na_fila} de ${t.feitas.total}. ${t.espera}`}</span>
            <button type="button" className="text-text-secondary hover:text-text-primary hover:underline" style={MIUDO} onClick={() => void pararProvas().then(ler)}>Parar</button>
          </div>
        )}
        {!medindo && !andando && <div style={{ marginTop: 12 }}><Botao tipo={vazio ? 'destaque' : undefined} onClick={() => definirMedindo(true)}>{vazio ? 'Medir os modelos' : 'Medir mais'}</Botao></div>}
      </div>
      {medindo && !andando && <Medir aoFechar={() => definirMedindo(false)} aoComecar={() => { definirMedindo(false); ler(); }} />}

      {!vazio && <Licao t={t} aoMudar={definirT} />}
      {!vazio && (
        <section aria-label="No total" style={{ paddingBottom: 'var(--mem-item-pad-y)' }}>
          {t.geral.map((m) => <Modelo key={m.chave} m={m} sabe={sabe} />)}
          <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 4 }}>
            {t.precos ? 'O preço é o de tabela, pagando por uso: na cota grátis e na assinatura você não paga por tarefa.' : 'A tabela de preços ainda não chegou: o custo aparece quando ela vier.'}
            {(t.feitas?.falharam ?? 0) > 0 && ` Na última medida, ${t.feitas!.falharam} não saíram por falha do serviço e não contam.`}
          </p>
        </section>
      )}
      {t.trabalho.length > 0 && (
        <section aria-label="No trabalho de verdade" style={{ paddingBottom: 'var(--mem-item-pad-y)' }}>
          <h3 className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)', fontWeight: 500 }}>No trabalho de verdade</h3>
          {t.trabalho.map((l) => (
            <div key={l.quem} className="flex flex-wrap items-baseline justify-between border-t border-divider" style={{ gap: '2px 12px', padding: '8px 0' }}>
              <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{l.nome}</span>
              <span className="text-text-secondary" style={MIUDO}>{boletim(l)}</span>
            </div>
          ))}
          <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 4 }}>Sai das entregas que você aceitou, devolveu ou recusou em Projetos.</p>
        </section>
      )}
      {t.tipos.map((x) => (
        <div key={x.id}>
          <LinhaColuna aoClicar={() => definirAberto((a) => (a === x.id ? null : x.id))} rotulo={x.nome}>
            <div className="text-text-primary truncate" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>{x.nome}</div>
            <div className="text-text-secondary" style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}>
              {x.veredito.tipo === 'cedo' ? x.modelos.map((m) => `${m.nome} ${m.certas}/${m.n}`).join(' · ') : conclusao(x.veredito, x.modelos, t.minimo)}
            </div>
          </LinhaColuna>
          {aberto === x.id && (
            <div style={{ paddingBlock: 'var(--mem-item-pad-y)' }}>
              <p className="text-text-secondary" style={{ ...MIUDO, marginBottom: 8 }}>{x.mede} No Solis: {x.serve}.</p>
              {x.modelos.map((m) => <Modelo key={m.chave} m={m} sabe={sabe} />)}
              {x.erros.length > 0 && (
                <div style={{ ...MIUDO, marginTop: 8 }}>
                  <div className="text-text-secondary">Os últimos erros</div>
                  <ul className="list-disc text-text-primary" style={{ paddingLeft: 18 }}>
                    {x.erros.map((e, i) => <li key={i} style={{ marginTop: 4, overflowWrap: 'anywhere' }}>{e.nome}: {e.porque}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      ))}
    </>
  );
}
