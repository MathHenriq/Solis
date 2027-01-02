import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { AchadosGuardiao } from '../components/AchadosGuardiao';
import { Botao, Segmentado } from '../components/Controles';
import { Icone } from '../components/icons';
import { EstadoVazio } from '../components/Tela';
import { Abas, BotaoBorda, GrupoColuna, LinhaColuna, TelaColuna } from '../components/TelaNova';
import {
  entregas,
  naoDeu,
  precisaDeVoce,
  projetos,
  type Codigo,
  type Combinado,
  type Contas,
  type Entrega, type ModeloDeProjeto,
  type EstadoEntrega,
  type Item,
  type NaoDeu,
  type Pasta,
  type ProjetoResumo,
} from '../projetos';
import { COMO_LIGAR, listarAgentes, listarCerebros, type Agente, type Cerebro } from '../servidor';
import { CartaoAgendadas, quando } from './CartaoAgendadas';
import { CAMPO, CEREBROS, DiffDaEntrega, EntregaAberta, MIUDO, Previa, TEXTO } from './Entrega';

/** Projetos — onde ele constrói tudo (01/01/2027, backend/solis/entregas.py).
 *
 *  A lista mostra o que anda e o que espera ele em cada projeto. Dentro de um, o pedido vira uma entrega: uma IA faz numa
 *  cópia separada, outra confere, e só entra no projeto quando ele aceita. "Precisa de você" junta, de todos os lugares do
 *  Solis, o que está parado esperando uma decisão.
 *
 *  PROVISÓRIO — desenho próprio, na moldura do visual novo, com as medidas dos Agentes; sem prints pra aprovação (29/11/2026). */

const ALTURA = { height: 'var(--mac-botao-h)', borderRadius: 'var(--mac-campo-raio)', padding: '0 var(--mac-campo-px)', fontSize: 'var(--mac-botao-texto)' } as const;

const hora = (segundos: number) => {
  const d = new Date(segundos * 1000);
  return quando(d.toISOString());
};

/** "2 andando · 1 pra rever". */
function contagem(c: Contas): string {
  const partes = [
    c.rever && `${c.rever} pra você rever`,
    c.andando && `${c.andando} andando`,
    c.paradas && `${c.paradas} ${c.paradas === 1 ? 'parada' : 'paradas'}`,
    c.propostas && `${c.propostas} ${c.propostas === 1 ? 'proposta' : 'propostas'}`,
  ].filter(Boolean);
  return partes.length ? partes.join(' · ') : c.prontas ? `${c.prontas} ${c.prontas === 1 ? 'entrega pronta' : 'entregas prontas'}` : 'Nenhuma entrega ainda';
}

/** O agora de uma entrega, em uma linha. */
function agoraDe(e: Entrega): string {
  const quem = e.corrida && e.cerebro ? `${CEREBROS[e.cerebro] ?? e.cerebro} · ` : '';
  switch (e.estado) {
    case 'proposta': return `${quem}Proposta, ainda não começou`;
    case 'fila': return quem + (e.espera_por.length ? `Espera "${e.espera_por[0].titulo}" entrar no projeto` : 'Na fila');
    case 'fazendo': return `${quem}${e.fase ? e.fase[0].toUpperCase() + e.fase.slice(1) : 'Trabalhando'}`;
    case 'esperando': return `${quem}${e.motivo || 'Em espera'}${e.volta ? `. Volta sozinha ${hora(e.volta)}` : ''}`;
    case 'revisao': return quem + (e.conferida?.mudou === 0 ? 'Não mudou nenhum arquivo: veja a resposta' : e.conferida?.pronta ? 'Conferida, esperando você' : 'Esperando você, com ressalvas');
    case 'parada': return `${quem}Parada: ${e.motivo || 'não terminou'}`;
    case 'pronta': return `${quem}Entrou no projeto ${e.ordem?.fim === 'sozinha' ? 'sozinha, ' : ''}${quando(e.atualizada)}`;
    default: return e.ordem?.fim === 'nada' ? `Não havia nada pra mudar, ${quando(e.atualizada)}` : `${quem}Descartada${e.motivo ? `: ${e.motivo}` : ''}`;
  }
}

function Erro({ e }: { e: NaoDeu | null }) {
  if (!e) return null;
  return e.guardiao ? <AchadosGuardiao g={e.guardiao} /> : <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{e.motivo}</p>;
}

// — Um projeto novo ————————————————————————————————————————————————————————————————————————————————
type Origem = 'zero' | 'github';

function NovoProjeto({ aoCriar, aoCancelar, aoIrGitHub }: { aoCriar: (id: number) => void; aoCancelar: () => void; aoIrGitHub: () => void }) {
  const [de, definirDe] = useState<Origem>('zero');
  const [nome, definirNome] = useState('');
  const [objetivo, definirObjetivo] = useState('');
  const [repo, definirRepo] = useState('');
  const [erro, definirErro] = useState<NaoDeu | null>(null);
  const [criando, definirCriando] = useState(false);
  const [modelos, definirModelos] = useState<ModeloDeProjeto[]>([]);
  const [modelo, definirModelo] = useState('');
  useEffect(() => {
    void projetos.modelos().then((r) => !naoDeu(r) && definirModelos(r.modelos));
  }, []);
  const escolhido = modelos.find((m) => m.id === modelo);
  const pronto = de === 'zero' ? nome.trim() && (!modelo || objetivo.trim()) : repo.trim();
  const criar = async () => {
    if (!pronto || criando) return;
    definirCriando(true);
    definirErro(null);
    const r = de === 'zero' ? await projetos.doZero(nome, objetivo, modelo) : await projetos.doGitHub(repo);
    definirCriando(false);
    if (naoDeu(r)) definirErro(r);
    else aoCriar(r.id);
  };
  return (
    <div className="flex flex-col items-start" style={{ gap: 'var(--agd-campo-gap)' }}>
      <Segmentado opcoes={[['zero', 'Do zero'], ['github', 'Do GitHub']] as const} valor={de} aoTrocar={definirDe} rotulo="De onde o projeto vem" />
      {de === 'zero' ? (
        <>
          <input autoFocus value={nome} maxLength={120} onChange={(e) => definirNome(e.target.value)} placeholder="Nome do projeto" aria-label="Nome do projeto" className={`w-full ${CAMPO}`} style={TEXTO} />
          <textarea
            value={objetivo} rows={3} maxLength={4000} onChange={(e) => definirObjetivo(e.target.value)} aria-label="Pra que ele existe"
            placeholder="Pra que ele existe, em uma ou duas frases. Toda IA que trabalhar nele lê isto." className={`w-full resize-y ${CAMPO}`} style={TEXTO}
          />
          {modelos.length > 0 && (
            <>
              <div className="flex max-w-full overflow-x-auto">
                <Segmentado opcoes={[['', 'Vazio'], ...modelos.map((m) => [m.id, m.nome] as const)]} valor={modelo} aoTrocar={definirModelo} rotulo="O começo do projeto" />
              </div>
              <p className="text-text-secondary" style={MIUDO}>
                {escolhido ? `${escolhido.dica} Já vem dividido: ${escolhido.entregas.join(', ').toLowerCase()}. Nada começa sem você mandar.` : 'Só a pasta e o git. Você pede a primeira entrega.'}
              </p>
            </>
          )}
        </>
      ) : (
        <input
          autoFocus value={repo} onChange={(e) => definirRepo(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && void criar()}
          placeholder="dono/nome, ou o endereço do GitHub" aria-label="O repositório" className={`w-full ${CAMPO}`} style={TEXTO}
        />
      )}
      <Erro e={erro} />
      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
        <Botao tipo="destaque" onClick={() => void criar()} disabled={!pronto || criando}>{criando ? (de === 'zero' ? 'Criando…' : 'Trazendo…') : de === 'zero' ? 'Criar projeto' : 'Trazer projeto'}</Botao>
        <Botao onClick={aoCancelar}>Cancelar</Botao>
        {de === 'github' && <Botao onClick={aoIrGitHub}>Ligar o GitHub</Botao>}
      </div>
      <p className="text-text-secondary" style={MIUDO}>
        {de === 'zero' ? 'O Solis cria a pasta dele, já com o git ligado.' : 'Um repositório privado precisa do GitHub ligado nas configurações.'} Uma pasta que já existe entra pela conversa: escolha um projeto na barra embaixo dela.
      </p>
    </div>
  );
}

// — O pedido de uma entrega ————————————————————————————————————————————————————————————————————————————
function Pedido({ projeto, aoMudar }: { projeto: number; aoMudar: () => void }) {
  const [pedido, definirPedido] = useState('');
  const [pronta, definirPronta] = useState('');
  const [mais, definirMais] = useState(false);
  const [agente, definirAgente] = useState('');
  const [quem, definirQuem] = useState('');
  const [segundo, definirSegundo] = useState('');
  const [cerebros, definirCerebros] = useState<Pick<Cerebro, 'nome' | 'rotulo'>[]>([]);
  const [agentes, definirAgentes] = useState<Agente[]>([]);
  const [fazendo, definirFazendo] = useState<'criar' | 'dividir' | null>(null);
  const [erro, definirErro] = useState<NaoDeu | null>(null);
  useEffect(() => {
    if (!mais) return;
    void listarCerebros().then((l) => l && definirCerebros(l));
    void listarAgentes().then((l) => l && definirAgentes(l));
  }, [mais]);
  const acabou = (r: unknown) => {
    definirFazendo(null);
    if (naoDeu(r)) return definirErro(r);
    definirErro(null);
    definirPedido('');
    definirPronta('');
    aoMudar();
  };
  const criar = async () => {
    if (!pedido.trim() || fazendo) return;
    definirFazendo('criar');
    acabou(await entregas.criar({
      projeto, pedido, pronta_quando: pronta, agente: agente ? Number(agente) : null,
      ...(quem && segundo ? { corrida: [quem, segundo] } : { cerebro: quem || null }),
    }));
  };
  const dividir = async () => {
    if (!pedido.trim() || fazendo) return;
    definirFazendo('dividir');
    acabou(await projetos.planejar(projeto, pedido));
  };
  return (
    <div className="flex flex-col" style={{ gap: 'var(--agd-campo-gap)' }}>
      <textarea
        value={pedido} rows={3} onChange={(e) => definirPedido(e.target.value)} aria-label="O que construir" placeholder="O que construir agora"
        onKeyDown={(e) => e.key === 'Enter' && (e.ctrlKey || e.metaKey) && void criar()} className={`w-full resize-y ${CAMPO}`} style={TEXTO}
      />
      {mais && (
        <>
          <textarea value={pronta} rows={2} onChange={(e) => definirPronta(e.target.value)} aria-label="Está pronta quando" placeholder="Está pronta quando… (é o que a outra IA confere)" className={`w-full resize-y ${CAMPO}`} style={TEXTO} />
          <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
            <select value={quem} onChange={(e) => definirQuem(e.target.value)} aria-label="Qual IA faz" className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={ALTURA}>
              <option value="">Qualquer IA, na sua ordem</option>
              {cerebros.map((c) => <option key={c.nome} value={c.nome}>{`Primeiro: ${c.rotulo}`}</option>)}
            </select>
            {quem && (
              <select value={segundo} onChange={(e) => definirSegundo(e.target.value)} aria-label="Uma segunda IA faz a mesma coisa" className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={ALTURA}>
                <option value="">Só ela</option>
                {cerebros.filter((c) => c.nome !== quem).map((c) => <option key={c.nome} value={c.nome}>{`E ${c.rotulo} também: fico com a melhor`}</option>)}
              </select>
            )}
            <select value={agente} onChange={(e) => definirAgente(e.target.value)} aria-label="Qual agente" className={`solis-data text-text-secondary bg-canvas ${CAMPO}`} style={ALTURA}>
              <option value="">O agente de código</option>
              {agentes.map((a) => <option key={a.id} value={a.id}>{a.cargo ? `${a.nome} · ${a.cargo}` : a.nome}</option>)}
            </select>
          </div>
        </>
      )}
      <Erro e={erro} />
      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
        <Botao tipo="destaque" onClick={() => void criar()} disabled={!pedido.trim() || fazendo !== null}>{fazendo === 'criar' ? 'Criando…' : 'Fazer'}</Botao>
        <Botao onClick={() => void dividir()} disabled={!pedido.trim() || fazendo !== null}>{fazendo === 'dividir' ? 'Dividindo…' : 'Dividir em entregas'}</Botao>
        <Botao onClick={() => definirMais((m) => !m)} aria-expanded={mais}>{mais ? 'Menos opções' : 'Mais opções'}</Botao>
      </div>
    </div>
  );
}

// — As entregas de um projeto ——————————————————————————————————————————————————————————————————————————
const GRUPOS: { nome: string; estados: EstadoEntrega[]; fechado?: boolean }[] = [
  { nome: 'Pra você rever', estados: ['revisao'] },
  { nome: 'Andando', estados: ['fazendo', 'esperando', 'fila'] },
  { nome: 'Paradas', estados: ['parada'] },
  { nome: 'Propostas', estados: ['proposta'] },
  { nome: 'Prontas', estados: ['pronta'] },
  { nome: 'Descartadas', estados: ['descartada'], fechado: true },
];

function Entregas({ projeto, lista, aoMudar, aoAbrirConversa, impedimento }: {
  projeto: number;
  lista: Entrega[] | null;
  aoMudar: () => void;
  aoAbrirConversa: (id: number) => void;
  impedimento: ReactNode;
}) {
  const [aberta, definirAberta] = useState<number | null>(null);
  const [vendoFechadas, definirVendoFechadas] = useState(false);
  // A primeira que espera ele já vem aberta.
  const primeira = lista?.find((e) => e.estado === 'revisao')?.id ?? null;
  useEffect(() => definirAberta((a) => a ?? primeira), [primeira]);
  const grupos = GRUPOS.map((g) => ({ ...g, itens: lista?.filter((e) => g.estados.includes(e.estado)) ?? [] })).filter((g) => g.itens.length);
  const comecarTodas = async (itens: Entrega[]) => {
    for (const e of itens) await entregas.fazer(e.id, 'comecar');
    aoMudar();
  };
  return (
    <>
      <LinhaColuna fixa>{impedimento ?? <Pedido projeto={projeto} aoMudar={aoMudar} />}</LinhaColuna>
      {grupos.map((g, i) => (
        <section key={g.nome} aria-label={g.nome}>
          <div className="flex items-end justify-between" style={{ gap: 12 }}>
            <GrupoColuna primeiro={i === 0}>{g.nome}</GrupoColuna>
            {g.nome === 'Propostas' && g.itens.length > 1 && <Botao onClick={() => void comecarTodas(g.itens)}>Começar todas</Botao>}
          </div>
          {(g.fechado || g.itens.length > 8) && !vendoFechadas && g.nome !== 'Andando' ? (
            <>
              {!g.fechado && <Linhas itens={[...g.itens].reverse().slice(0, 5)} {...{ aberta, definirAberta, aoMudar, aoAbrirConversa }} />}
              <Botao onClick={() => definirVendoFechadas(true)}>{g.fechado ? `Ver ${g.itens.length}` : `Ver as ${g.itens.length}`}</Botao>
            </>
          ) : <Linhas itens={['pronta', 'descartada'].includes(g.estados[0]) ? [...g.itens].reverse() : g.itens} {...{ aberta, definirAberta, aoMudar, aoAbrirConversa }} />}
        </section>
      ))}
    </>
  );
}

function Linhas({ itens, aberta, definirAberta, aoMudar, aoAbrirConversa }: {
  itens: Entrega[];
  aberta: number | null;
  definirAberta: (f: (a: number | null) => number | null) => void;
  aoMudar: () => void;
  aoAbrirConversa: (id: number) => void;
}) {
  return (
    <>
      {itens.map((e) => (
        <div key={e.id}>
          <LinhaColuna aoClicar={() => definirAberta((a) => (a === e.id ? null : e.id))} rotulo={`${e.titulo}. ${agoraDe(e)}`}>
            <div className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>{e.titulo}</div>
            <div
              className={`truncate ${e.estado === 'fazendo' ? 'text-accent' : e.estado === 'parada' ? 'text-[var(--erro)]' : 'text-text-secondary'}`}
              style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}
            >
              {agoraDe(e)}
            </div>
          </LinhaColuna>
          {aberta === e.id && <EntregaAberta e={e} aoMudar={aoMudar} aoAbrirConversa={aoAbrirConversa} />}
        </div>
      ))}
    </>
  );
}

// — O código e o combinado ———————————————————————————————————————————————————————————————————————————————
function CodigoDoProjeto({ id, nome, c, aoMudar, aoIrGitHub }: { id: number; nome: string; c: Codigo; aoMudar: () => void; aoIrGitHub: () => void }) {
  const [erro, definirErro] = useState<NaoDeu | null>(null);
  const [aviso, definirAviso] = useState('');
  const [fazendo, definirFazendo] = useState<string | null>(null);
  const [repo, definirRepo] = useState('');
  const [vendo, definirVendo] = useState(false);
  const agir = async (qual: string, acao: () => Promise<object>, feito: (r: never) => string) => {
    definirFazendo(qual);
    definirErro(null);
    definirAviso('');
    const r = await acao();
    definirFazendo(null);
    if (naoDeu(r)) definirErro(r);
    else definirAviso(feito(r as never));
    aoMudar();
  };
  const mandar = (mesmo: boolean) => agir('mandar', () => projetos.mandar(id, mesmo), () => `Mandado pro GitHub (${c.repo}).`);
  const por = (mesmo: boolean) => agir('por', () => projetos.porNoGitHub(id, mesmo), (r: { repo: string }) => `Criei ${r.repo}, privado, e mandei o código.`);

  if (!c.pasta || !c.aqui) {
    return (
      <LinhaColuna fixa>
        <div className="flex flex-col items-start" style={{ gap: 'var(--agd-campo-gap)' }}>
          <p className="text-text-primary" style={{ ...MIUDO, textWrap: 'pretty' }}>
            {c.pasta ? `A pasta dele não está nesta máquina (${c.pasta}).` : c.do_pc ? `O código está no seu PC (${c.do_pc}), e o Solis agora mora na nuvem. Pelo GitHub, ele trabalha dos dois lados.` : 'Este projeto ainda não tem código aqui.'}
          </p>
          <input value={repo || c.repo || ''} onChange={(e) => definirRepo(e.target.value)} placeholder="dono/nome no GitHub" aria-label="O repositório" className={`w-full ${CAMPO}`} style={TEXTO} />
          <Erro e={erro} />
          <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
            <Botao tipo="destaque" disabled={!(repo || c.repo) || fazendo !== null} onClick={() => void agir('trazer', () => projetos.doGitHub(repo || c.repo!, id), () => 'O código chegou.')}>
              {fazendo ? 'Trazendo…' : 'Trazer do GitHub'}
            </Botao>
            {!c.github && <Botao onClick={aoIrGitHub}>Ligar o GitHub</Botao>}
          </div>
        </div>
      </LinhaColuna>
    );
  }
  return (
    <>
      <LinhaColuna fixa>
        <div className="flex flex-col items-start" style={{ gap: 'var(--agd-campo-gap)' }}>
          <p className="font-mono text-text-secondary" style={{ fontSize: 'var(--cod-texto)', overflowWrap: 'anywhere' }}>{c.pasta}</p>
          {!c.git || !c.guardado ? (
            <>
              <p className="text-text-primary" style={{ ...MIUDO, textWrap: 'pretty' }}>
                {c.git ? 'O git está ligado, mas sem nenhuma versão guardada.' : 'Esta pasta não usa o git. Com ele, cada entrega trabalha numa cópia separada, e dá pra voltar atrás em tudo.'}
              </p>
              <Botao tipo="destaque" disabled={fazendo !== null} onClick={() => void agir('git', () => projetos.ligarGit(id), () => 'Pronto: o que há hoje é a primeira versão.')}>
                {fazendo ? 'Guardando…' : 'Guardar a primeira versão'}
              </Botao>
            </>
          ) : (
            <>
              <p className="text-text-primary" style={MIUDO}>
                {`No ramo ${c.ramo}`}{c.ultimo && ` · ${c.ultimo.titulo} (${quando(c.ultimo.quando)})`}
                {c.sem_guardar ? ` · ${c.sem_guardar === 1 ? '1 arquivo seu sem guardar' : `${c.sem_guardar} arquivos seus sem guardar`}` : ''}
              </p>
              <p className="text-text-secondary" style={MIUDO}>
                {c.origin
                  ? `${c.repo ?? 'Repositório de fora'}: ${c.a_frente ? `${c.a_frente} pra mandar` : 'tudo mandado'}${c.atras ? ` · ${c.atras} pra trazer` : ''}`
                  : 'Só existe nesta máquina.'}
              </p>
              <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
                {c.origin ? (
                  <>
                    <Botao tipo={c.a_frente ? 'destaque' : 'texto'} disabled={fazendo !== null} onClick={() => void mandar(false)}>{fazendo === 'mandar' ? 'Mandando…' : 'Mandar pro GitHub'}</Botao>
                    <Botao disabled={fazendo !== null} onClick={() => void agir('trazer', () => projetos.trazer(id), (r: { trouxe: number }) => (r.trouxe ? `Trouxe ${r.trouxe} ${r.trouxe === 1 ? 'versão' : 'versões'}.` : 'Já estava em dia.'))}>
                      {fazendo === 'trazer' ? 'Trazendo…' : 'Trazer'}
                    </Botao>
                  </>
                ) : c.github
                  ? <Botao tipo="destaque" disabled={fazendo !== null} onClick={() => void por(false)}>{fazendo === 'por' ? 'Mandando…' : 'Pôr no GitHub (privado)'}</Botao>
                  : <Botao onClick={aoIrGitHub}>Ligar o GitHub</Botao>}
                {c.previa && <Botao onClick={() => definirVendo((v) => !v)}>{vendo ? 'Fechar a página' : 'Ver a página'}</Botao>}
              </div>
              {c.previa && vendo && <div className="w-full"><Previa
                endereco={c.previa} titulo={nome} botao="Pedir a mudança"
                aoApontar={(pagina, elemento, t) => void agir('apontar', () => entregas.criar({ projeto: id, pedido: `Na página ${pagina}, no elemento ${elemento}: ${t}` }), () => 'Virou uma entrega. Ela aparece em Entregas.')}
              /></div>}
            </>
          )}
          <Erro e={erro} />
          {erro?.guardiao && <Botao tipo="perigo" onClick={() => void (c.origin ? mandar(true) : por(true))}>Li, mandar mesmo assim</Botao>}
          {aviso && <p role="status" className="text-text-secondary" style={MIUDO}>{aviso}</p>}
        </div>
      </LinhaColuna>
      <OCombinado id={id} c={c} aoMudar={aoMudar} />
      {c.licoes.length > 0 && (
        <section aria-label="O que você já corrigiu aqui">
          <GrupoColuna>O que você já corrigiu aqui</GrupoColuna>
          <p className="text-text-secondary" style={{ ...MIUDO, marginBottom: 8 }}>Sai das suas revisões, e toda IA que trabalha no projeto segue. Tire o que não servir.</p>
          {c.licoes.map((l) => (
            <LinhaColuna key={l.id} fixa>
              <div className="flex items-start justify-between" style={{ gap: 12 }}>
                <p className="text-text-primary min-w-0" style={{ ...MIUDO, textWrap: 'pretty' }}>{l.texto}</p>
                <Botao onClick={() => void projetos.tirarLicao(id, l.id).then(aoMudar)}>Tirar</Botao>
              </div>
            </LinhaColuna>
          ))}
        </section>
      )}
    </>
  );
}

function OCombinado({ id, c, aoMudar }: { id: number; c: Codigo; aoMudar: () => void }) {
  const [x, definir] = useState<Combinado>(c.combinado);
  const [salvo, definirSalvo] = useState(false);
  const sugere = c.sugere ?? { preparar: '', conferir: '' };
  const mudou = (Object.keys(x) as (keyof Combinado)[]).some((k) => x[k] !== c.combinado[k]);
  const campo = (k: keyof Combinado, titulo: string, dica: string, sugestao = '') => (
    <label className="flex flex-col" style={{ gap: 6 }}>
      <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{titulo}</span>
      {k === 'objetivo'
        ? <textarea value={x[k]} rows={3} maxLength={4000} onChange={(e) => definir({ ...x, [k]: e.target.value })} className={`w-full resize-y ${CAMPO}`} style={TEXTO} />
        : <input value={x[k]} maxLength={400} onChange={(e) => definir({ ...x, [k]: e.target.value })} placeholder={sugestao} className={`w-full font-mono ${CAMPO}`} style={{ ...TEXTO, fontSize: 'var(--cod-texto)' }} />}
      <span className="text-text-secondary" style={MIUDO}>
        {dica}{' '}
        {sugestao && !x[k] && <button type="button" onClick={() => definir({ ...x, [k]: sugestao })} className="text-text-primary underline">{`Usar "${sugestao}"`}</button>}
      </span>
    </label>
  );
  return (
    <LinhaColuna fixa>
      <div className="flex flex-col" style={{ gap: 'var(--agd-campo-gap)' }}>
        {campo('objetivo', 'Pra que ele existe', 'Toda IA que trabalha no projeto lê isto antes do pedido.')}
        {campo('conferir', 'O comando que confere', 'Roda no fim de cada entrega: se falhar, ela volta pra IA com o erro, sem gastar o seu tempo. Roda sem perguntar.', sugere.conferir)}
        {campo('preparar', 'O comando que prepara a cópia', 'Roda uma vez, antes de a IA começar (instalar as dependências). Também roda sem perguntar.', sugere.preparar)}
        <div className="flex items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
          <Botao
            tipo="destaque" disabled={!mudou}
            onClick={async () => {
              const r = await projetos.combinar(id, x);
              definirSalvo(!naoDeu(r));
              if (!naoDeu(r)) definir(r);
              aoMudar();
            }}
          >
            Salvar
          </Botao>
          {salvo && !mudou && <span role="status" className="text-text-secondary" style={MIUDO}>Salvo.</span>}
        </div>
      </div>
    </LinhaColuna>
  );
}

// — Os arquivos do projeto ——————————————————————————————————————————————————————————————————————————————————
const tamanho = (n: number) => (n < 1024 ? `${n} B` : n < 1024 * 1024 ? `${Math.round(n / 1024)} KB` : `${(n / 1024 / 1024).toFixed(1).replace('.', ',')} MB`);

function Arquivos({ id, aoPedir }: { id: number; aoPedir: () => void }) {
  const [pasta, definirPasta] = useState('');
  const [busca, definirBusca] = useState('');
  const [tem, definirTem] = useState<Pasta | NaoDeu | null>(null);
  const [aberto, definirAberto] = useState<{ caminho: string; texto: string | null; tamanho: number; cortado: boolean } | null>(null);
  const [aviso, definirAviso] = useState('');
  useEffect(() => {
    let vale = true;
    const t = setTimeout(() => void projetos.pasta(id, pasta, busca).then((r) => vale && definirTem(r)), busca ? 200 : 0);
    return () => {
      vale = false;
      clearTimeout(t);
    };
  }, [id, pasta, busca]);
  const abrir = async (caminho: string) => {
    definirAviso('');
    const r = await projetos.arquivo(id, caminho);
    if (naoDeu(r)) definirAviso(r.motivo);
    else definirAberto({ caminho, ...r });
  };
  const partes = pasta ? pasta.split('/') : [];
  if (aberto) {
    return (
      <LinhaColuna fixa>
        <div className="flex flex-wrap items-center justify-between" style={{ gap: 12, marginBottom: 10 }}>
          <span className="font-mono text-text-primary min-w-0" style={{ fontSize: 'var(--cod-texto)', overflowWrap: 'anywhere' }}>{aberto.caminho}</span>
          <Botao onClick={() => definirAberto(null)}>Voltar</Botao>
        </div>
        {aberto.texto === null
          ? <p className="text-text-secondary" style={MIUDO}>{`Não é um arquivo de texto (${tamanho(aberto.tamanho)}).`}</p>
          : (
            <>
              <p className="text-text-secondary" style={{ ...MIUDO, marginBottom: 8 }}>{aberto.cortado ? 'Ele é grande: aqui está só o começo. ' : ''}Clique numa linha pra pedir uma mudança nela.</p>
              <DiffDaEntrega
                texto={aberto.texto.replace(/\n$/, '').split('\n').map((l) => ` ${l}`).join('\n')} arquivo={aberto.caminho} rotulo={`O arquivo ${aberto.caminho}`} comentarios={[]} botao="Pedir a mudança" altura={640}
                aoComentar={(linha, texto) => {
                  const trecho = aberto.texto!.split('\n')[linha - 1].trim().slice(0, 200);
                  void entregas.criar({ projeto: id, pedido: `No arquivo ${aberto.caminho}, linha ${linha}${trecho ? ` (\`${trecho}\`)` : ''}: ${texto}` }).then((r) => {
                    definirAviso(naoDeu(r) ? r.motivo : 'Virou uma entrega. Ela aparece em Entregas.');
                    aoPedir();
                  });
                }}
              />
            </>
          )}
        {aviso && <p role="status" className="text-text-secondary" style={{ ...MIUDO, marginTop: 8 }}>{aviso}</p>}
      </LinhaColuna>
    );
  }
  return (
    <>
      <LinhaColuna fixa>
        <input value={busca} onChange={(e) => definirBusca(e.target.value)} placeholder="Achar um arquivo pelo nome" aria-label="Achar um arquivo pelo nome" className={`w-full ${CAMPO}`} style={TEXTO} />
        {!busca && partes.length > 0 && (
          <nav aria-label="Onde você está" className="flex flex-wrap items-center" style={{ gap: 2, marginTop: 8 }}>
            {['Início', ...partes].map((p, i) => (
              <span key={i} className="flex items-center" style={MIUDO}>
                {i > 0 && <span aria-hidden className="text-text-secondary">/</span>}
                <button
                  type="button" disabled={i === partes.length} onClick={() => definirPasta(partes.slice(0, i).join('/'))}
                  className="text-text-secondary enabled:hover:text-text-primary disabled:text-text-primary" style={{ padding: '6px 6px' }}
                >
                  {p}
                </button>
              </span>
            ))}
          </nav>
        )}
        {(aviso || naoDeu(tem)) && <p role="alert" className="text-[var(--erro)]" style={{ ...MIUDO, marginTop: 8 }}>{aviso || (naoDeu(tem) ? tem.motivo : '')}</p>}
      </LinhaColuna>
      {tem && !naoDeu(tem) && (
        <>
          {tem.pastas.map((p) => (
            <LinhaColuna key={`p-${p.nome}`} aoClicar={() => definirPasta([...partes, p.nome].join('/'))} rotulo={`Abrir a pasta ${p.nome}`}>
              <div className="flex items-baseline justify-between" style={{ gap: 12 }}>
                <span className="text-text-primary truncate" style={{ fontSize: 'var(--mem-item-texto)' }}>{p.nome}/</span>
                <span className="text-text-secondary shrink-0" style={MIUDO}>{p.quantos === 1 ? '1 arquivo' : `${p.quantos} arquivos`}</span>
              </div>
            </LinhaColuna>
          ))}
          {tem.arquivos.map((a) => (
            <LinhaColuna key={a.caminho} aoClicar={() => void abrir(a.caminho)} rotulo={`Abrir ${a.caminho}`}>
              <div className="flex items-baseline justify-between" style={{ gap: 12 }}>
                <span className="text-text-primary truncate" style={{ fontSize: 'var(--mem-item-texto)' }}>{busca ? a.caminho : a.nome}</span>
                <span className="text-text-secondary shrink-0" style={MIUDO}>{tamanho(a.tamanho)}</span>
              </div>
            </LinhaColuna>
          ))}
          {!tem.pastas.length && !tem.arquivos.length && <p className="text-text-secondary" style={{ ...MIUDO, paddingBlock: 12 }}>{busca ? 'Nenhum arquivo com esse nome.' : 'Não há nada aqui.'}</p>}
        </>
      )}
    </>
  );
}

// — As conversas do projeto ——————————————————————————————————————————————————————————————————————————————
function Conversas({ id, aoAbrirConversa }: { id: number; aoAbrirConversa: (id: number) => void }) {
  const [lista, definirLista] = useState<{ id: number; titulo: string; atualizada: string }[]>([]);
  useEffect(() => void projetos.conversas(id).then((r) => !naoDeu(r) && definirLista(r.conversas)), [id]);
  return (
    <>
      <LinhaColuna fixa>
        <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
          <Botao tipo="destaque" onClick={() => void projetos.conversar(id).then((r) => !naoDeu(r) && aoAbrirConversa(r.id))}>Conversar sobre o projeto</Botao>
          <span className="text-text-secondary" style={MIUDO}>A conversa já nasce na pasta dele, com as instruções e os arquivos fixos.</span>
        </div>
      </LinhaColuna>
      {lista.map((c) => (
        <LinhaColuna key={c.id} aoClicar={() => aoAbrirConversa(c.id)} rotulo={`Abrir ${c.titulo}`}>
          <div className="flex items-baseline justify-between" style={{ gap: 12 }}>
            <span className="text-text-primary truncate" style={{ fontSize: 'var(--mem-item-texto)' }}>{c.titulo}</span>
            <span className="text-text-secondary shrink-0" style={MIUDO}>{quando(c.atualizada)}</span>
          </div>
        </LinhaColuna>
      ))}
    </>
  );
}

// — A página de um projeto ———————————————————————————————————————————————————————————————————————————————
const ABAS = [{ id: 'entregas', nome: 'Entregas' }, { id: 'rotinas', nome: 'Rotinas' }, { id: 'arquivos', nome: 'Arquivos' }, { id: 'codigo', nome: 'Código' }, { id: 'conversas', nome: 'Conversas' }] as const;
type Aba = (typeof ABAS)[number]['id'];

function UmProjeto({ id, nome, aoVoltar, aoAbrirConversa, aoIrGitHub }: {
  id: number;
  nome: string;
  aoVoltar: () => void;
  aoAbrirConversa: (id: number) => void;
  aoIrGitHub: () => void;
}) {
  const [aba, definirAba] = useState<Aba>('entregas');
  const [lista, definirLista] = useState<Entrega[] | null>(null);
  const [codigo, definirCodigo] = useState<Codigo | null>(null);
  const ler = useCallback(() => void entregas.lista(id).then((r) => !naoDeu(r) && definirLista(r.entregas)), [id]);
  const lerCodigo = useCallback(() => void projetos.codigo(id).then((r) => !naoDeu(r) && definirCodigo(r)), [id]);
  const andando = lista?.some((e) => ['fila', 'fazendo'].includes(e.estado)) ?? false;
  const prontas = lista?.filter((e) => e.estado === 'pronta').length ?? 0;
  useEffect(() => {
    ler();
    const t = window.setInterval(ler, andando ? 2_500 : 12_000);
    return () => window.clearInterval(t);
  }, [ler, andando]);
  useEffect(lerCodigo, [lerCodigo, prontas, aba]);
  const semCodigo = codigo && (!codigo.pasta || !codigo.aqui || !codigo.git || !codigo.guardado);
  return (
    <TelaColuna
      titulo={nome}
      subtitulo={codigo?.combinado.objetivo.split('\n')[0] ?? ''}
      topo={<Abas abas={ABAS} ativa={aba} aoTrocar={definirAba} rotulo="Partes do projeto" />}
      acao={<BotaoBorda onClick={aoVoltar}>Todos os projetos</BotaoBorda>}
    >
      {aba === 'entregas' && (
        <Entregas
          projeto={id} lista={lista} aoAbrirConversa={aoAbrirConversa}
          aoMudar={() => {
            ler();
            lerCodigo();
          }}
          impedimento={semCodigo ? (
            <div className="flex flex-col items-start" style={{ gap: 'var(--agd-campo-gap)' }}>
              <p className="text-text-primary" style={MIUDO}>{codigo.aqui ? 'Falta guardar a primeira versão no git antes de pedir uma entrega.' : 'O código deste projeto não está nesta máquina.'}</p>
              <Botao tipo="destaque" onClick={() => definirAba('codigo')}>Resolver</Botao>
            </div>
          ) : null}
        />
      )}
      {aba === 'rotinas' && <div className="cfg-painel"><CartaoAgendadas projeto={{ id, nome, confere: Boolean(codigo?.combinado.conferir.trim()) }} /></div>}
      {aba === 'arquivos' && <Arquivos id={id} aoPedir={ler} />}
      {aba === 'codigo' && codigo && <CodigoDoProjeto id={id} nome={nome} c={codigo} aoMudar={lerCodigo} aoIrGitHub={aoIrGitHub} />}
      {aba === 'conversas' && <Conversas id={id} aoAbrirConversa={aoAbrirConversa} />}
    </TelaColuna>
  );
}

// — O que espera ele —————————————————————————————————————————————————————————————————————————————————————
const TIPO: Record<Item['tipo'], string> = { cartao: 'Pede o seu ok', revisao: 'Pra rever', parada: 'Parou', proposta: 'Pra decidir', arena: 'Espera o seu voto' };

function PrecisaDeVoce({ itens, aoAbrir }: { itens: Item[]; aoAbrir: (i: Item) => void }) {
  return (
    <>
      {itens.map((i) => (
        <LinhaColuna key={`${i.tipo}-${i.id}`} aoClicar={() => aoAbrir(i)} rotulo={`${TIPO[i.tipo]}: ${i.titulo}`}>
          <div className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>{i.titulo}</div>
          <div className={`truncate ${i.tipo === 'parada' ? 'text-[var(--erro)]' : 'text-text-secondary'}`} style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}>
            {[TIPO[i.tipo], i.quem, i.desde ? hora(i.desde) : i.quando && quando(i.quando), i.detalhe].filter(Boolean).join(' · ')}
          </div>
        </LinhaColuna>
      ))}
    </>
  );
}

let ultimoAberto: { id: number; nome: string } | null = null; // volta pro mesmo projeto ao trocar de tela

export function Projetos({ aoAbrirConversa, aoIr }: { aoAbrirConversa: (id: number) => void; aoIr: (onde: 'agentes' | 'github') => void }) {
  // undefined = lendo; null = servidor fora.
  const [lista, definirLista] = useState<ProjetoResumo[] | null | undefined>(undefined);
  const [itens, definirItens] = useState<Item[]>([]);
  const [aberto, definirAberto] = useState(ultimoAberto);
  const [aba, definirAba] = useState<'projetos' | 'voce'>('projetos');
  const [novo, definirNovo] = useState(false);
  const abrir = (p: { id: number; nome: string } | null) => {
    ultimoAberto = p;
    definirAberto(p);
  };
  const ler = useCallback(() => {
    void projetos.resumo().then((r) => definirLista(naoDeu(r) ? null : r.projetos));
    void precisaDeVoce().then((r) => !naoDeu(r) && definirItens(r.itens));
  }, []);
  useEffect(() => {
    if (aberto) return;
    ler();
    const t = window.setInterval(ler, 5_000);
    return () => window.clearInterval(t);
  }, [ler, aberto]);
  const abas = useMemo(() => [{ id: 'projetos' as const, nome: 'Todos' }, { id: 'voce' as const, nome: itens.length ? `Precisa de você (${itens.length})` : 'Precisa de você' }], [itens.length]);

  if (aberto) return <UmProjeto key={aberto.id} {...aberto} aoVoltar={() => abrir(null)} aoAbrirConversa={aoAbrirConversa} aoIrGitHub={() => aoIr('github')} />;

  const abrirItem = (i: Item) => {
    if (i.tipo === 'arena') return aoIr('agentes');
    if (i.tipo === 'cartao') return typeof i.conversa === 'number' ? aoAbrirConversa(i.conversa) : undefined;
    const p = lista?.find((x) => x.id === i.projeto);
    if (p) abrir({ id: p.id, nome: p.nome });
  };
  const andando = lista?.reduce((n, p) => n + p.entregas.andando, 0) ?? 0;
  return (
    <TelaColuna
      titulo="Projetos"
      subtitulo={!lista ? '' : aba === 'voce' ? 'O que está parado esperando uma decisão sua, de todos os lugares do Solis' : andando ? `${andando} ${andando === 1 ? 'entrega andando' : 'entregas andando'}` : 'Peça algo num projeto: uma IA faz numa cópia, outra confere, e você aceita'}
      topo={<Abas abas={abas} ativa={aba} aoTrocar={definirAba} rotulo="Seções de Projetos" />}
      acao={lista && aba === 'projetos' && (
        <BotaoBorda onClick={() => definirNovo(true)}>
          <Icone nome="adicionar" tamanho={18} className="text-accent" tracoFixo="2" />
          Novo projeto
        </BotaoBorda>
      )}
      estado={
        lista === null ? <EstadoVazio icone="projetos" titulo="Servidor desligado" corpo={COMO_LIGAR} />
        : aba === 'voce' && itens.length === 0 && lista ? <EstadoVazio icone="tarefas" titulo="Nada esperando você" corpo="Quando algo precisar de uma decisão sua, aparece aqui." />
        : aba === 'projetos' && lista?.length === 0 && !novo ? <EstadoVazio icone="projetos" titulo="Nenhum projeto" corpo="Comece um do zero ou traga do GitHub." /> : undefined
      }
    >
      {aba === 'voce' ? <PrecisaDeVoce itens={itens} aoAbrir={abrirItem} /> : (
        <>
          {novo && (
            <LinhaColuna fixa>
              <NovoProjeto
                aoCancelar={() => definirNovo(false)} aoIrGitHub={() => aoIr('github')}
                aoCriar={(id) => {
                  definirNovo(false);
                  void projetos.resumo().then((r) => {
                    if (naoDeu(r)) return;
                    definirLista(r.projetos);
                    const p = r.projetos.find((x) => x.id === id);
                    if (p) abrir({ id, nome: p.nome });
                  });
                }}
              />
            </LinhaColuna>
          )}
          {lista?.map((p) => (
            <LinhaColuna key={p.id} aoClicar={() => abrir({ id: p.id, nome: p.nome })} rotulo={`${p.nome}. ${contagem(p.entregas)}`}>
              <div className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>{p.nome}</div>
              <div className={`truncate ${p.entregas.rever ? 'text-accent' : 'text-text-secondary'}`} style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}>
                {contagem(p.entregas)}{p.objetivo ? <span className="text-text-secondary">{` · ${p.objetivo.split('\n')[0]}`}</span> : null}
              </div>
            </LinhaColuna>
          ))}
        </>
      )}
    </TelaColuna>
  );
}
