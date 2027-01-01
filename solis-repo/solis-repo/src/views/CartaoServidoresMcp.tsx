import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { Botao } from '../components/Controles';
import {
  COMO_LIGAR,
  conferirServidorMcp,
  entrarServidorMcp,
  lerServidorMcp,
  situacaoLoginMcp,
  listarServidoresMcp,
  removerServidorMcp,
  salvarServidorMcp,
  type FerramentasMcp,
  type ServidorMcp,
  type ServidorMcpInteiro,
} from '../servidor';
import { esquecerMcpQueFicaram, mcpQueFicaram, naoDeu } from '../projetos';

/** Configurações → Servidores MCP: ferramentas de fora (um servidor do Notion,
 *  do GitHub, um do Matheus) pros cérebros do Solis, como os servidores MCP do
 *  Claude Code (backend/solis/servidores_mcp.py). Cada um diz pra quem vale,
 *  como as skills; o que vale pro Claude vale também pros cérebros por API
 *  (Groq, Gemini..., pelo corpo do Solis: backend/solis/corpo.py). O que só lê
 *  é livre e o resto pede cartão; no GPT, só o que lê roda. O texto dizia "pro
 *  Claude e pro GPT"; atualizado a pedido do Matheus e aprovado pelos prints
 *  nos 3 temas e 2 navs (19/11/2026).
 *
 *  Aprovado pelo Matheus em 15/11/2026 nos 3 temas e 2 navs — desenho próprio:
 *  o cartão e as linhas do de Cérebros (layout.configuracoes.cerebros), os
 *  grupos e o formulário das Skills (--skl-*, --agd-*, --mac-*). Medida nova em
 *  layout.configuracoes.mcp. */

const CAMPO =
  'bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';

type Para = ServidorMcpInteiro['para'];
const PARA: [string, Para, string][] = [
  ['os-dois', ['claude', 'codex'], 'Todos os cérebros'],
  ['claude', ['claude'], 'Todos, menos o GPT'],
  ['codex', ['codex'], 'Só o GPT (Codex)'],
];
const chaveDe = (para: Para) => (para.length === 2 ? 'os-dois' : para[0]);
const paraQuem = (para: Para) => PARA.find(([c]) => c === chaveDe(para))?.[2] ?? '';

/** Depois de uma mudança de máquina (backend/solis/mala.py): os que não serviram na casa nova, e por quê. */
function FicaramPraTras() {
  const [ficaram, definir] = useState<{ nome: string; porque: string }[]>([]);
  useEffect(() => void mcpQueFicaram().then((r) => !naoDeu(r) && definir(r.ficaram ?? [])), []);
  if (!ficaram.length) return null;
  return (
    <div className="border-t border-divider text-text-secondary" style={{ marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)', fontSize: 'var(--cfg-dica)' }}>
      <p>Na mudança de máquina, estes não vieram:</p>
      <ul className="list-disc" style={{ paddingLeft: '1.4em', marginBlock: 6 }}>
        {ficaram.map((f) => <li key={f.nome}>{`${f.nome}: ${f.porque}`}</li>)}
      </ul>
      <Acao onClick={() => void esquecerMcpQueFicaram().then(() => definir([]))}>Entendi</Acao>
    </div>
  );
}

function Acao({ children, onClick, perigo }: { children: string; onClick: () => void; perigo?: boolean }) {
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

/** O servidor pede login (OAuth): a conferida voltou 401/403, ou o login venceu
 *  (backend/solis/servidores_mcp.py, _motivo). Aí a linha mostra "Entrar". */
const pedeLogin = (s: ServidorMcp) =>
  s.tipo === 'endereco' && s.editavel && !!s.ferramentas?.erro && /login|chave \(40[13]\)|\(40[13]\)/.test(s.ferramentas.erro);

function estadoDe(f: FerramentasMcp | null | undefined, conferindo: boolean): string {
  if (conferindo) return 'Vendo as ferramentas…';
  if (!f) return 'Ainda não conferido.';
  if (f.erro) return `Não respondeu: ${f.erro}`;
  const n = `${f.total} ${f.total === 1 ? 'ferramenta' : 'ferramentas'}`;
  return f.so_leem ? `${n}, ${f.so_leem} só ${f.so_leem === 1 ? 'lê' : 'leem'}` : n;
}

/** Os endereços oficiais dos serviços que ele usa: ligados por aqui, valem pra qualquer cérebro,
 *  e não só pro Claude (os Conectores vêm da conta do claude.ai). Preenchem o formulário; o login
 *  é na página do serviço. Conferir no notebook: a nuvem não alcança esses endereços. */
const PRONTOS: [string, string, string][] = [
  ['Notion', 'notion', 'https://mcp.notion.com/mcp'],
  ['Canva', 'canva', 'https://mcp.canva.com/mcp'],
  ['Supabase', 'supabase', 'https://mcp.supabase.com/mcp'],
  ['Vercel', 'vercel', 'https://mcp.vercel.com'],
  ['Figma', 'figma', 'https://mcp.figma.com/mcp'],
];

function Formulario({
  inicial,
  aoSalvar,
  aoCancelar,
}: {
  inicial?: ServidorMcpInteiro;
  aoSalvar: (s: ServidorMcp) => void;
  aoCancelar: () => void;
}) {
  const [nome, definirNome] = useState(inicial?.nome ?? '');
  const [tipo, definirTipo] = useState<'comando' | 'endereco'>(inicial?.tipo ?? 'comando');
  const [comando, definirComando] = useState(inicial?.comando ?? '');
  const [url, definirUrl] = useState(inicial?.url ?? '');
  const [variaveis, definirVariaveis] = useState(inicial?.variaveis ?? '');
  const [para, definirPara] = useState<Para>(inicial?.para ?? ['claude', 'codex']);
  const [salvando, definirSalvando] = useState(false);
  const [erro, definirErro] = useState('');

  const salvar = async () => {
    definirSalvando(true);
    definirErro('');
    const r = await salvarServidorMcp({ nome: nome.trim(), tipo, comando, url, variaveis, para }, inicial?.nome);
    definirSalvando(false);
    if ('erro' in r) definirErro(r.erro);
    else aoSalvar(r);
  };

  const texto: CSSProperties = {
    fontSize: 'var(--cfg-rotulo)',
    borderRadius: 'var(--mac-campo-raio)',
    padding: 'var(--mac-campo-py) var(--mac-campo-px)',
    maxWidth: 'var(--cer-texto-max)',
  };
  const codigo: CSSProperties = { ...texto, fontSize: 'var(--cod-texto)' };
  const caixa = (largura: string): CSSProperties => ({
    height: 'var(--mac-botao-h)',
    borderRadius: 'var(--mac-campo-raio)',
    padding: '0 var(--mac-campo-px)',
    fontSize: 'var(--mac-botao-texto)',
    width: largura,
  });
  const pronto = nome.trim() && (tipo === 'comando' ? comando.trim() : url.trim());

  return (
    <div className="border-t border-divider" style={{ marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' }}>
      {!inicial && (
        <div className="flex items-center flex-wrap text-text-secondary" style={{ gap: 'var(--mac-botao-gap)', fontSize: 'var(--cfg-dica)', marginBottom: 'var(--agd-campo-gap)' }}>
          <span>Preencher com:</span>
          {PRONTOS.map(([rotulo, id, endereco]) => (
            <button
              key={id}
              type="button"
              className="hover:text-text-primary hover:underline"
              onClick={() => {
                definirNome(id);
                definirTipo('endereco');
                definirUrl(endereco);
              }}
            >
              {rotulo}
            </button>
          ))}
        </div>
      )}
      <input
        value={nome}
        onChange={(e) => definirNome(e.target.value)}
        placeholder="Nome — ex.: notion"
        aria-label="Nome do servidor"
        autoFocus
        className={`block w-full placeholder:text-text-placeholder ${CAMPO}`}
        style={texto}
      />
      {tipo === 'comando' ? (
        <input
          value={comando}
          onChange={(e) => definirComando(e.target.value)}
          placeholder="O comando que sobe o servidor — ex.: npx -y @notionhq/notion-mcp-server"
          aria-label="Comando"
          spellCheck={false}
          className={`block w-full font-mono placeholder:font-sans placeholder:text-text-placeholder ${CAMPO}`}
          style={{ ...codigo, marginTop: 'var(--agd-campo-gap)' }}
        />
      ) : (
        <input
          value={url}
          onChange={(e) => definirUrl(e.target.value)}
          placeholder="O endereço — ex.: https://mcp.exemplo.com/mcp"
          aria-label="Endereço"
          spellCheck={false}
          className={`block w-full font-mono placeholder:font-sans placeholder:text-text-placeholder ${CAMPO}`}
          style={{ ...codigo, marginTop: 'var(--agd-campo-gap)' }}
        />
      )}
      {/* Endereço: os cabeçalhos (a chave) no mesmo campo, no mesmo cofre (20/11/2026). */}
      <textarea
        value={variaveis}
        onChange={(e) => definirVariaveis(e.target.value)}
        placeholder={
          tipo === 'comando'
            ? 'Variáveis, se o servidor pedir — uma por linha: CHAVE=valor'
            : 'Cabeçalhos, se o servidor pedir — um por linha: Nome=valor (ex.: Authorization=Bearer sua-chave)'
        }
        aria-label={tipo === 'comando' ? 'Variáveis' : 'Cabeçalhos'}
        rows={2}
        spellCheck={false}
        className={`block w-full resize-y font-mono placeholder:font-sans placeholder:text-text-placeholder ${CAMPO}`}
        style={{ ...codigo, marginTop: 'var(--agd-campo-gap)', lineHeight: 1.5 }}
      />
      <div className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' }}>
        {tipo === 'comando'
          ? 'Uma chave de API fica no cofre do Solis, criptografada; o Claude Code e o Codex a recebem só na hora de ligar o servidor.'
          : 'A chave fica no cofre do Solis, criptografada, e só sai na hora de conectar. O Codex aceita só Authorization=Bearer.'}
      </div>
      <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        <select
          value={tipo}
          onChange={(e) => definirTipo(e.target.value as 'comando' | 'endereco')}
          aria-label="Tipo"
          className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
          style={caixa('var(--mcp-tipo-l)')}
        >
          <option value="comando">Comando no PC</option>
          <option value="endereco">Endereço na internet</option>
        </select>
        <select
          value={chaveDe(para)}
          onChange={(e) => definirPara(PARA.find(([c]) => c === e.target.value)?.[1] ?? ['claude', 'codex'])}
          aria-label="Pra quem"
          className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
          style={caixa('var(--skl-para-l)')}
        >
          {PARA.map(([c, , rot]) => (
            <option key={c} value={c}>{rot}</option>
          ))}
        </select>
        <Botao tipo="destaque" onClick={() => void salvar()} disabled={salvando || !pronto}>
          {salvando ? 'Salvando…' : inicial ? 'Salvar' : 'Adicionar'}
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

const GRUPOS: [ServidorMcp['origem'], string][] = [
  ['seu', 'Seus'],
  ['solis', 'Do Solis'],
  ['codex', 'Do Codex'],
];

export function CartaoServidoresMcp() {
  // undefined = lendo; null = servidor fora.
  const [lista, definirLista] = useState<ServidorMcp[] | null | undefined>(undefined);
  const [editando, definirEditando] = useState<'novo' | ServidorMcpInteiro | null>(null);
  const [removendo, definirRemovendo] = useState<string | null>(null);
  const [conferindo, definirConferindo] = useState<Set<string>>(new Set());
  const [erro, definirErro] = useState('');
  // O login (OAuth) de cada servidor: 'esperando' enquanto ele entra no navegador, ou o erro.
  const [entrando, definirEntrando] = useState<Record<string, string>>({});
  const vistos = useRef<Set<string>>(new Set());

  const entrar = async (nome: string) => {
    definirEntrando((e) => ({ ...e, [nome]: 'esperando' }));
    const r = await entrarServidorMcp(nome);
    if ('erro' in r) {
      definirEntrando((e) => ({ ...e, [nome]: r.erro }));
      return;
    }
    // O Solis abriu a página de login no navegador: espera a volta (até 10 min).
    for (let i = 0; i < 300; i++) {
      await new Promise((ok) => setTimeout(ok, 2000));
      const s = await situacaoLoginMcp(nome);
      if (s?.estado === 'pronto') {
        definirEntrando(({ [nome]: _, ...resto }) => resto);
        vistos.current.add(nome);
        ler();
        await conferir(nome);
        return;
      }
      if (s?.estado === 'erro') {
        definirEntrando((e) => ({ ...e, [nome]: s.erro || 'o login não terminou' }));
        return;
      }
    }
    definirEntrando((e) => ({ ...e, [nome]: 'o login demorou demais' }));
  };

  const conferir = async (nome: string) => {
    definirConferindo((c) => new Set(c).add(nome));
    const f = await conferirServidorMcp(nome);
    definirConferindo((c) => {
      const n = new Set(c);
      n.delete(nome);
      return n;
    });
    if (f) definirLista((l) => l?.map((s) => (s.nome === nome ? { ...s, ferramentas: f } : s)));
  };

  const ler = () =>
    void listarServidoresMcp().then(async (l) => {
      definirLista(l);
      // Os nunca conferidos (os internos do Codex sobem com o ambiente dele: não),
      // um de cada vez: cada um sobe um processo.
      for (const s of l ?? []) {
        if (!s.ferramentas && s.origem !== 'codex' && !vistos.current.has(s.nome)) {
          vistos.current.add(s.nome);
          await conferir(s.nome);
        }
      }
    });
  useEffect(ler, []);

  const editar = async (nome: string) => {
    definirErro('');
    const s = await lerServidorMcp(nome);
    if (s) definirEditando(s);
    else definirErro('Não consegui abrir esse servidor agora.');
  };
  const remover = async (nome: string) => {
    definirRemovendo(null);
    if (await removerServidorMcp(nome)) definirLista((l) => l?.filter((s) => s.nome !== nome));
    else definirErro('Não consegui remover agora.');
  };
  const salvo = (s: ServidorMcp) => {
    definirEditando(null);
    vistos.current.delete(s.nome);
    ler();
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;
  const seus = lista?.filter((s) => s.origem === 'seu') ?? [];

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Servidores MCP</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        Ferramentas de fora, como um servidor do Notion, do GitHub ou um seu, pro Claude, o GPT e os cérebros por API
        (Groq, Gemini...). O que só lê é livre e o resto pede você antes; no GPT, só o que lê roda. Valem também no
        Claude Code e no Codex do terminal.
      </p>

      {lista === undefined && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Vendo…</p>}
      {lista === null && (
        <p className="text-text-secondary" style={{ ...dica, ...linha }}>
          Servidor do Solis desligado. {COMO_LIGAR}
        </p>
      )}

      {lista &&
        GRUPOS.map(([origem, titulo]) => {
          const doGrupo = lista.filter((s) => s.origem === origem);
          if (origem !== 'seu' && !doGrupo.length) return null;
          return (
            <div key={origem} style={{ marginTop: 'var(--cer-cartao-gap)' }}>
              <div className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>{titulo}</div>
              {doGrupo.map((s) => {
                if (editando && editando !== 'novo' && editando.nome === s.nome) {
                  return <Formulario key={s.nome} inicial={editando} aoCancelar={() => definirEditando(null)} aoSalvar={salvo} />;
                }
                const f = s.ferramentas;
                return (
                  <div key={s.nome} className="border-t border-divider" style={linha}>
                    <div className="text-text-primary truncate" style={{ fontSize: 'var(--cfg-rotulo)', maxWidth: 'var(--cer-texto-max)' }}>
                      {s.nome}
                    </div>
                    <div
                      className="text-text-secondary font-mono truncate"
                      title={s.comando || s.url}
                      style={{ ...dica, fontSize: 'var(--cod-texto)' }}
                    >
                      {s.comando || s.url}
                    </div>
                    <div className="flex items-center flex-wrap" style={{ gap: 'var(--agd-acoes-gap)', marginTop: 'var(--cfg-dica-top)' }}>
                      <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>
                        {paraQuem(s.para)}
                        {s.desligado_no_codex ? ' · desligado no Codex' : ''}
                        {s.login ? ' · pelo seu login' : ''}
                      </span>
                      {s.origem !== 'codex' &&
                        (entrando[s.nome] === 'esperando' ? (
                          <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>
                            Esperando o login no navegador…
                          </span>
                        ) : entrando[s.nome] ? (
                          <span className="text-[var(--erro)]" style={{ fontSize: 'var(--cfg-dica)' }}>
                            Não entrou: {entrando[s.nome]}
                          </span>
                        ) : (
                          <span
                            className={f?.erro && !conferindo.has(s.nome) ? 'text-[var(--erro)]' : 'text-text-secondary'}
                            style={{ fontSize: 'var(--cfg-dica)' }}
                          >
                            {estadoDe(f, conferindo.has(s.nome))}
                          </span>
                        ))}
                      {(pedeLogin(s) || (entrando[s.nome] && entrando[s.nome] !== 'esperando')) &&
                        entrando[s.nome] !== 'esperando' &&
                        !conferindo.has(s.nome) && (
                          <Acao onClick={() => void entrar(s.nome)}>{s.login ? 'Entrar de novo' : 'Entrar'}</Acao>
                        )}
                      {s.editavel &&
                        (removendo === s.nome ? (
                          <>
                            <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>Remover este servidor?</span>
                            <Acao perigo onClick={() => void remover(s.nome)}>Remover</Acao>
                            <Acao onClick={() => definirRemovendo(null)}>Cancelar</Acao>
                          </>
                        ) : (
                          <>
                            {!conferindo.has(s.nome) && <Acao onClick={() => void conferir(s.nome)}>Conferir</Acao>}
                            <Acao onClick={() => void editar(s.nome)}>Editar</Acao>
                            <Acao onClick={() => definirRemovendo(s.nome)}>Remover</Acao>
                          </>
                        ))}
                    </div>
                  </div>
                );
              })}
              {origem === 'seu' &&
                (editando === 'novo' ? (
                  <Formulario aoCancelar={() => definirEditando(null)} aoSalvar={salvo} />
                ) : (
                  <div className={seus.length ? 'border-t border-divider' : ''} style={seus.length ? linha : { marginTop: 'var(--cfg-dica-top)' }}>
                    {!seus.length && (
                      <p className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginBottom: 'var(--cer-linha-pad)', maxWidth: 'var(--cer-texto-max)' }}>
                        Nenhum ainda. O site de cada servidor diz o comando ou o endereço.
                      </p>
                    )}
                    <Botao tipo="destaque" onClick={() => definirEditando('novo')}>Novo servidor</Botao>
                  </div>
                ))}
            </div>
          );
        })}

      {erro && (
        <div className="text-[var(--erro)]" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}>
          {erro}
        </div>
      )}
      <FicaramPraTras />
    </section>
  );
}
