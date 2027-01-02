import { useEffect, useState, type CSSProperties } from 'react';
import { Botao, Interruptor } from '../components/Controles';
import { EscolhaCerebro } from '../components/EscolhaCerebro';
import {
  listarAgentes,
  type Agente,
  COMO_LIGAR,
  apagarAgendada,
  listarAgendadas,
  rodarAgendada,
  salvarAgendada,
  type Agendada,
  type Frequencia,
  type NovaAgendada,
} from '../servidor';
import { naoDeu, projetos, type ProjetoResumo } from '../projetos';

/** Configurações → Tarefas agendadas: um pedido que o Solis faz sozinho num
 *  horário, como as tarefas agendadas do Claude Desktop (backend/solis/agendadas.py).
 *  Na hora, o Solis abre uma conversa com o nome da tarefa e avisa no Windows.
 *  Sem escolha, vai primeiro pro Claude e, sem ele, pros outros cérebros (19/11/2026);
 *  desde 31/12/2026 cada tarefa pode ter o cérebro e o modelo dela (EscolhaCerebro). O
 *  texto dizia "o Claude" e virou "o Solis" a pedido do Matheus, aprovado
 *  pelos prints nos 3 temas e 2 navs (19/11/2026).
 *
 *  Aprovado pelo Matheus em 15/11/2026 nos 3 temas e 2 navs — desenho próprio:
 *  o cartão e as linhas do de Cérebros (layout.configuracoes.cerebros), as ações
 *  em texto como o "Ver de novo" dos Conectores, o interruptor da Aparência e
 *  os campos da edição de Tarefas/Agenda (--mac-*, --tf-*). Medidas novas em
 *  layout.configuracoes.agendadas.
 *
 *  Desde 02/01/2027 a tarefa pode ser de um projeto: cada vez vira uma entrega dele (backend/solis/ordens.py). Na
 *  página do projeto (aba Rotinas) é este mesmo cartão, só com as dele. PROVISÓRIO: desenho próprio. */

/** O projeto da página em que o cartão está; `confere`: ele tem um comando que confere. */
type DoProjeto = { id: number; nome: string; confere: boolean };

const CAMPO =
  'bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';

const FREQUENCIAS: [Frequencia, string][] = [
  ['diaria', 'Todo dia'],
  ['dias_uteis', 'Dias úteis'],
  ['semanal', 'Toda semana'],
  ['hora_em_hora', 'De hora em hora'],
  ['uma_vez', 'Uma vez'],
];
const DIAS = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'];
const MINUTOS = Array.from({ length: 12 }, (_, i) => String(i * 5).padStart(2, '0'));

const hoje = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

/** "hoje às 8:00", "amanhã às 8:00", "seg, 16/11 às 9:00". */
export function quando(iso: string): string {
  const d = new Date(iso);
  const h = `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`;
  const dia = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const agora = new Date();
  const hj = new Date(agora.getFullYear(), agora.getMonth(), agora.getDate()).getTime();
  const dias = Math.round((dia - hj) / 86_400_000);
  if (dias === 0) return `hoje às ${h}`;
  if (dias === 1) return `amanhã às ${h}`;
  if (dias === -1) return `ontem às ${h}`;
  const semana = d.toLocaleDateString('pt-BR', { weekday: 'short' }).replace('.', '');
  return `${semana}, ${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')} às ${h}`;
}

function Formulario({
  inicial,
  projeto: fixo,
  aoSalvar,
  aoCancelar,
}: {
  inicial?: Agendada;
  projeto?: DoProjeto;
  aoSalvar: (a: Agendada) => void;
  aoCancelar: () => void;
}) {
  const [nome, definirNome] = useState(inicial?.nome ?? '');
  const [pedido, definirPedido] = useState(inicial?.pedido ?? '');
  const [frequencia, definirFrequencia] = useState<Frequencia>(inicial?.frequencia ?? 'diaria');
  const [hora, definirHora] = useState(inicial?.hora ?? '08:00');
  const [dia, definirDia] = useState(inicial?.dia_semana ?? 0);
  const [data, definirData] = useState(inicial?.data ?? hoje());
  const [agente, definirAgente] = useState<number | null>(inicial?.agente?.id ?? null);
  const [agentes, definirAgentes] = useState<Agente[]>([]);
  useEffect(() => {
    void listarAgentes().then((l) => l && definirAgentes(l));
  }, []);
  const [cerebro, definirCerebro] = useState<string | null>(inicial?.cerebro ?? null);
  const [modelo, definirModelo] = useState<string | null>(inicial?.modelo ?? null);
  const [projeto, definirProjeto] = useState<number | null>(fixo?.id ?? inicial?.ordem?.projeto.id ?? null);
  const [quais, definirQuais] = useState<ProjetoResumo[]>([]);
  const [pronta, definirPronta] = useState(inicial?.ordem?.pronta_quando ?? '');
  const [soEm, definirSoEm] = useState(inicial?.ordem?.so_em ?? '');
  const [sozinha, definirSozinha] = useState(inicial?.ordem?.sozinha ?? false);
  useEffect(() => {
    if (!fixo) void projetos.resumo().then((r) => !naoDeu(r) && definirQuais(r.projetos));
  }, [fixo]);
  const [salvando, definirSalvando] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);

  const salvar = async () => {
    definirSalvando(true);
    definirErro(null);
    const dados: NovaAgendada = {
      nome,
      pedido,
      frequencia,
      hora,
      dia_semana: frequencia === 'semanal' ? dia : null,
      data: frequencia === 'uma_vez' ? data : null,
      agente,
      cerebro,
      modelo,
      projeto,
      ...(projeto === null ? {} : { pronta_quando: pronta, so_em: soEm, sozinha }),
      ativa: inicial ? inicial.ativa || frequencia === 'uma_vez' : true,
    };
    const r = await salvarAgendada(dados, inicial?.id);
    definirSalvando(false);
    if ('erro' in r) definirErro(r.erro);
    else aoSalvar(r);
  };

  const caixa: CSSProperties = {
    height: 'var(--mac-botao-h)',
    borderRadius: 'var(--mac-campo-raio)',
    padding: '0 var(--mac-campo-px)',
    fontSize: 'var(--mac-botao-texto)',
  };
  const texto: CSSProperties = {
    fontSize: 'var(--cfg-rotulo)',
    borderRadius: 'var(--mac-campo-raio)',
    padding: 'var(--mac-campo-py) var(--mac-campo-px)',
    maxWidth: 'var(--cer-texto-max)',
  };

  return (
    <div
      className="border-t border-divider"
      style={{ marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' }}
    >
      <input
        value={nome}
        onChange={(e) => definirNome(e.target.value)}
        placeholder="Nome da tarefa"
        aria-label="Nome da tarefa"
        autoFocus
        className={`block w-full placeholder:text-text-placeholder ${CAMPO}`}
        style={texto}
      />
      <textarea
        value={pedido}
        onChange={(e) => definirPedido(e.target.value)}
        placeholder={projeto === null ? 'O que o Solis deve fazer — ex.: resuma as notícias de tecnologia de hoje' : 'O que fazer no projeto — ex.: atualizar as dependências e consertar o que quebrar'}
        aria-label="O que o Solis deve fazer"
        rows={3}
        className={`block w-full resize-y placeholder:text-text-placeholder ${CAMPO}`}
        style={{ ...texto, marginTop: 'var(--agd-campo-gap)', lineHeight: 1.5 }}
      />
      <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        <select
          value={frequencia}
          onChange={(e) => definirFrequencia(e.target.value as Frequencia)}
          aria-label="Quando"
          className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
          style={{ ...caixa, width: 'var(--agd-freq-l)' }}
        >
          {FREQUENCIAS.map(([id, rot]) => (
            <option key={id} value={id}>{rot}</option>
          ))}
        </select>
        {frequencia === 'semanal' && (
          <select
            value={dia}
            onChange={(e) => definirDia(Number(e.target.value))}
            aria-label="Dia da semana"
            className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
            style={{ ...caixa, width: 'var(--tf-data-l)' }}
          >
            {DIAS.map((d, i) => (
              <option key={d} value={i}>{d}</option>
            ))}
          </select>
        )}
        {frequencia === 'uma_vez' && (
          <input
            type="date"
            value={data}
            min={hoje()}
            onChange={(e) => definirData(e.target.value)}
            aria-label="Dia"
            className={`solis-data text-text-secondary ${CAMPO}`}
            style={{ ...caixa, width: 'var(--tf-data-l)' }}
          />
        )}
        {frequencia === 'hora_em_hora' ? (
          <select
            value={hora.slice(3, 5)}
            onChange={(e) => definirHora(`00:${e.target.value}`)}
            aria-label="Minuto de cada hora"
            className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
            style={{ ...caixa, width: 'var(--agd-min-l)' }}
          >
            {(MINUTOS.includes(hora.slice(3, 5)) ? MINUTOS : [...MINUTOS, hora.slice(3, 5)].sort()).map((m) => (
              <option key={m} value={m}>aos {m} min</option>
            ))}
          </select>
        ) : (
          <input
            type="time"
            value={hora}
            onChange={(e) => definirHora(e.target.value)}
            aria-label="Hora"
            className={`solis-data text-text-secondary ${CAMPO}`}
            style={{ ...caixa, width: 'var(--tf-hora-l)' }}
          />
        )}
      </div>
      <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-gap)' }}>
        <select
          value={agente ?? ''}
          onChange={(e) => definirAgente(e.target.value ? Number(e.target.value) : null)}
          aria-label="Quem faz"
          className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
          style={{ ...caixa, width: 'var(--agd-freq-l)' }}
        >
          <option value="">{projeto === null ? 'Solis' : 'O agente de código'}</option>
          {agentes.map((a) => (
            <option key={a.id} value={a.id}>{a.cargo ? `${a.nome} · ${a.cargo}` : a.nome}</option>
          ))}
        </select>
        <EscolhaCerebro
          cerebro={cerebro}
          modelo={modelo}
          aoMudar={(c, m) => {
            definirCerebro(c);
            definirModelo(m);
          }}
          comAgente={agente !== null || projeto !== null}
          campo={CAMPO}
          caixa={caixa}
        />
        {!fixo && (quais.length > 0 || projeto !== null) && (
          <select
            value={projeto ?? ''}
            onChange={(e) => definirProjeto(e.target.value ? Number(e.target.value) : null)}
            aria-label="Onde"
            className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
            style={{ ...caixa, width: 'var(--agd-cerebro-l)', maxWidth: '100%' }}
          >
            <option value="">Numa conversa</option>
            {quais.map((p) => (
              <option key={p.id} value={p.id}>{`Uma entrega em ${p.nome}`}</option>
            ))}
          </select>
        )}
      </div>
      {projeto !== null && (
        <>
          <textarea
            value={pronta} onChange={(e) => definirPronta(e.target.value)} rows={2} aria-label="Está pronta quando" placeholder="Está pronta quando… (é o que a outra IA confere)"
            className={`block w-full resize-y placeholder:text-text-placeholder ${CAMPO}`} style={{ ...texto, marginTop: 'var(--mac-botao-gap)', lineHeight: 1.5 }}
          />
          <input
            value={soEm} onChange={(e) => definirSoEm(e.target.value)} maxLength={400} aria-label="Só pode mexer em" placeholder="Só pode mexer em: docs/, *.md (vazio: no projeto inteiro)"
            className={`block w-full placeholder:text-text-placeholder ${CAMPO}`} style={{ ...texto, marginTop: 'var(--agd-campo-gap)' }}
          />
          <div className="flex items-start justify-between" style={{ gap: 'var(--cer-controles-gap)', marginTop: 'var(--mac-botao-top)', maxWidth: 'var(--cer-texto-max)' }}>
            <div className="min-w-0">
              <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>Pode entrar no projeto sozinha</div>
              <p className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', textWrap: 'pretty' }}>
                {fixo && !fixo.confere
                  ? 'Precisa de um comando que confere, na aba Código: sem ele, ninguém prova que o projeto continua funcionando.'
                  : 'Só entra se o comando do projeto passar, outra IA aprovar e nada for apagado nem mexer nos testes. Na dúvida, ela espera você. O que entrou aparece no resumo do dia, e dá pra desfazer.'}
              </p>
            </div>
            <Interruptor ligado={sozinha} rotulo="Pode entrar no projeto sozinha" aoTrocar={fixo && !fixo.confere && !sozinha ? undefined : definirSozinha} />
          </div>
        </>
      )}
      <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        <Botao tipo="destaque" onClick={salvar} disabled={salvando || !nome.trim() || !pedido.trim() || !hora}>
          {salvando ? 'Salvando…' : inicial ? 'Salvar' : 'Agendar'}
        </Botao>
        <Botao onClick={aoCancelar}>Cancelar</Botao>
      </div>
      {erro && (
        <div className="text-[var(--erro)]" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}>
          {erro}
        </div>
      )}
    </div>
  );
}

export function Acao({ children, onClick, perigo }: { children: string; onClick: () => void; perigo?: boolean }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`${perigo ? 'text-[var(--erro)]' : 'text-text-secondary hover:text-text-primary'} hover:underline`}
      style={{ fontSize: 'var(--cfg-dica)' }}
    >
      {children}
    </button>
  );
}

/** O fim que a última teve, pra linha de uma rotina. */
function comoFoi(u: NonNullable<Agendada['ordem']>['ultima']): string {
  if (!u) return '';
  if (u.fim) return u.fim === 'sozinha' ? ', entrou sozinha' : ', não havia nada pra mudar';
  return { revisao: ', espera você rever', parada: ', parou', pronta: ', você aceitou', descartada: ', você descartou' }[u.estado] ?? ', andando';
}

export function CartaoAgendadas({ aoAbrirConversa, projeto }: { aoAbrirConversa?: (id: number) => void; projeto?: DoProjeto }) {
  // undefined = lendo; null = servidor fora.
  const [todas, definirLista] = useState<Agendada[] | null | undefined>(undefined);
  const lista = projeto ? todas?.filter((a) => a.ordem?.projeto.id === projeto.id) ?? (todas as null | undefined) : todas;
  // 'nova', o id em edição, ou null.
  const [editando, definirEditando] = useState<'nova' | number | null>(null);
  const [apagando, definirApagando] = useState<number | null>(null);
  // As que o Matheus mandou rodar agora: a conversa onde o Solis está respondendo.
  const [rodando, definirRodando] = useState<Record<number, number>>({});
  const [aviso, definirAviso] = useState<Record<number, string>>({});

  const ler = () => void listarAgendadas().then(definirLista);
  useEffect(() => {
    ler();
    // A última vez muda sozinha (o relógio do servidor): relê de tempo em tempo.
    const t = window.setInterval(ler, 15_000);
    return () => window.clearInterval(t);
  }, []);

  const trocar = async (a: Agendada, ativa: boolean) => {
    definirLista((l) => l?.map((x) => (x.id === a.id ? { ...x, ativa } : x)));
    const { agente: _, cerebro: __, modelo: ___, ordem: ____, ...resto } = a; // sem o campo, quem faz e o projeto não mudam
    const r = await salvarAgendada({ ...resto, ativa }, a.id);
    if ('erro' in r) ler();
    else definirLista((l) => l?.map((x) => (x.id === a.id ? r : x)));
  };

  const rodar = async (a: Agendada) => {
    const r = await rodarAgendada(a.id);
    if (r === null) return;
    if (r === 'ja_aberta') definirAviso((x) => ({ ...x, [a.id]: 'A da vez passada ainda está aberta. Resolva ela primeiro.' }));
    else if (r.conversa === null) definirAviso((x) => ({ ...x, [a.id]: 'Virou uma entrega.' }));
    else definirRodando((x) => ({ ...x, [a.id]: r.conversa as number }));
    if (a.ordem) ler();
  };

  const apagar = async (id: number) => {
    definirApagando(null);
    if (await apagarAgendada(id)) definirLista((l) => l?.filter((x) => x.id !== id));
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;

  return (
    <section className="cfg-cartao">
      {projeto ? (
        <p className="text-text-secondary" style={{ ...dica, marginTop: 0, textWrap: 'pretty' }}>
          O que se repete neste projeto. Na hora marcada, vira uma entrega como as outras: uma IA faz numa cópia separada e outra confere. Se não houver nada pra mudar, ela fecha sem chamar você.
        </p>
      ) : (
        <>
          <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Tarefas agendadas</h2>
          <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
            O Solis faz um pedido sozinho no horário marcado: abre uma conversa com o nome da tarefa e avisa no
            Windows quando acaba. Só roda com o Solis aberto; o que precisar da sua aprovação espera você ver.
          </p>
        </>
      )}

      {lista === undefined && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Vendo…</p>}
      {lista === null && (
        <p className="text-text-secondary" style={{ ...dica, ...linha }}>
          Servidor do Solis desligado. {COMO_LIGAR}
        </p>
      )}

      {lista?.map((a) =>
        editando === a.id ? (
          <Formulario
            key={a.id}
            inicial={a}
            projeto={projeto}
            aoCancelar={() => definirEditando(null)}
            aoSalvar={(r) => {
              definirEditando(null);
              definirLista((l) => l?.map((x) => (x.id === r.id ? r : x)));
            }}
          />
        ) : (
          <div
            key={a.id}
            className="flex items-center justify-between border-t border-divider"
            style={{ ...linha, gap: 'var(--cer-controles-gap)' }}
          >
            <div className="min-w-0">
              <div className="text-text-primary truncate" style={{ fontSize: 'var(--cfg-rotulo)', maxWidth: 'var(--cer-texto-max)' }}>
                {a.nome}
              </div>
              <div className="text-text-secondary" style={dica}>
                {a.descricao}
                {a.ordem && !projeto && ` · entrega em ${a.ordem.projeto.nome}`}
                {a.ordem?.sozinha && ' · entra sozinha'}
                {a.ordem?.so_em && ` · só em ${a.ordem.so_em}`}
                {a.agente && ` · ${a.agente.nome}`}
                {a.escolha && ` · ${a.escolha}`}
                {a.ativa && a.proxima && ` · próxima ${quando(a.proxima)}`}
                {!a.ativa && (a.frequencia === 'uma_vez' && a.ultima ? ' · já rodou' : ' · desligada')}
              </div>
              <div className="flex items-center flex-wrap" style={{ gap: 'var(--agd-acoes-gap)', marginTop: 'var(--cfg-dica-top)' }}>
                {apagando === a.id ? (
                  <>
                    <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>Apagar esta tarefa?</span>
                    <Acao perigo onClick={() => void apagar(a.id)}>Apagar</Acao>
                    <Acao onClick={() => definirApagando(null)}>Cancelar</Acao>
                  </>
                ) : (
                  <>
                    {rodando[a.id] !== undefined ? (
                      <Acao onClick={() => aoAbrirConversa?.(rodando[a.id])}>Rodando… ver a conversa</Acao>
                    ) : (
                      <Acao onClick={() => void rodar(a)}>Rodar agora</Acao>
                    )}
                    {a.ordem && a.ultima && (
                      <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>
                        {`Última: ${quando(a.ultima)}${a.fez ? `, com ${a.fez}` : ''}${comoFoi(a.ordem.ultima)}`}
                      </span>
                    )}
                    {a.ultima && a.ultima_conversa !== null && rodando[a.id] === undefined && (
                      <Acao onClick={() => aoAbrirConversa?.(a.ultima_conversa as number)}>
                        {`Última: ${quando(a.ultima)}${a.fez ? `, com ${a.fez}` : ''}`}
                      </Acao>
                    )}
                    <Acao onClick={() => definirEditando(a.id)}>Editar</Acao>
                    <Acao onClick={() => definirApagando(a.id)}>Apagar</Acao>
                  </>
                )}
              </div>
              {aviso[a.id] && <p role="status" className="text-text-primary" style={dica}>{aviso[a.id]}</p>}
            </div>
            <Interruptor
              ligado={a.ativa}
              rotulo={`Ligar ${a.nome}`}
              aoTrocar={a.frequencia === 'uma_vez' && !a.proxima && !a.ativa ? undefined : (v) => void trocar(a, v)}
            />
          </div>
        ),
      )}

      {lista && editando === 'nova' && (
        <Formulario
          projeto={projeto}
          aoCancelar={() => definirEditando(null)}
          aoSalvar={(r) => {
            definirEditando(null);
            definirLista((l) => [...(l ?? []), r]);
          }}
        />
      )}
      {lista && editando !== 'nova' && (
        <div className={lista.length ? 'border-t border-divider' : ''} style={linha}>
          {lista.length === 0 && (
            <p className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginBottom: 'var(--cer-linha-pad)' }}>
              {projeto
                ? 'Nenhuma ainda. Você também pode pedir na conversa: "toda segunda, atualiza as dependências da loja".'
                : 'Nenhuma ainda. Você também pode pedir na conversa: "todo dia às 8, me resuma as notícias".'}
            </p>
          )}
          <Botao tipo="destaque" onClick={() => definirEditando('nova')}>{projeto ? 'Nova rotina' : 'Nova tarefa'}</Botao>
        </div>
      )}
    </section>
  );
}
