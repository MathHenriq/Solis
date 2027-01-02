import { useCallback, useEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type ReactNode } from 'react';
import { Botao } from '../components/Controles';
import { Icone } from '../components/icons';
import { EstadoVazio } from '../components/Tela';
import { Abas, BotaoBorda, GrupoColuna, LinhaColuna, TelaColuna } from '../components/TelaNova';
import {
  COMO_LIGAR,
  EQUIPES,
  adicionarDocumento,
  apagarAgente,
  listarAgentes,
  listarCerebros,
  naoVoltar,
  pararResposta,
  pedirAoAgente,
  salvarAgente, tirarLicaoDoAgente,
  vezesDoAgente,
  type Agente,
  type CamposAgente,
  type Cerebro,
  type Equipe,
  type EstadoAgente,
  type Vez,
} from '../servidor';
import { boletim, tokens } from './CartaoConsumo';
import { quando } from './CartaoAgendadas';
import { LinhaDoTempo } from './LinhaDoTempo';
import { Lugares } from './Lugares';
import { Mesa } from './Mesa';
import { Provas } from './Provas';

/** Agentes — a equipe dele (docs/AGENTES.md, backend/solis/agentes.py).
 *
 *  Cada linha é um agente: o nome e o cargo juntos (decisão dele, 17/11/2026) e o
 *  que está fazendo agora, que é sempre o estado de verdade do servidor. Abrir uma
 *  linha mostra onde pedir algo, as instruções e tudo o que ele já fez; cada vez
 *  abre a conversa inteira. Criar também dá pela conversa ("cria um agente que…").
 *
 *  PROVISÓRIO — desenho próprio, na moldura do visual novo, com as medidas da
 *  Memória e dos campos da Agenda; sem prints pra aprovação (29/11/2026). */

const ESTADO: Record<EstadoAgente, string> = {
  parado: 'Ainda não trabalhou',
  trabalhando: 'Trabalhando agora',
  esperando: 'Esperando a sua aprovação',
  volta: 'Parou no meio, e volta sozinho',
  feito: 'Terminou',
  falhou: 'Não conseguiu terminar',
  parou: 'Foi parado',
  interrompida: 'Interrompido no meio',
};
const VIVO: EstadoAgente[] = ['trabalhando', 'esperando'];
const VAZIO: CamposAgente = { nome: '', cargo: '', instrucoes: '', cerebro: null, equipe: 'solis', so_olha: false };
const DONOS = Object.keys(EQUIPES) as Equipe[];
const ARTIGO: Record<Equipe, string> = { solis: 'do', eva: 'da', ed: 'do', assessor: 'do' };

const CAMPO =
  'bg-transparent outline-none text-text-primary placeholder:text-text-placeholder border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';
const TEXTO: CSSProperties = {
  fontSize: 'var(--cfg-rotulo)',
  lineHeight: 1.5,
  borderRadius: 'var(--mac-campo-raio)',
  padding: 'var(--mac-campo-py) var(--mac-campo-px)',
};
const CAIXA: CSSProperties = {
  height: 'var(--mac-botao-h)',
  borderRadius: 'var(--mac-campo-raio)',
  padding: '0 var(--mac-campo-px)',
  fontSize: 'var(--mac-botao-texto)',
};
const MIUDO: CSSProperties = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 };

const ctrlEnter = (fazer: () => void) => (e: KeyboardEvent) => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    fazer();
  }
};

/** O agora de um agente, em uma linha: "Terminou ontem às 9:00 · comparar…". */
function resumoDe(a: Agente): string {
  if (!a.ultima) return ESTADO.parado;
  const pedido = a.ultima.pedido ? ` · ${a.ultima.pedido}` : '';
  return VIVO.includes(a.estado) ? `${ESTADO[a.estado]}${pedido}` : `${ESTADO[a.estado]} ${quando(a.ultima.inicio)}${pedido}`;
}

function Formulario({ inicial, aoSalvar, aoCancelar }: {
  inicial?: Agente;
  aoSalvar: (a: Agente) => void;
  aoCancelar: () => void;
}) {
  const [c, definir] = useState<CamposAgente>(inicial ?? VAZIO);
  const [cerebros, definirCerebros] = useState<Pick<Cerebro, 'nome' | 'rotulo'>[]>([]);
  const [erro, definirErro] = useState<string | null>(null);
  const [salvando, definirSalvando] = useState(false);
  useEffect(() => {
    void listarCerebros().then((l) => l && definirCerebros(l));
  }, []);
  const mudar = (parte: Partial<CamposAgente>) => definir((x) => ({ ...x, ...parte }));
  const pronto = Boolean(c.nome.trim() && c.instrucoes.trim()) && !salvando;
  const salvar = async () => {
    if (!pronto) return;
    definirSalvando(true);
    const r = await salvarAgente({ nome: c.nome, cargo: c.cargo, instrucoes: c.instrucoes, cerebro: c.cerebro, equipe: c.equipe, so_olha: c.so_olha }, inicial?.id);
    definirSalvando(false);
    if ('erro' in r) definirErro(r.erro);
    else aoSalvar(r);
  };
  return (
    <div className="flex flex-col" style={{ gap: 'var(--agd-campo-gap)' }} onKeyDown={ctrlEnter(() => void salvar())}>
      <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
        <input
          autoFocus value={c.nome} maxLength={40} onChange={(e) => mudar({ nome: e.target.value })}
          placeholder="Nome" aria-label="Nome" className={`flex-1 min-w-[140px] ${CAMPO}`} style={TEXTO}
        />
        <input
          value={c.cargo} maxLength={60} onChange={(e) => mudar({ cargo: e.target.value })}
          placeholder="Cargo — ex.: Pesquisador" aria-label="Cargo" className={`flex-1 min-w-[140px] ${CAMPO}`} style={TEXTO}
        />
      </div>
      <textarea
        value={c.instrucoes} maxLength={6000} rows={6} onChange={(e) => mudar({ instrucoes: e.target.value })}
        placeholder="O que ele faz, como faz, o que entrega e o que não deve fazer" aria-label="Instruções"
        className={`w-full resize-y ${CAMPO}`} style={TEXTO}
      />
      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
        <select
          value={c.cerebro ?? ''} onChange={(e) => mudar({ cerebro: e.target.value || null })} aria-label="Cérebro preferido"
          className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={CAIXA}
        >
          <option value="">Qualquer cérebro, na sua ordem</option>
          {cerebros.map((x) => <option key={x.nome} value={x.nome}>{`Primeiro: ${x.rotulo}`}</option>)}
        </select>
        {!inicial?.chefe && (
          <select
            value={c.equipe} onChange={(e) => mudar({ equipe: e.target.value as Equipe })} aria-label="A quem ele responde"
            className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={CAIXA}
          >
            {DONOS.map((d) => <option key={d} value={d}>{`Equipe ${ARTIGO[d]} ${EQUIPES[d]}`}</option>)}
          </select>
        )}
        <select
          value={c.so_olha ? 'olha' : 'age'} onChange={(e) => mudar({ so_olha: e.target.value === 'olha' })} aria-label="O que ele pode"
          className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={CAIXA}
        >
          <option value="age">Pode agir, com os cartões de sempre</option>
          <option value="olha">Só olha: lê e pesquisa, sem mudar nada</option>
        </select>
        <Botao tipo="destaque" onClick={() => void salvar()} disabled={!pronto}>
          {salvando ? 'Salvando…' : inicial ? 'Salvar' : 'Criar agente'}
        </Botao>
        <Botao onClick={aoCancelar}>Cancelar</Botao>
      </div>
      {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}
    </div>
  );
}

function Acao({ children, onClick, perigo }: { children: ReactNode; onClick: () => void; perigo?: boolean }) {
  return (
    <button
      type="button" onClick={onClick} style={MIUDO}
      className={`${perigo ? 'text-[var(--erro)]' : 'text-text-secondary hover:text-text-primary'} hover:underline`}
    >
      {children}
    </button>
  );
}

function Aberto({ a, aoMudar, aoEditar, aoAbrirConversa }: {
  a: Agente;
  aoMudar: () => void;
  aoEditar: () => void;
  aoAbrirConversa: (id: number) => void;
}) {
  const [pedido, definirPedido] = useState('');
  const [vezes, definirVezes] = useState<Vez[] | null>(null);
  const [apagando, definirApagando] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);
  const [lendo, definirLendo] = useState(false);
  const arquivo = useRef<HTMLInputElement>(null);
  const agora = `${a.ultima?.id}-${a.estado}`;
  useEffect(() => {
    let vivo = true;
    void vezesDoAgente(a.id).then((v) => vivo && definirVezes(v));
    return () => {
      vivo = false;
    };
  }, [a.id, agora]);
  const pedir = async () => {
    if (!pedido.trim()) return;
    const conversa = await pedirAoAgente(a.id, pedido);
    if (conversa === null) return definirErro('Não deu pra mandar o pedido. O servidor do Solis está ligado?');
    definirErro(null);
    definirPedido('');
    aoMudar();
  };
  const darLivro = async (arquivos: FileList | null) => {
    if (!arquivos?.length) return;
    definirLendo(true);
    const falhas: string[] = [];
    for (const f of [...arquivos]) {
      const r = await adicionarDocumento(f, false, `a${a.id}`);
      if (r.estado === 'nao-leu') falhas.push(`${f.name}: ${r.motivo}.`);
      else if (r.estado !== 'ok') falhas.push(`Não consegui guardar ${f.name}.`);
    }
    definirLendo(false);
    definirErro(falhas.join(' ') || null);
    aoMudar();
  };
  const apagar = async () => {
    const e = await apagarAgente(a.id);
    if (e) definirErro(e);
    else aoMudar();
    definirApagando(false);
  };
  return (
    <div className="flex flex-col" style={{ gap: 'var(--agd-campo-gap)', paddingBlock: 'var(--mem-item-pad-y)' }}>
      <textarea
        value={pedido} rows={2} onChange={(e) => definirPedido(e.target.value)} onKeyDown={ctrlEnter(() => void pedir())}
        placeholder={`O que ${a.nome} deve fazer`} aria-label={`Pedido pra ${a.nome}`}
        className={`w-full resize-y ${CAMPO}`} style={TEXTO}
      />
      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
        <Botao tipo="destaque" onClick={() => void pedir()} disabled={!pedido.trim()}>Mandar</Botao>
        <span className="text-text-secondary" style={MIUDO}>Trabalha no fundo, e o Solis avisa quando acabar.
          {a.previsao && ` Costuma gastar ${tokens(a.previsao.tokens)} (nas últimas ${a.previsao.vezes} vezes, de ${tokens(a.previsao.de)} a ${tokens(a.previsao.ate)}).`}
        </span>
      </div>
      {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}
      <p className="text-text-secondary whitespace-pre-wrap" style={{ ...MIUDO, textWrap: 'pretty' }}>{a.instrucoes}</p>
      {a.so_olha && <p className="text-text-secondary" style={MIUDO}>Só olha: lê e pesquisa, sem mudar nada no computador nem no Solis.</p>}
      {a.boletim && <p className="text-text-secondary" style={MIUDO}>{boletim(a.boletim)}</p>}
      {a.licoes.length > 0 && (
        <ul aria-label={`O que ${a.nome} aprendeu com você`}>
          <li className="text-text-secondary" style={MIUDO}>Aprendeu com você</li>
          {a.licoes.map((l) => (
            <li key={l.id} className="flex items-baseline" style={{ gap: 12 }}>
              <span className="flex-1 min-w-0 text-text-primary" style={{ ...MIUDO, textWrap: 'pretty' }}>{l.texto}</span>
              <Acao onClick={() => void tirarLicaoDoAgente(a.id, l.id).then(aoMudar)}>Esquecer</Acao>
            </li>
          ))}
        </ul>
      )}
      {a.base.length > 0 && (
        <p className="text-text-secondary" style={{ ...MIUDO, textWrap: 'pretty' }}>{`Consulta: ${a.base.map((d) => d.nome).join(' · ')}`}</p>
      )}
      <input
        ref={arquivo} type="file" accept=".pdf,.epub,.md,.markdown,.txt" multiple hidden
        onChange={(e) => {
          void darLivro(e.target.files);
          e.target.value = '';
        }}
      />
      {a.horarios.map((h) => (
        <p key={h.id} className="text-text-secondary" style={MIUDO}>
          {`${h.quando}: ${h.nome}${h.ativa ? '' : ' (desligada)'}`}
        </p>
      ))}
      <div className="flex flex-wrap" style={{ gap: 'var(--agd-acoes-gap)' }}>
        {apagando ? (
          <>
            <span className="text-text-secondary" style={MIUDO}>
              Apagar {a.nome}? As conversas ficam; {a.horarios.length ? 'os horários dele param.' : 'o histórico dele some daqui.'}
            </span>
            <Acao perigo onClick={() => void apagar()}>Apagar</Acao>
            <Acao onClick={() => definirApagando(false)}>Cancelar</Acao>
          </>
        ) : (
          <>
            <Acao onClick={aoEditar}>Editar</Acao>
            <Acao onClick={() => arquivo.current?.click()}>{lendo ? 'Lendo…' : 'Dar um livro ou PDF'}</Acao>
            <Acao onClick={() => definirApagando(true)}>Apagar</Acao>
          </>
        )}
      </div>
      {vezes && vezes.length > 0 && (
        <ul aria-label={`O que ${a.nome} já fez`} style={{ marginTop: 'var(--mem-origem-top)' }}>
          {vezes.map((v) => (
            <li key={v.id} className="flex flex-wrap items-baseline border-t border-divider" style={{ columnGap: 12, rowGap: 4, padding: '10px 0' }}>
              <button
                type="button" onClick={() => aoAbrirConversa(v.conversa)}
                className="flex-1 min-w-0 truncate text-left text-text-primary hover:underline"
                style={{ fontSize: 'var(--mem-origem)' }}
              >
                {v.pedido || 'Sem o pedido'}
              </button>
              {VIVO.includes(v.estado) && <Acao onClick={() => void pararResposta(v.conversa)}>Parar</Acao>}
              <span className={`shrink-0 ${v.estado === 'falhou' ? 'text-[var(--erro)]' : 'text-text-secondary'}`} style={MIUDO}>
                {v.estado === 'volta' && v.volta ? `Volta ${quando(new Date(v.volta * 1000).toISOString())}` : v.estado !== 'feito' ? ESTADO[v.estado] : quando(v.inicio)}
              </span>
              {v.estado === 'volta' && (
                <div className="w-full flex flex-wrap items-baseline justify-between text-text-secondary" style={{ ...MIUDO, columnGap: 12 }}>
                  <span>{`Parou no meio${v.motivo ? ` (${v.motivo})` : ''}, e continua sozinho.`}</span>
                  <Acao onClick={() => void naoVoltar(v.conversa).then(aoMudar)}>Não precisa mais</Acao>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const ABAS = [
  { id: 'equipe', nome: 'Equipe' },
  { id: 'mudou', nome: 'O que mudou' },
  { id: 'conselho', nome: 'Conselho' },
  { id: 'arena', nome: 'Arena' },
  { id: 'provas', nome: 'Provas' },
  { id: 'lugares', nome: 'Lugares' },
] as const;
type Aba = (typeof ABAS)[number]['id'];
const DO_QUE: Record<Exclude<Aba, 'equipe'>, string> = {
  mudou: 'O que o Solis e os agentes fizeram no computador, nos últimos 14 dias',
  conselho: 'Várias IAs propõem, criticam umas às outras, e você escolhe o que vira o plano',
  arena: 'A mesma tarefa em 2 ou 3 IAs. Você vota sem saber qual é qual',
  provas: 'Qual modelo acerta mais em cada tipo de tarefa, em quanto tempo e por quanto',
  lugares: 'O escritório e o mundo em 3D, pra andar por dentro',
};

export function Agentes({ aoAbrirConversa }: { aoAbrirConversa: (id: number) => void }) {
  // undefined = lendo; null = servidor fora.
  const [lista, definirLista] = useState<Agente[] | null | undefined>(undefined);
  const [aberto, definirAberto] = useState<number | null>(null);
  const [editando, definirEditando] = useState<number | 'novo' | null>(null);
  const [aba, definirAba] = useState<Aba>('equipe');
  const ler = useCallback(() => void listarAgentes().then(definirLista), []);
  const trabalhando = lista?.filter((a) => VIVO.includes(a.estado)).length ?? 0;
  useEffect(() => {
    ler();
    // O estado muda no servidor: de perto enquanto alguém trabalha, de longe parado.
    const t = window.setInterval(ler, trabalhando ? 2_000 : 10_000);
    return () => window.clearInterval(t);
  }, [ler, trabalhando]);
  const salvo = (a: Agente) => {
    definirEditando(null);
    definirAberto(a.id);
    ler();
  };

  // Por equipe, quem é de quem. Só com o Solis tendo gente, a lista segue sem título, como era.
  const equipes = DONOS.map((d) => ({ d, dela: lista?.filter((a) => a.equipe === d) ?? [] })).filter((e) => e.dela.length);
  const comTitulo = equipes.some((e) => e.d !== 'solis');

  const topo = <Abas abas={ABAS} ativa={aba} aoTrocar={definirAba} rotulo="Seções de Agentes" />;
  if (aba !== 'equipe') {
    return (
      <TelaColuna titulo="Agentes" subtitulo={DO_QUE[aba]} topo={topo}>
        {aba === 'mudou' ? <LinhaDoTempo aoAbrirConversa={aoAbrirConversa} /> : aba === 'provas' ? <Provas /> : aba === 'lugares' ? <Lugares /> : <Mesa key={aba} tipo={aba} />}
      </TelaColuna>
    );
  }

  return (
    <TelaColuna
      titulo="Agentes"
      topo={topo}
      subtitulo={!lista ? '' : trabalhando ? `${trabalhando} trabalhando agora` : 'Crie aqui, ou peça na conversa: "cria um agente que…"'}
      acao={lista && (
        <BotaoBorda onClick={() => definirEditando('novo')}>
          <Icone nome="adicionar" tamanho={18} className="text-accent" tracoFixo="2" />
          Novo agente
        </BotaoBorda>
      )}
      estado={
        lista === null ? <EstadoVazio icone="agentes" titulo="Servidor desligado" corpo={COMO_LIGAR} />
        : lista?.length === 0 && editando !== 'novo'
          ? <EstadoVazio icone="agentes" titulo="Nenhum agente" corpo="Crie um com um nome e o que ele deve fazer." /> : undefined
      }
    >
      {editando === 'novo' && (
        <LinhaColuna fixa>
          <Formulario aoSalvar={salvo} aoCancelar={() => definirEditando(null)} />
        </LinhaColuna>
      )}
      {equipes.map(({ d, dela }, i) => (
        <section key={d} aria-label={`Equipe ${ARTIGO[d]} ${EQUIPES[d]}`}>
          {comTitulo && <GrupoColuna primeiro={i === 0}>{`Equipe ${ARTIGO[d]} ${EQUIPES[d]}`}</GrupoColuna>}
          {dela.map((a) => (
            <div key={a.id}>
              {editando === a.id ? (
                <LinhaColuna fixa>
                  <Formulario inicial={a} aoSalvar={salvo} aoCancelar={() => definirEditando(null)} />
                </LinhaColuna>
              ) : (
                <>
                  <LinhaColuna
                    aoClicar={() => definirAberto((x) => (x === a.id ? null : a.id))}
                    rotulo={`${a.nome}, ${a.cargo}. ${resumoDe(a)}`}
                  >
                    <div className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>
                      {a.nome}
                      {a.cargo && <span className="text-text-secondary">{` · ${a.cargo}`}</span>}
                    </div>
                    <div
                      className={`truncate ${VIVO.includes(a.estado) ? 'text-accent' : a.estado === 'falhou' ? 'text-[var(--erro)]' : 'text-text-secondary'}`}
                      style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}
                    >
                      {resumoDe(a)}
                    </div>
                  </LinhaColuna>
                  {aberto === a.id && (
                    <Aberto
                      a={a} aoMudar={ler} aoAbrirConversa={aoAbrirConversa}
                      aoEditar={() => definirEditando(a.id)}
                    />
                  )}
                </>
              )}
            </div>
          ))}
        </section>
      ))}
    </TelaColuna>
  );
}
