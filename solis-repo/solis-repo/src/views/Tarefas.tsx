import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { Botao } from '../components/Controles';
import { Icone } from '../components/icons';
import { EstadoVazio } from '../components/Tela';
import { BotaoBorda, GrupoColuna, TelaColuna } from '../components/TelaNova';
import { diaLocal, diasEntre, rotuloPrazo } from '../datas';
import {
  COMO_LIGAR,
  apagarTarefa,
  criarTarefa,
  listarTarefas,
  fecharPlano,
  lerPlanos,
  mudarTarefa,
  type CamposTarefa,
  type Plano,
  type Resultado,
  type Tarefa,
} from '../servidor';

/** Tarefas — agrupadas por prazo, não por projeto.
 *  Referência: referencias/telas/15-tarefas.png (a lista: grupos, caixa, texto,
 *  "de:" e o prazo à direita).
 *
 *  As tarefas vêm do servidor: criadas aqui ou tiradas da conversa ("me lembra de
 *  pagar a luz dia 15"). Feita hoje fica riscada no grupo dela até o dia virar.
 *
 *  Desenho próprio, aprovado pelo Matheus em 09/11/2026 (design/tarefas-validacao.png), no
 *  padrão já aprovado da Memória (layout.memoria.acoes): "Nova tarefa" no
 *  cabeçalho, como o "Adicionar fonte" do Conhecimento; editar e apagar no hover;
 *  edição no próprio item, com data e hora; apagar com Desfazer; os grupos
 *  "Atrasadas" e "Sem data", que a referência não tem. Medidas em layout.tarefas.
 *
 *  APROVADO pelos prints — visual novo (27/11/2026, layout.visualNovo.tela): a moldura das
 *  outras telas (a coluna da conversa, a linha com o hover arredondado, que aqui
 *  tem a divisória em cima), o "Nova tarefa" no botão do "Nova conversa", a
 *  caixa de marcar com a borda visível (--vn-inativo) e as ações flutuando à
 *  esquerda do prazo, sem apertar o texto. */

const DESFAZER_MS = 6000;

type NomeGrupo = 'Atrasadas' | 'Hoje' | 'Esta semana' | 'Depois' | 'Sem data';
const GRUPOS: NomeGrupo[] = ['Atrasadas', 'Hoje', 'Esta semana', 'Depois', 'Sem data'];

/** Em que grupo a tarefa cai. A semana vai até domingo; a feita hoje com prazo
 *  vencido fica em "Hoje" (foi hoje que ela saiu da frente). */
function grupoDe(t: Tarefa, hoje: string): NomeGrupo {
  if (!t.prazo) return 'Sem data';
  const dias = diasEntre(hoje, t.prazo);
  if (dias < 0) return t.feita ? 'Hoje' : 'Atrasadas';
  if (dias === 0) return 'Hoje';
  const [y, m, d] = hoje.split('-').map(Number);
  const ateDomingo = (7 - new Date(y, m - 1, d).getDay()) % 7;
  return dias <= ateDomingo ? 'Esta semana' : 'Depois';
}

/** Caixa de seleção desenhada aqui e não com <input type=checkbox>: o nativo não
 *  aceita cor de traço nem raio consistentes entre sistemas operacionais, e esta
 *  é uma interface que precisa parecer a mesma no Windows e no Mac. O papel de
 *  checkbox fica pelo role/aria-checked. */
function Caixa({ marcada }: { marcada: boolean }) {
  return (
    <span
      aria-hidden
      className={`shrink-0 flex items-center justify-center border ${marcada ? 'border-accent' : 'border-[var(--vn-inativo)]'}`}
      style={{ width: 26, height: 26, borderRadius: 7 }}
    >
      {marcada && (
        <svg viewBox="0 0 24 24" style={{ width: 16, height: 16 }} fill="none"
             stroke="var(--accent)" strokeWidth={2.6} strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 12.5 10 17.5 19 7" />
        </svg>
      )}
    </span>
  );
}

const CAMPO =
  'bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';

/** Texto, data e hora de uma tarefa — a nova e a que está sendo editada. Enter
 *  salva, Esc desiste. A hora só vale com data: sem dia, ela não diz nada. */
function Editor({
  inicial,
  aoSalvar,
  aoCancelar,
}: {
  inicial?: Tarefa;
  aoSalvar: (campos: CamposTarefa & { texto: string }) => Promise<boolean>;
  aoCancelar: () => void;
}) {
  const [texto, definirTexto] = useState(inicial?.texto ?? '');
  const [prazo, definirPrazo] = useState(inicial?.prazo ?? '');
  const [hora, definirHora] = useState(inicial?.hora ?? '');
  const [salvando, definirSalvando] = useState(false);
  const [falhou, definirFalhou] = useState(false);
  const campo = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const el = campo.current;
    if (el) {
      el.focus();
      el.setSelectionRange(el.value.length, el.value.length);
    }
  }, []);

  const salvar = async () => {
    if (!texto.trim() || salvando) return;
    definirSalvando(true);
    const ok = await aoSalvar({ texto: texto.trim(), prazo: prazo || null, hora: prazo && hora ? hora : null });
    definirSalvando(false);
    definirFalhou(!ok);
  };
  const teclas = (e: KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      salvar();
    } else if (e.key === 'Escape') aoCancelar();
  };
  const caixa = {
    height: 'var(--mac-botao-h)',
    borderRadius: 'var(--mac-campo-raio)',
    padding: '0 var(--mac-campo-px)',
    fontSize: 'var(--mac-botao-texto)',
  };

  return (
    <div className="flex-1" style={{ maxWidth: 'var(--mem-texto-max)' }}>
      <input
        ref={campo}
        value={texto}
        onChange={(e) => definirTexto(e.target.value)}
        onKeyDown={teclas}
        placeholder="O que precisa ser feito?"
        aria-label={inicial ? 'Texto da tarefa' : 'Nova tarefa'}
        className={`block w-full placeholder:text-text-placeholder ${CAMPO}`}
        style={{
          fontSize: 'var(--mem-item-texto)',
          lineHeight: 'var(--mem-item-lh)',
          borderRadius: 'var(--mac-campo-raio)',
          padding: 'var(--mac-campo-py) var(--mac-campo-px)',
          // O texto do campo cai na mesma coluna do texto das tarefas.
          marginLeft: 'calc(var(--mac-campo-px) * -1 - 1px)',
          marginTop: 'calc(var(--mac-campo-py) * -1 - 1px)',
        }}
      />
      <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        <input
          type="date"
          value={prazo}
          onChange={(e) => definirPrazo(e.target.value)}
          onKeyDown={teclas}
          aria-label="Prazo"
          className={`solis-data text-text-secondary ${CAMPO}`}
          style={{ ...caixa, width: 'var(--tf-data-l)' }}
        />
        <input
          type="time"
          value={hora}
          onChange={(e) => definirHora(e.target.value)}
          onKeyDown={teclas}
          disabled={!prazo}
          aria-label="Hora"
          className={`solis-data text-text-secondary disabled:opacity-40 ${CAMPO}`}
          style={{ ...caixa, width: 'var(--tf-hora-l)' }}
        />
        <Botao tipo="destaque" onClick={salvar} disabled={salvando || !texto.trim()}>
          {salvando ? 'Salvando…' : 'Salvar'}
        </Botao>
        <Botao onClick={aoCancelar}>Cancelar</Botao>
        {falhou && (
          <span className="text-[var(--erro)]" style={{ fontSize: 'var(--mem-origem)' }}>
            Não consegui salvar. O servidor do Solis está ligado?
          </span>
        )}
      </div>
    </div>
  );
}

function ItemTarefa({
  t,
  hoje,
  editando,
  plano,
  aoMarcar,
  aoEditar,
  aoSalvar,
  aoApagar,
  aoCancelar,
}: {
  t: Tarefa;
  /** O título do plano de que ela é um passo. */
  plano?: string;
  hoje: string;
  editando: boolean;
  aoMarcar: () => void;
  aoEditar: () => void;
  aoSalvar: (campos: CamposTarefa & { texto: string }) => Promise<boolean>;
  aoApagar: () => void;
  aoCancelar: () => void;
}) {
  const feita = !!t.feita;
  const atrasada = !feita && !!t.prazo && diasEntre(hoje, t.prazo) < 0;
  // Divisória EM CIMA de cada tarefa, como na referência: medida em y=218 (logo
  // abaixo do "HOJE"), 307 e 395, e nenhuma depois da última do grupo. A linha é
  // a das telas de lista (.vn-linha no index.css), na variante com a divisória em
  // cima (.vn-linha-topo).
  return (
    <li className="vn-linha vn-linha-topo group">
      <div className="vn-linha-corpo flex items-start gap-lg">
        <button
          type="button"
          role="checkbox"
          aria-checked={feita}
          aria-label={`${feita ? 'Desmarcar' : 'Marcar como feita'}: ${t.texto}`}
          onClick={aoMarcar}
          disabled={editando}
          className="shrink-0"
        >
          <Caixa marcada={feita} />
        </button>
        {editando ? (
          <Editor inicial={t} aoSalvar={aoSalvar} aoCancelar={aoCancelar} />
        ) : (
          <div className="flex-1" style={{ maxWidth: 'var(--mem-texto-max)' }}>
            <p
              className={feita ? 'text-text-secondary line-through' : 'text-text-primary'}
              style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}
            >
              {t.texto}
            </p>
            {(t.origem || t.conversa || t.privada || plano) && (
              <p
                className="text-text-secondary flex items-center"
                style={{ fontSize: 'var(--mem-origem)', marginTop: 'var(--mem-origem-top)', gap: 6 }}
              >
                {/* Privada: selada no banco e fora do que vai pra nuvem. */}
                {t.privada && (
                  <>
                    <Icone nome="cadeado" tamanho="var(--mac-cadeado)" />
                    <span>privada{t.conversa ? ' ·' : ''}</span>
                  </>
                )}
                {plano ? <span>plano: {plano}</span> : t.conversa && <span>de: {t.origem ?? 'uma conversa'}</span>}
              </p>
            )}
          </div>
        )}
        {/* O prazo na entrelinha do texto: fica na altura da primeira linha dele. */}
        <div
          className="ml-auto shrink-0 relative"
          style={{ lineHeight: 'calc(var(--mem-item-texto) * var(--mem-item-lh))' }}
        >
          {/* As ações só no hover ou no foco, como na Memória: a lista é pra ler.
              Elas flutuam à esquerda do prazo, sem tomar lugar (escondidas, não
              apertam o texto), com o fundo da linha com o véu. */}
          {!editando && (
            <span
              className="absolute flex opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity"
              style={{
                right: '100%',
                top: '50%',
                transform: 'translateY(-50%)',
                marginRight: t.prazo ? 'var(--mac-data-gap)' : 0,
                borderRadius: 'var(--mac-botao-raio)',
                background: 'linear-gradient(var(--mem-hover), var(--mem-hover)), var(--canvas)',
              }}
            >
              {(
                [
                  ['lapis', 'Editar', aoEditar],
                  ['lixeira', 'Apagar', aoApagar],
                ] as const
              ).map(([icone, rotulo, acao]) => (
                <button
                  key={rotulo}
                  type="button"
                  onClick={acao}
                  title={rotulo}
                  aria-label={`${rotulo}: ${t.texto}`}
                  className="flex items-center justify-center text-text-secondary hover:text-text-primary hover:bg-[var(--mem-hover-forte)]"
                  style={{ width: 'var(--mac-alvo)', height: 'var(--mac-alvo)', borderRadius: 'var(--mac-botao-raio)' }}
                >
                  <Icone nome={icone} tamanho="var(--mac-icone)" />
                </button>
              ))}
            </span>
          )}
          {t.prazo && (
            <span
              className={`whitespace-nowrap ${atrasada ? 'text-[var(--erro)]' : 'text-text-secondary'}`}
              style={{ fontSize: 'var(--mem-data)' }}
            >
              {rotuloPrazo(t.prazo, t.hora, hoje)}
            </span>
          )}
        </div>
      </div>
    </li>
  );
}

/** Os planos abertos (backend/solis/planos.py), em cima dos grupos: o objetivo, quanto andou e o
 *  próximo passo. Os passos em si são tarefas e aparecem nos grupos por data. Fechar pede uma
 *  confirmação na própria linha; o que sobrou continua como tarefa. Desenho próprio, na linha das tarefas. */
function Planos({ planos, hoje, aoFechar }: { planos: Plano[]; hoje: string; aoFechar: (id: number) => void }) {
  const [fechando, definirFechando] = useState<number | null>(null);
  const dica = { fontSize: 'var(--mem-origem)', marginTop: 'var(--mem-origem-top)' } as const;
  return (
    <section aria-label="Planos">
      <GrupoColuna primeiro>Planos</GrupoColuna>
      <ul>
        {planos.map((p) => (
          <li key={p.id} className="vn-linha vn-linha-topo">
            <div className="vn-linha-corpo flex items-start gap-lg">
              <div className="flex-1" style={{ maxWidth: 'var(--mem-texto-max)' }}>
                <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>
                  {p.titulo}
                </p>
                {p.medida && <p className="text-text-secondary" style={dica}>Deu certo se: {p.medida}</p>}
                <p className="text-text-secondary" style={dica}>
                  {p.feitos} de {p.passos.length} {p.passos.length === 1 ? 'passo feito' : 'passos feitos'}
                  {p.atrasados > 0 && <span className="text-[var(--erro)]"> · {p.atrasados} {p.atrasados === 1 ? 'atrasado' : 'atrasados'}</span>}
                  {p.proximo ? ` · próximo: ${p.proximo.texto}` : ' · todos os passos feitos'}
                </p>
                <div className="flex items-center" style={{ ...dica, gap: 'var(--mac-botao-gap)' }}>
                  {fechando === p.id ? (
                    <>
                      <span className="text-text-secondary">Os passos que faltam continuam nas tarefas.</span>
                      <button type="button" className="text-accent" onClick={() => aoFechar(p.id)}>Fechar o plano</button>
                      <button type="button" className="text-text-secondary hover:text-text-primary" onClick={() => definirFechando(null)}>Cancelar</button>
                    </>
                  ) : (
                    <button
                      type="button"
                      aria-label={`Fechar o plano: ${p.titulo}`}
                      className="text-text-secondary hover:text-text-primary hover:underline"
                      onClick={() => definirFechando(p.id)}
                    >
                      Fechar
                    </button>
                  )}
                </div>
              </div>
              {p.prazo && (
                <span className="ml-auto shrink-0 whitespace-nowrap text-text-secondary" style={{ fontSize: 'var(--mem-data)', lineHeight: 'calc(var(--mem-item-texto) * var(--mem-item-lh))' }}>
                  até {rotuloPrazo(p.prazo, null, hoje)}
                </span>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Tarefas() {
  const [resultado, definirResultado] = useState<Resultado<Tarefa[]> | null>(null);
  const [editando, definirEditando] = useState<number | 'nova' | null>(null);
  const [apagada, definirApagada] = useState<Tarefa | null>(null);
  const pendente = useRef<{ id: number; espera: number } | null>(null);
  const hoje = diaLocal();
  // Os planos andam quando uma tarefa muda: relidos junto com a lista.
  const [planos, definirPlanos] = useState<Plano[]>([]);
  const marca = resultado?.estado === 'ok' ? resultado.dados.map((t) => `${t.id}${t.feita ?? ''}${t.prazo ?? ''}${t.texto}`).join() : '';
  const lerOsPlanos = () => void lerPlanos().then(definirPlanos);
  useEffect(lerOsPlanos, [marca]);

  useEffect(() => {
    let vivo = true;
    listarTarefas().then((r) => vivo && definirResultado(r));
    return () => {
      vivo = false;
    };
  }, []);

  const trocar = (f: (ts: Tarefa[]) => Tarefa[]) =>
    definirResultado((r) => (r?.estado === 'ok' ? { ...r, dados: f(r.dados) } : r));

  // Apagar some da lista na hora, mas só vai pro servidor quando o Desfazer sai
  // da tela (ou outra é apagada, ou a tela fecha) — como o esquecer da Memória.
  const confirmarApagar = () => {
    if (!pendente.current) return;
    clearTimeout(pendente.current.espera);
    const id = pendente.current.id;
    pendente.current = null;
    apagarTarefa(id);
    trocar((ts) => ts.filter((x) => x.id !== id));
  };
  useEffect(() => () => confirmarApagar(), []);

  const apagar = (t: Tarefa) => {
    confirmarApagar();
    definirEditando(null);
    definirApagada(t);
    pendente.current = {
      id: t.id,
      espera: window.setTimeout(() => {
        confirmarApagar();
        definirApagada(null);
      }, DESFAZER_MS),
    };
  };
  const desfazer = () => {
    if (pendente.current) clearTimeout(pendente.current.espera);
    pendente.current = null;
    definirApagada(null);
  };

  // Marcar é otimista: a caixa responde no clique, e volta se o servidor falhar.
  const marcar = async (t: Tarefa) => {
    const marcada = { ...t, feita: t.feita ? null : new Date().toISOString() };
    trocar((ts) => ts.map((x) => (x.id === t.id ? marcada : x)));
    const nova = await mudarTarefa(t.id, { feita: !t.feita });
    trocar((ts) => ts.map((x) => (x.id === t.id ? (nova ?? t) : x)));
  };

  const salvar = async (t: Tarefa | null, campos: CamposTarefa & { texto: string }) => {
    const nova = t ? await mudarTarefa(t.id, campos) : await criarTarefa(campos);
    if (!nova) return false;
    trocar((ts) => (t ? ts.map((x) => (x.id === t.id ? nova : x)) : [...ts, nova]));
    definirEditando(null);
    return true;
  };

  const todas = (resultado?.estado === 'ok' ? resultado.dados : []).filter((t) => t.id !== apagada?.id);
  const abertas = todas.filter((t) => !t.feita);
  const atrasadas = abertas.filter((t) => grupoDe(t, hoje) === 'Atrasadas').length;
  const paraHoje = abertas.filter((t) => grupoDe(t, hoje) === 'Hoje').length;
  // Antes da resposta, nem contagem nem vazio: piscaria "Nenhuma tarefa".
  const subtitulo =
    resultado?.estado !== 'ok'
      ? ''
      : abertas.length === 0
        ? 'Nenhuma tarefa aberta'
        : [
            atrasadas ? `${atrasadas} ${atrasadas === 1 ? 'atrasada' : 'atrasadas'}` : null,
            `${paraHoje} para hoje`,
            `${abertas.length} ${abertas.length === 1 ? 'aberta' : 'abertas'}`,
          ]
            .filter(Boolean)
            .join(' · ');

  // Na ordem do servidor (prazo, hora, sem prazo por último) dentro de cada grupo.
  const grupos = GRUPOS.map((nome) => ({ nome, itens: todas.filter((t) => grupoDe(t, hoje) === nome) })).filter(
    (g) => g.itens.length,
  );

  return (
    <TelaColuna
      titulo="Tarefas"
      subtitulo={subtitulo}
      acao={
        resultado?.estado === 'ok' && (
          <BotaoBorda onClick={() => definirEditando('nova')}>
            <Icone nome="adicionar" tamanho={18} className="text-accent" tracoFixo="2" />
            Nova tarefa
          </BotaoBorda>
        )
      }
      sobre={
        apagada && (
          <div
            role="status"
            className="solis-aviso absolute left-1/2 -translate-x-1/2 flex items-center text-text-primary"
            style={{
              height: 'var(--mac-aviso-h)',
              padding: '0 var(--mac-aviso-px)',
              borderRadius: 'var(--mac-aviso-raio)',
              gap: 'var(--mac-aviso-px)',
              fontSize: 'var(--mac-botao-texto)',
              // Flutua sobre a lista: o fundo, a borda e a sombra da caixa de escrever.
              background: 'var(--vn-caixa-fundo)',
              border: '1px solid var(--vn-caixa-borda)',
              boxShadow: 'var(--vn-caixa-sombra)',
            }}
          >
            Tarefa apagada
            <button type="button" onClick={desfazer} className="text-accent" style={{ fontSize: 'var(--mac-botao-texto)' }}>
              Desfazer
            </button>
          </div>
        )
      }
      estado={
        resultado?.estado === 'sem-servidor' ? (
          <EstadoVazio
            icone="tarefas"
            titulo="Servidor do Solis desligado"
            corpo={'Sem ele, as tarefas não aparecem.\n' + COMO_LIGAR}
          />
        ) : resultado?.estado === 'ok' && todas.length === 0 && !planos.length && editando !== 'nova' ? (
          <EstadoVazio
            icone="tarefas"
            titulo="Nenhuma tarefa por aqui"
            corpo={'Diga ao Solis o que precisa fazer — "me lembra de pagar a luz dia 15" —\nou use Nova tarefa.'}
          />
        ) : undefined
      }
    >
      {editando === 'nova' && (
        <div className="vn-linha vn-linha-fixa">
          <div className="vn-linha-corpo flex items-start gap-lg">
            <Caixa marcada={false} />
            <Editor aoSalvar={(c) => salvar(null, c)} aoCancelar={() => definirEditando(null)} />
          </div>
        </div>
      )}
      {planos.length > 0 && (
        <Planos planos={planos} hoje={hoje} aoFechar={(id) => void fecharPlano(id).then(lerOsPlanos)} />
      )}
      {grupos.map((g, i) => (
        <section key={g.nome}>
          <GrupoColuna primeiro={i === 0 && editando !== 'nova' && !planos.length}>{g.nome}</GrupoColuna>
          <ul>
            {g.itens.map((t) => (
              <ItemTarefa
                key={t.id}
                t={t}
                hoje={hoje}
                editando={editando === t.id}
                plano={planos.find((p) => p.id === t.plano)?.titulo}
                aoMarcar={() => marcar(t)}
                aoEditar={() => definirEditando(t.id)}
                aoSalvar={(c) => salvar(t, c)}
                aoApagar={() => apagar(t)}
                aoCancelar={() => definirEditando(null)}
              />
            ))}
          </ul>
        </section>
      ))}

    </TelaColuna>
  );
}
