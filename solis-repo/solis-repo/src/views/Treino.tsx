import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { Botao } from '../components/Controles';
import { GraficoLinha } from '../components/GraficoLinha';
import { Icone } from '../components/icons';
import { EstadoVazio } from '../components/Tela';
import { Abas, BotaoBorda, SecaoColuna, TelaColuna } from '../components/TelaNova';
import { rotuloPrazo } from '../datas';
import {
  COMO_LIGAR, anotarComida, anotarPeso, anotarTreino, apagarDoTreino, guardarFicha, guardarMetasTreino, lerTreino,
  type ExercicioDaFicha, type Ficha, type MetasTreino, type PainelTreino, type SerieFeita,
} from '../servidor';

/** Treino — a tela do Ed (backend/solis/treino.py).
 *
 *  O uso que manda é no celular, na academia: abrir a ficha, ver a carga da última vez,
 *  marcar série por série e guardar. O treino em andamento fica no aparelho até ser
 *  guardado, porque a tela do celular apaga no meio.
 *
 *  PROVISÓRIO — desenho próprio (28/12/2026), na moldura das Finanças: números em fileira,
 *  um matiz só nos gráficos, sem vermelho pra calorias ou peso (é medida, não erro). */

const MIUDO: CSSProperties = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 };
const CAMPO = 'bg-transparent outline-none text-text-primary placeholder:text-text-placeholder border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';
const CAIXA: CSSProperties = { height: 'var(--mac-botao-h)', borderRadius: 'var(--mac-campo-raio)', padding: '0 var(--mac-campo-px)', fontSize: 'var(--mac-botao-texto)' };
const ANDAMENTO = 'solis:treino-em-andamento';

const num = (v: number, casas = 1) => v.toLocaleString('pt-BR', { maximumFractionDigits: casas });
const kg = (v: number) => `${num(v)} kg`;

/** [3x10 com 40 kg, 1x8 com 45 kg] */
function emTexto(series: SerieFeita[]): string {
  const g: { n: number; s: SerieFeita }[] = [];
  for (const s of series) {
    const u = g[g.length - 1];
    if (u && u.s.reps === s.reps && u.s.kg === s.kg) u.n += 1;
    else g.push({ n: 1, s });
  }
  return g.map(({ n, s }) => `${n}x${s.reps}${s.kg ? ` com ${kg(s.kg)}` : ''}`).join(', ');
}

/** A linha da ficha, como ele escreveria: é o que o editor mostra e o servidor lê. */
const linhaDaFicha = (e: ExercicioDaFicha) =>
  [e.nome, e.series ? `${e.series}x${e.reps}` : '', e.kg ? `${num(e.kg, 2)}kg` : '', e.descanso ? `${e.descanso}s` : '', e.obs].filter(Boolean).join(' ');

type Mudar = (acao: Promise<PainelTreino | { erro: string }>) => Promise<boolean>;

function Bloco({ titulo, acao, children }: { titulo: string; acao?: ReactNode; children: ReactNode }) {
  return (
    <section style={{ marginTop: 'calc(var(--fin-bloco-gap) - var(--vn-tela-secao-top))' }}>
      <div className="flex items-end justify-between" style={{ gap: 16 }}>
        <SecaoColuna>{titulo}</SecaoColuna>
        {acao}
      </div>
      <div style={{ marginTop: 8 }}>{children}</div>
    </section>
  );
}

function Total({ rotulo, valor, detalhe }: { rotulo: string; valor: string; detalhe?: string }) {
  return (
    <div className="min-w-0">
      <p className="text-text-secondary" style={{ fontSize: 'var(--fin-total-rotulo)' }}>{rotulo}</p>
      <p className="text-text-primary font-semibold whitespace-nowrap" style={{ fontSize: 'var(--fin-total-valor)', lineHeight: 1.15, marginTop: 'var(--fin-total-gap)' }}>{valor}</p>
      {detalhe && <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 4 }}>{detalhe}</p>}
    </div>
  );
}

const Totais = ({ children }: { children: ReactNode }) => (
  <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(var(--fin-total-min), 1fr))', columnGap: 24, rowGap: 16 }}>{children}</div>
);

function Linha({ titulo, detalhe, direita, aoApagar }: { titulo: ReactNode; detalhe?: ReactNode; direita?: ReactNode; aoApagar?: () => void }) {
  return (
    <li className="group flex items-start justify-between border-b border-divider last:border-b-0" style={{ padding: '10px 0', gap: 12 }}>
      <div className="min-w-0">
        <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>{titulo}</p>
        {detalhe && <p className="text-text-secondary" style={MIUDO}>{detalhe}</p>}
      </div>
      <div className="flex items-center shrink-0 text-text-secondary" style={{ ...MIUDO, gap: 10, fontVariantNumeric: 'tabular-nums' }}>
        {direita}
        {aoApagar && (
          <button type="button" onClick={aoApagar} aria-label="Apagar" title="Apagar" className="hover:text-text-primary opacity-60 hover:opacity-100">
            <Icone nome="lixeira" tamanho={16} />
          </button>
        )}
      </div>
    </li>
  );
}

/** Os treinos por semana, com a meta marcada. Barras: a base é o zero. */
function Semanas({ p }: { p: PainelTreino }) {
  const topo = Math.max(p.metas.treinos ?? 0, ...p.semanas.map((s) => s.treinos), 3);
  const curto = (d: string) => `${d.slice(8)}/${d.slice(5, 7)}`;
  return (
    <div>
      <div className="relative flex items-end" style={{ height: 96, gap: 6, marginTop: 14 }} role="img" aria-label={`Dias de treino por semana, da mais antiga pra esta: ${p.semanas.map((s) => s.treinos).join(', ')}`}>
        {p.metas.treinos && (
          <div className="absolute inset-x-0" style={{ bottom: `${(100 * p.metas.treinos) / topo}%`, borderTop: '1px dashed var(--text-secondary)', opacity: 0.6 }} />
        )}
        {p.semanas.map((s, i) => (
          <div key={s.de} className="flex-1 h-full flex items-end" title={`Semana de ${curto(s.de)}: ${s.treinos} ${s.treinos === 1 ? 'dia' : 'dias'}`}>
            <div
              className="w-full"
              style={{
                height: s.treinos ? `${(100 * s.treinos) / topo}%` : 2, maxWidth: 28, marginInline: 'auto', borderRadius: '4px 4px 0 0',
                background: i === p.semanas.length - 1 ? 'var(--accent)' : 'color-mix(in srgb, var(--text-secondary) 45%, var(--canvas))',
              }}
            />
          </div>
        ))}
      </div>
      <div className="flex justify-between text-text-secondary" style={{ ...MIUDO, marginTop: 4 }}>
        <span>{curto(p.semanas[0].de)}</span>
        <span>esta semana</span>
      </div>
      {p.metas.treinos && <p className="text-text-secondary" style={MIUDO}>Tracejado: a meta, {p.metas.treinos} por semana.</p>}
    </div>
  );
}

// — O treino em andamento ———————————————————————————————————————————————————————————
type Serie = { reps: string; kg: string; feita: boolean };
type Andamento = { ficha: string; exercicios: { nome: string; alvo: string; antes: string; series: Serie[]; obs: string }[] };

function comecar(f: Ficha): Andamento {
  return {
    ficha: f.nome,
    exercicios: f.exercicios.map((e) => {
      const alvo = (e.reps ?? '').split('/');
      const antes = e.ultimo?.series ?? [];
      return {
        nome: e.nome,
        alvo: [e.series ? `${e.series}x${e.reps}` : '', e.descanso ? `descanso ${e.descanso}s` : '', e.obs].filter(Boolean).join(' · '),
        antes: antes.length ? `Da última vez: ${emTexto(antes)}` : '',
        obs: e.series ? '' : e.obs,
        // A carga começa na da última vez; as repetições, no alvo.
        series: Array.from({ length: e.series ?? 0 }, (_, i) => {
          const a = antes[Math.min(i, antes.length - 1)];
          const carga = a?.kg ?? e.kg;
          return { reps: String(parseInt(alvo[i] ?? alvo[0], 10) || ''), kg: carga ? num(carga, 2) : '', feita: false };
        }),
      };
    }),
  };
}

function lerAndamento(): Andamento | null {
  try {
    return JSON.parse(localStorage.getItem(ANDAMENTO) ?? 'null') as Andamento | null;
  } catch {
    return null;
  }
}

function Treinando({ inicial, mudar, aoSair }: { inicial: Andamento; mudar: Mudar; aoSair: () => void }) {
  const [t, definirT] = useState(inicial);
  const [salvando, definirSalvando] = useState(false);
  useEffect(() => localStorage.setItem(ANDAMENTO, JSON.stringify(t)), [t]);
  const troca = (e: number, s: number, c: Partial<Serie>) =>
    definirT((a) => ({ ...a, exercicios: a.exercicios.map((x, i) => (i !== e ? x : { ...x, series: x.series.map((y, j) => (j !== s ? y : { ...y, ...c })) })) }));
  const feitas = t.exercicios.reduce((n, e) => n + e.series.filter((s) => s.feita).length, 0);
  const total = t.exercicios.reduce((n, e) => n + e.series.length, 0);
  const sair = () => {
    localStorage.removeItem(ANDAMENTO);
    aoSair();
  };
  const guardar = async () => {
    definirSalvando(true);
    const ok = await mudar(anotarTreino({
      ficha: t.ficha, dia: '',
      // Só o que ele marcou: série não feita não vira número.
      exercicios: t.exercicios.map((e) => ({ nome: e.nome, obs: e.obs, series: e.series.filter((s) => s.feita).map(({ reps, kg: k }) => ({ reps, kg: k })) }))
        .filter((e) => e.series.length || e.obs),
    }));
    definirSalvando(false);
    if (ok) sair();
  };
  return (
    <div>
      {t.exercicios.map((e, i) => (
        <section key={i} className="border-b border-divider" style={{ paddingBlock: 14 }}>
          <h3 className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)' }}>{e.nome}</h3>
          <p className="text-text-secondary" style={MIUDO}>{[e.alvo, e.antes].filter(Boolean).join('. ')}</p>
          {e.series.map((s, j) => (
            <div key={j} className="flex items-center" style={{ gap: 8, marginTop: 8 }}>
              <span className="text-text-secondary shrink-0" style={{ ...MIUDO, width: 18 }}>{j + 1}</span>
              <input inputMode="decimal" aria-label={`${e.nome}, série ${j + 1}: carga`} value={s.kg} placeholder="kg" onChange={(x) => troca(i, j, { kg: x.target.value })} className={CAMPO} style={{ ...CAIXA, width: 76 }} />
              <span className="text-text-secondary" style={MIUDO}>kg ×</span>
              <input inputMode="numeric" aria-label={`${e.nome}, série ${j + 1}: repetições`} value={s.reps} placeholder="reps" onChange={(x) => troca(i, j, { reps: x.target.value })} className={CAMPO} style={{ ...CAIXA, width: 64 }} />
              <button
                type="button" aria-pressed={s.feita} aria-label={`${e.nome}, série ${j + 1} feita`} onClick={() => troca(i, j, { feita: !s.feita })}
                className={`flex items-center justify-center border ${s.feita ? 'bg-accent text-[var(--canvas)] border-transparent' : 'text-text-secondary border-[var(--vn-caixa-borda)]'}`}
                style={{ width: 40, height: 'var(--mac-botao-h)', borderRadius: 'var(--mac-campo-raio)' }}
              >
                <Icone nome="feito" tamanho={18} />
              </button>
            </div>
          ))}
        </section>
      ))}
      <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', paddingBlock: 18 }}>
        <Botao tipo="destaque" disabled={salvando || (!feitas && total > 0)} onClick={() => void guardar()}>{salvando ? 'Guardando…' : 'Guardar treino'}</Botao>
        <Botao onClick={sair}>Descartar</Botao>
        <span className="text-text-secondary" style={MIUDO}>{feitas} de {total} séries feitas</span>
      </div>
    </div>
  );
}

function EditorFicha({ ficha, mudar, aoSair }: { ficha: Ficha | null; mudar: Mudar; aoSair: () => void }) {
  const [nome, definirNome] = useState(ficha?.nome ?? '');
  const [foco, definirFoco] = useState(ficha?.foco ?? '');
  const [linhas, definirLinhas] = useState(ficha?.exercicios.map(linhaDaFicha).join('\n') ?? '');
  const salvar = async () => {
    if (await mudar(guardarFicha({ nome, foco, exercicios: linhas }))) aoSair();
  };
  return (
    <div style={{ paddingBlock: 12 }}>
      <div className="flex flex-wrap" style={{ gap: 8 }}>
        <input autoFocus={!ficha} value={nome} readOnly={!!ficha} onChange={(e) => definirNome(e.target.value)} placeholder="Treino A" aria-label="Nome da ficha" className={CAMPO} style={{ ...CAIXA, width: 150 }} />
        <input value={foco} onChange={(e) => definirFoco(e.target.value)} placeholder="Peito e tríceps" aria-label="Foco" className={`flex-1 min-w-0 ${CAMPO}`} style={CAIXA} />
      </div>
      <textarea
        value={linhas} onChange={(e) => definirLinhas(e.target.value)} aria-label="Exercícios, um por linha" rows={Math.max(5, linhas.split('\n').length + 1)}
        placeholder={'Um exercício por linha:\nsupino reto 4x8-12 40kg 90s\ncrucifixo 3x12 60s\ncorrida 20 min'}
        className={`block w-full resize-none ${CAMPO}`} style={{ ...CAIXA, height: 'auto', padding: 'var(--mac-campo-py) var(--mac-campo-px)', lineHeight: 1.6, marginTop: 8 }}
      />
      <div className="flex" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        <Botao tipo="destaque" disabled={!nome.trim() || !linhas.trim()} onClick={() => void salvar()}>Guardar ficha</Botao>
        <Botao onClick={aoSair}>Cancelar</Botao>
      </div>
    </div>
  );
}

function AbaTreino({ p, mudar }: { p: PainelTreino; mudar: Mudar }) {
  const [editando, definirEditando] = useState<number | 'nova' | null>(null);
  const [andamento, definirAndamento] = useState<Andamento | null>(lerAndamento);
  const [aberta, definirAberta] = useState<number | null>(null);
  const [exercicio, definirExercicio] = useState('');
  if (andamento) {
    return (
      <Bloco titulo={andamento.ficha}>
        <Treinando inicial={andamento} mudar={mudar} aoSair={() => definirAndamento(null)} />
      </Bloco>
    );
  }
  const carga = p.cargas.find((c) => c.nome === exercicio) ?? p.cargas[0];
  return (
    <>
      <Bloco titulo="Fichas" acao={editando === null && <BotaoBorda onClick={() => definirEditando('nova')}><Icone nome="adicionar" tamanho={18} className="text-accent" tracoFixo="2" />Nova ficha</BotaoBorda>}>
        {editando === 'nova' && <EditorFicha ficha={null} mudar={mudar} aoSair={() => definirEditando(null)} />}
        {!p.fichas.length && editando === null && (
          <p className="text-text-secondary" style={MIUDO}>Nenhuma ainda. Escreva uma aqui, ou peça: "Ed, monta um treino de 4 dias pra mim".</p>
        )}
        <ul>
          {p.fichas.map((f) => editando === f.id ? (
            <li key={f.id}><EditorFicha ficha={f} mudar={mudar} aoSair={() => definirEditando(null)} /></li>
          ) : (
            <li key={f.id} className="border-b border-divider last:border-b-0" style={{ padding: '12px 0' }}>
              <div className="flex items-center justify-between flex-wrap" style={{ gap: 12 }}>
                <button type="button" className="text-left min-w-0" aria-expanded={aberta === f.id} onClick={() => definirAberta((a) => (a === f.id ? null : f.id))}>
                  <span className="block text-text-primary" style={{ fontSize: 'var(--mem-item-texto)' }}>{f.nome}</span>
                  <span className="block text-text-secondary" style={MIUDO}>{[f.foco, `${f.exercicios.length} exercícios`].filter(Boolean).join(' · ')}</span>
                </button>
                <Botao tipo="destaque" onClick={() => definirAndamento(comecar(f))}>Treinar agora</Botao>
              </div>
              {aberta === f.id && (
                <div style={{ marginTop: 8 }}>
                  {f.exercicios.map((e, i) => <p key={i} className="text-text-primary" style={MIUDO}>{linhaDaFicha(e)}</p>)}
                  <div className="flex" style={{ gap: 'var(--mac-botao-gap)', marginTop: 8 }}>
                    <Botao onClick={() => definirEditando(f.id)}>Editar</Botao>
                    <Botao onClick={() => void mudar(apagarDoTreino(f.id))}>Apagar</Botao>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      </Bloco>
      {p.treinos.length > 0 && <Bloco titulo="Dias de treino por semana"><Semanas p={p} /></Bloco>}
      {carga && (
        <Bloco
          titulo={p.cargas.length > 1 ? 'Carga por exercício' : `Carga: ${carga.nome}`}
          acao={p.cargas.length > 1 && (
            <select value={carga.nome} onChange={(e) => definirExercicio(e.target.value)} aria-label="Exercício" className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={{ ...CAIXA, maxWidth: 220 }}>
              {p.cargas.map((c) => <option key={c.nome}>{c.nome}</option>)}
            </select>
          )}
        >
          {carga.pontos.length > 1 ? (
            <GraficoLinha rotulo={`Maior carga em ${carga.nome}`} formatar={kg} pontos={carga.pontos.map((c) => ({ dia: c.dia, valor: c.kg, dica: `× ${c.reps}` }))} />
          ) : (
            <p className="text-text-secondary" style={MIUDO}>{carga.nome}: {kg(carga.pontos[0].kg)} × {carga.pontos[0].reps}. Com o próximo treino dá pra ver a evolução.</p>
          )}
        </Bloco>
      )}
      {p.treinos.length > 0 && (
        <Bloco titulo="Últimos treinos">
          <ul>
            {p.treinos.map((t) => (
              <Linha
                key={t.id} titulo={t.ficha || t.exercicios.map((e) => e.nome).join(', ') || t.obs}
                detalhe={t.exercicios.map((e) => `${e.nome} ${emTexto(e.series) || e.obs}`).join('; ')}
                direita={rotuloPrazo(t.dia, null, p.hoje)} aoApagar={() => void mudar(apagarDoTreino(t.id))}
              />
            ))}
          </ul>
        </Bloco>
      )}
    </>
  );
}

function AbaPeso({ p, mudar }: { p: PainelTreino; mudar: Mudar }) {
  const [valor, definirValor] = useState('');
  const [dia, definirDia] = useState(p.hoje);
  const ultimo = p.pesos[p.pesos.length - 1];
  const r = p.ritmo;
  const salvar = async () => {
    if (valor.trim() && (await mudar(anotarPeso(valor, dia)))) definirValor('');
  };
  return (
    <>
      <form
        className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 20 }}
        onSubmit={(e) => {
          e.preventDefault();
          void salvar();
        }}
      >
        <input value={valor} onChange={(e) => definirValor(e.target.value)} inputMode="decimal" placeholder="82,3" aria-label="Peso em quilos" className={CAMPO} style={{ ...CAIXA, width: 90 }} />
        <span className="text-text-secondary" style={MIUDO}>kg</span>
        <input type="date" value={dia} max={p.hoje} onChange={(e) => definirDia(e.target.value)} aria-label="Dia" className={`solis-data text-text-secondary ${CAMPO}`} style={{ ...CAIXA, width: 'var(--tf-data-l)' }} />
        <Botao tipo="destaque" type="submit" disabled={!valor.trim()}>Anotar</Botao>
      </form>
      {!ultimo ? (
        <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 16 }}>Nenhuma pesagem ainda. Dá pra só dizer: "pesei 82,3".</p>
      ) : (
        <>
          <div style={{ marginTop: 24 }}>
            <Totais>
              <Total rotulo="Última pesagem" valor={kg(ultimo.kg)} detalhe={rotuloPrazo(ultimo.dia, null, p.hoje)} />
              <Total rotulo="Média de 7 dias" valor={kg(ultimo.media)} detalhe={p.metas.peso ? `${kg(Math.abs(Math.round((ultimo.media - p.metas.peso) * 10) / 10))} até a meta` : undefined} />
              <Total
                rotulo="Ritmo" valor={r === null ? 'sem dados' : Math.abs(r) < 0.1 ? 'estável' : `${r > 0 ? '+' : '−'}${num(Math.abs(r), 2)} kg`}
                detalhe={r === null ? 'precisa de 4 pesagens em 10 dias' : 'por semana, nas últimas 4'}
              />
            </Totais>
          </div>
          {p.pesos.length > 1 && (
            <div style={{ marginTop: 24 }}>
              <GraficoLinha rotulo="Peso" formatar={kg} meta={p.metas.peso} pontos={p.pesos.map((x) => ({ dia: x.dia, valor: x.kg, media: x.media }))} />
              <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 6 }}>
                Linha: a média de 7 dias. Pontos: cada pesagem. O peso oscila 1 a 2 kg por água e comida; olhe a linha.
              </p>
            </div>
          )}
          <Bloco titulo="Pesagens">
            <ul>{[...p.pesos].reverse().slice(0, 30).map((x) => <Linha key={x.id} titulo={kg(x.kg)} direita={rotuloPrazo(x.dia, null, p.hoje)} aoApagar={() => void mudar(apagarDoTreino(x.id))} />)}</ul>
          </Bloco>
        </>
      )}
    </>
  );
}

function AbaComida({ p, mudar }: { p: PainelTreino; mudar: Mudar }) {
  const [oQue, definirOQue] = useState('');
  const [kcal, definirKcal] = useState('');
  const [proteina, definirProteina] = useState('');
  const [salvando, definirSalvando] = useState(false);
  const { total, media } = p.comida;
  const de = (v: number, meta: number | null, un: string) => `${num(v, 0)}${meta ? ` de ${num(meta, 0)}` : ''}${un}`;
  const salvar = async () => {
    definirSalvando(true);
    const ok = await mudar(anotarComida({ o_que: oQue, kcal, proteina }));
    definirSalvando(false);
    if (ok) {
      definirOQue('');
      definirKcal('');
      definirProteina('');
    }
  };
  return (
    <>
      <form
        className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 20 }}
        onSubmit={(e) => {
          e.preventDefault();
          if (oQue.trim() && !salvando) void salvar();
        }}
      >
        <input value={oQue} onChange={(e) => definirOQue(e.target.value)} placeholder="2 ovos, pão e café com leite" aria-label="O que comeu" className={CAMPO} style={{ ...CAIXA, flex: '1 1 240px', minWidth: 0 }} />
        <input value={kcal} onChange={(e) => definirKcal(e.target.value)} inputMode="numeric" placeholder="kcal" aria-label="Calorias, se souber" className={CAMPO} style={{ ...CAIXA, width: 76 }} />
        <input value={proteina} onChange={(e) => definirProteina(e.target.value)} inputMode="numeric" placeholder="prot. g" aria-label="Proteína em gramas, se souber" className={CAMPO} style={{ ...CAIXA, width: 84 }} />
        <Botao tipo="destaque" type="submit" disabled={!oQue.trim() || salvando}>{salvando ? 'Estimando…' : 'Anotar'}</Botao>
      </form>
      <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 8 }}>Sem os números, uma IA online estima. É um chute pra ver a tendência, não uma conta exata.</p>
      <div style={{ marginTop: 24 }}>
        <Totais>
          <Total rotulo="Calorias hoje" valor={de(total.kcal, p.metas.kcal, '')} detalhe={total.sem_numero ? `${total.sem_numero} sem número` : undefined} />
          <Total rotulo="Proteína hoje" valor={de(total.proteina, p.metas.proteina, ' g')} />
          {media && <Total rotulo="Média por dia" valor={num(media.kcal, 0)} detalhe={`kcal e ${num(media.proteina, 0)} g, em ${media.dias} ${media.dias === 1 ? 'dia' : 'dias'} da última semana`} />}
        </Totais>
      </div>
      {p.comida.hoje.length > 0 && (
        <Bloco titulo="Hoje">
          <ul>
            {p.comida.hoje.map((c) => (
              <Linha
                key={c.id} titulo={c.o_que} direita={c.kcal === null ? 'sem número' : `${c.estimado ? '~' : ''}${num(c.kcal, 0)} kcal${c.proteina !== null ? ` · ${c.proteina} g` : ''}`}
                aoApagar={() => void mudar(apagarDoTreino(c.id))}
              />
            ))}
          </ul>
        </Bloco>
      )}
    </>
  );
}

const CAMPOS_META: { id: keyof MetasTreino; nome: string; un: string }[] = [
  { id: 'treinos', nome: 'Treinos por semana', un: 'dias' },
  { id: 'peso', nome: 'Peso', un: 'kg' },
  { id: 'kcal', nome: 'Calorias por dia', un: 'kcal' },
  { id: 'proteina', nome: 'Proteína por dia', un: 'g' },
];

function AbaMetas({ p, mudar }: { p: PainelTreino; mudar: Mudar }) {
  const [v, definirV] = useState(() => Object.fromEntries(CAMPOS_META.map((c) => [c.id, p.metas[c.id] ? num(p.metas[c.id]!).replace('.', '') : ''])) as Record<keyof MetasTreino, string>);
  const [salvo, definirSalvo] = useState(false);
  const mexeu = useRef(false);
  const guardar = () => {
    mexeu.current = false;
    void mudar(guardarMetasTreino(v)).then(definirSalvo);
  };
  return (
    <form
      style={{ marginTop: 20 }}
      // Sair do campo guarda: quem trocava de aba sem clicar em "Guardar metas" perdia o que digitou, sem aviso.
      onBlur={() => mexeu.current && guardar()}
      onSubmit={(e) => {
        e.preventDefault();
        guardar();
      }}
    >
      {CAMPOS_META.map((c) => (
        <label key={c.id} className="flex items-center justify-between border-b border-divider" style={{ padding: '12px 0', gap: 12 }}>
          <span className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)' }}>{c.nome}</span>
          <span className="flex items-center text-text-secondary" style={{ ...MIUDO, gap: 8 }}>
            <input
              value={v[c.id]} inputMode="decimal" placeholder="sem meta" className={`text-right ${CAMPO}`} style={{ ...CAIXA, width: 110 }}
              onChange={(e) => {
                mexeu.current = true;
                definirSalvo(false);
                definirV((x) => ({ ...x, [c.id]: e.target.value }));
              }}
            />
            <span style={{ width: 32 }}>{c.un}</span>
          </span>
        </label>
      ))}
      <div className="flex items-center" style={{ gap: 12, marginTop: 16 }}>
        <Botao tipo="destaque" type="submit">Guardar metas</Botao>
        {salvo && <span className="text-text-secondary" style={MIUDO}>Guardado.</span>}
      </div>
    </form>
  );
}

const ABAS = [{ id: 'treino', nome: 'Treino' }, { id: 'peso', nome: 'Peso' }, { id: 'comida', nome: 'Alimentação' }, { id: 'metas', nome: 'Metas' }] as const;

export function Treino() {
  const [p, definirP] = useState<PainelTreino | null | undefined>(undefined);
  const [aba, definirAba] = useState<(typeof ABAS)[number]['id']>('treino');
  const [erro, definirErro] = useState<string | null>(null);
  const vivo = useRef(true);
  useEffect(() => {
    vivo.current = true;
    void lerTreino().then((r) => vivo.current && definirP('erro' in r ? null : r));
    return () => {
      vivo.current = false;
    };
  }, []);
  const mudar: Mudar = async (acao) => {
    const r = await acao;
    if ('erro' in r) {
      definirErro(r.erro);
      return false;
    }
    definirErro(null);
    definirP(r);
    return true;
  };
  const semana = p?.semanas[p.semanas.length - 1].treinos ?? 0;
  return (
    <TelaColuna
      titulo="Treino"
      subtitulo={p ? `${semana}${p.metas.treinos ? ` de ${p.metas.treinos}` : ''} ${semana === 1 && !p.metas.treinos ? 'dia de treino' : 'dias de treino'} nesta semana` : ''}
      topo={p && <Abas abas={ABAS} ativa={aba} rotulo="Partes do treino" aoTrocar={(a) => { definirErro(null); definirAba(a); }} />}
      estado={p === null ? <EstadoVazio icone="treino" titulo="Servidor do Solis desligado" corpo={'Sem ele, o treino não aparece.\n' + COMO_LIGAR} /> : undefined}
    >
      {p && (
        <div style={{ paddingBottom: 48 }}>
          {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}
          {aba === 'treino' && <AbaTreino p={p} mudar={mudar} />}
          {aba === 'peso' && <AbaPeso p={p} mudar={mudar} />}
          {aba === 'comida' && <AbaComida p={p} mudar={mudar} />}
          {aba === 'metas' && <AbaMetas p={p} mudar={mudar} />}
        </div>
      )}
    </TelaColuna>
  );
}
