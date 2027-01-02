import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react';
import { Botao } from '../components/Controles';
import { Icone } from '../components/icons';
import { tempoDeTrabalho } from '../datas';
import { tokens } from './CartaoConsumo';
import { enderecoDaPrevia, entregas, fotoDaEntrega, naoDeu, type ArquivoEntrega, type Comentario, type Entrega, type EntregaInteira } from '../projetos';

/** Uma entrega aberta: o pedido, como foi conferida, os arquivos com o diff e a revisão dele.
 *
 *  Na revisão, um clique numa linha do diff abre um comentário, e todos voltam juntos pra quem fez, com o arquivo e a linha
 *  (a ideia é do Vibe Kanban e do Paradev: docs/HARNESS.md). Quando o projeto tem uma página pronta, dá pra ver ali mesmo, e
 *  apontar nela o que mudar. Com a entrega andando, um recado chega na hora em quem está fazendo.
 *
 *  PROVISÓRIO — desenho próprio, na moldura do visual novo; sem prints pra aprovação (29/11/2026). */

export const CAMPO =
  'bg-transparent outline-none text-text-primary placeholder:text-text-placeholder border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';
export const TEXTO: CSSProperties = {
  fontSize: 'var(--cfg-rotulo)',
  lineHeight: 1.5,
  borderRadius: 'var(--mac-campo-raio)',
  padding: 'var(--mac-campo-py) var(--mac-campo-px)',
};
export const MIUDO: CSSProperties = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 };

export const CEREBROS: Record<string, string> = { claude: 'Claude', codex: 'Codex', groq: 'Groq', openrouter: 'OpenRouter', gemini: 'Gemini', local: 'o modelo do PC' };
const cerebro = (c: string | null) => (c ? CEREBROS[c] ?? c : 'a IA');

/** O diff de um arquivo, com o número da linha de hoje. Clicar numa linha comenta nela. */
export function DiffDaEntrega({ texto, arquivo, comentarios, aoComentar, botao = 'Comentar', rotulo, altura = 460 }: {
  texto: string;
  arquivo: string;
  comentarios: Comentario[];
  /** Sem ela, o diff é só de ler. */
  aoComentar?: (linha: number, texto: string) => void;
  botao?: string;
  rotulo?: string;
  altura?: number;
}) {
  const [aberta, definirAberta] = useState<number | null>(null);
  const [rascunho, definirRascunho] = useState('');
  let n = 0;
  const linhas = texto
    .replace(/\n$/, '')
    .split('\n')
    .filter((l) => !/^(diff --git|index |--- |\+\+\+ |new file mode|deleted file mode|similarity|rename )/.test(l))
    .map((l) => {
      const pulo = /^@@ -\d+(?:,\d+)? \+(\d+)/.exec(l);
      if (pulo) {
        n = Number(pulo[1]) - 1;
        return { l: '⋯', tipo: 'meta', n: null };
      }
      if (l.startsWith('-')) return { l, tipo: 'menos', n: null };
      if (l.startsWith('\\') || l.startsWith('…')) return { l, tipo: 'meta', n: null };
      n += 1;
      return { l, tipo: l.startsWith('+') ? 'mais' : 'igual', n };
    })
    .filter((x, i) => i > 0 || x.l !== '⋯');
  const guardar = () => {
    if (aberta !== null && rascunho.trim()) aoComentar?.(aberta, rascunho.trim());
    definirAberta(null);
    definirRascunho('');
  };
  return (
    <div
      aria-label={rotulo ?? `O que muda em ${arquivo}`} className="font-mono overflow-auto"
      style={{ fontSize: 'var(--cod-texto)', lineHeight: 1.55, maxHeight: altura, padding: '8px 0', borderRadius: 'var(--cod-raio)', background: 'var(--mem-hover-forte)' }}
    >
      <div style={{ minWidth: 'max-content' }}>
        {linhas.map((x, i) => {
          const dela = comentarios.filter((c) => c.linha !== null && c.linha === x.n && x.tipo !== 'menos');
          const clica = aoComentar && x.n !== null;
          return (
            <div key={i}>
              <div
                role={clica ? 'button' : undefined} tabIndex={clica ? 0 : undefined}
                aria-label={clica ? `Comentar a linha ${x.n}` : undefined}
                onClick={clica ? () => { definirAberta(x.n); definirRascunho(''); } : undefined}
                onKeyDown={clica ? (e) => e.key === 'Enter' && e.target === e.currentTarget && definirAberta(x.n) : undefined}
                className={clica ? 'cursor-pointer hover:bg-[var(--mem-hover)]' : undefined}
                style={{
                  display: 'flex', whiteSpace: 'pre',
                  color: x.tipo === 'mais' ? 'var(--code-string)' : x.tipo === 'menos' ? 'var(--erro)' : x.tipo === 'meta' ? 'var(--text-secondary)' : 'var(--text-primary)',
                  background: x.tipo === 'mais' ? 'color-mix(in srgb, var(--code-string) 12%, transparent)' : x.tipo === 'menos' ? 'color-mix(in srgb, var(--erro) 10%, transparent)' : undefined,
                }}
              >
                <span aria-hidden className="text-text-secondary select-none" style={{ width: 52, paddingRight: 12, textAlign: 'right', flexShrink: 0, opacity: 0.7 }}>
                  {x.n ?? ''}
                </span>
                <span style={{ paddingRight: 'var(--cod-px)' }}>{x.l || ' '}</span>
              </div>
              {dela.map((c, j) => (
                <p key={j} className="font-sans text-text-primary" style={{ ...MIUDO, padding: '6px 12px 6px 64px', borderLeft: '2px solid var(--accent)', whiteSpace: 'pre-wrap', maxWidth: 640 }}>
                  {c.texto}
                </p>
              ))}
              {aberta !== null && aberta === x.n && (
                <div className="font-sans flex flex-wrap items-center" style={{ gap: 8, padding: '8px 12px 8px 64px', maxWidth: 640 }}>
                  <textarea
                    autoFocus rows={2} value={rascunho} onChange={(e) => definirRascunho(e.target.value)} aria-label={`Comentário na linha ${x.n}`}
                    onKeyDown={(e) => {
                      if (e.key === 'Escape') definirAberta(null);
                      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) guardar();
                    }}
                    placeholder="O que mudar nesta linha" className={`w-full resize-y bg-canvas ${CAMPO}`} style={TEXTO}
                  />
                  <Botao tipo="destaque" onClick={guardar} disabled={!rascunho.trim()}>{botao}</Botao>
                  <Botao onClick={() => definirAberta(null)}>Cancelar</Botao>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

const COR: Record<string, string> = { M: 'var(--accent)', A: 'var(--code-string)', D: 'var(--erro)' };
const NOME: Record<string, string> = { M: 'mudou', A: 'novo', D: 'apagado' };

function Arquivo({ id, a, comentarios, aoComentar, primeiro }: {
  id: number;
  a: ArquivoEntrega;
  comentarios: Comentario[];
  aoComentar?: (linha: number, texto: string) => void;
  primeiro: boolean;
}) {
  const [aberto, definirAberto] = useState(primeiro && !a.binario && a.mais + a.menos < 200);
  const [diff, definirDiff] = useState<string | null>(null);
  useEffect(() => {
    if (!aberto || diff !== null || a.binario) return;
    void entregas.diff(id, a.caminho).then((r) => definirDiff(naoDeu(r) ? r.motivo : r.diff));
  }, [aberto, diff, a.binario, a.caminho, id]);
  return (
    <li className="border-t border-divider">
      <button
        type="button" aria-expanded={aberto} disabled={a.binario} onClick={() => definirAberto((x) => !x)}
        className="flex items-center w-full text-left enabled:hover:bg-[var(--mem-hover)]" style={{ gap: 10, padding: '9px 0' }}
      >
        <span className="font-mono shrink-0 text-center" title={NOME[a.status] ?? a.status} style={{ width: 14, fontSize: 'var(--cod-texto)', color: COR[a.status] ?? 'var(--text-secondary)' }}>
          {a.status}
        </span>
        <span className="font-mono text-text-primary truncate min-w-0 flex-1" title={a.caminho} style={{ fontSize: 'var(--cod-texto)' }}>{a.caminho}</span>
        {comentarios.length > 0 && <span className="text-accent shrink-0" style={MIUDO}>{comentarios.length === 1 ? '1 comentário' : `${comentarios.length} comentários`}</span>}
        <span className="shrink-0 font-mono" style={{ fontSize: 'var(--et-chip-texto)' }}>
          {a.binario ? <span className="text-text-secondary">binário</span> : (
            <>
              {a.mais > 0 && <span style={{ color: 'var(--code-string)' }}>+{a.mais}</span>}
              {a.menos > 0 && <span style={{ color: 'var(--erro)', marginLeft: 6 }}>−{a.menos}</span>}
            </>
          )}
        </span>
        <Icone nome="chevron" tamanho={14} className="text-text-secondary shrink-0" style={{ transform: aberto ? 'rotate(180deg)' : undefined }} />
      </button>
      {aberto && !a.binario && (
        <div style={{ paddingBottom: 12 }}>
          {diff === null
            ? <p className="text-text-secondary" style={MIUDO}>Lendo…</p>
            : <DiffDaEntrega texto={diff} arquivo={a.caminho} comentarios={comentarios} aoComentar={aoComentar} />}
        </div>
      )}
    </li>
  );
}

type Apontado = { pagina: string; elemento: string; rotulo: string };
const MARCAS: Record<string, string> = { button: 'o botão', a: 'o link', img: 'a imagem', input: 'o campo', textarea: 'o campo', p: 'o texto', h1: 'o título', h2: 'o título', h3: 'o título', li: 'o item', nav: 'o menu', video: 'o vídeo', svg: 'o desenho' };
const txt = (x: unknown, n: number) => (typeof x === 'string' ? x.replace(/\s+/g, ' ').trim().slice(0, n) : '');

/** A página do projeto, fechada numa caixa: ela não enxerga o Solis. Com `aoApontar`, ele clica num pedaço dela e diz o que mudar. */
export function Previa({ endereco, titulo, aoApontar, botao = 'Comentar' }: {
  endereco: string;
  titulo: string;
  aoApontar?: (pagina: string, elemento: string, texto: string) => void;
  botao?: string;
}) {
  const quadro = useRef<HTMLIFrameElement>(null);
  const [apontando, definirApontando] = useState<'nao' | 'pedindo' | 'sim' | 'fechada'>('nao');
  const [onde, definirOnde] = useState<Apontado | null>(null);
  const [texto, definirTexto] = useState('');
  const mandar = useCallback((ligado: boolean) => quadro.current?.contentWindow?.postMessage({ solis: 'apontar', ligado }, '*'), []);
  const largar = () => {
    mandar(false);
    definirApontando('nao');
    definirOnde(null);
    definirTexto('');
  };
  // O que vem da página é só texto pra mostrar: ela foi escrita por uma IA.
  useEffect(() => {
    const ouvir = (e: MessageEvent) => {
      if (e.source !== quadro.current?.contentWindow || !e.data || typeof e.data !== 'object') return;
      if (e.data.solis === 'apontando') definirApontando((a) => (a === 'pedindo' ? 'sim' : a));
      else if (e.data.solis === 'desistiu') definirApontando('nao');
      else if (e.data.solis === 'apontado') {
        const [marca, escrito] = [txt(e.data.marca, 20), txt(e.data.texto, 80)];
        definirApontando('nao');
        definirOnde({
          pagina: txt(e.data.pagina, 120) || 'index.html',
          elemento: `<${marca}>${escrito ? ` "${escrito}"` : ''} (${txt(e.data.seletor, 300)})`,
          rotulo: `${MARCAS[marca] ?? 'este pedaço'}${escrito ? ` “${escrito.slice(0, 48)}”` : ''}`,
        });
      }
    };
    window.addEventListener('message', ouvir);
    return () => window.removeEventListener('message', ouvir);
  }, []);
  useEffect(() => {
    if (apontando !== 'pedindo') return;
    mandar(true);
    const t = setTimeout(() => definirApontando('fechada'), 1500);
    return () => clearTimeout(t);
  }, [apontando, mandar]);
  const guardar = () => {
    if (!onde || !texto.trim()) return;
    aoApontar?.(onde.pagina, onde.elemento, texto.trim());
    largar();
  };
  const [largura, definirLargura] = useState<'toda' | 'celular'>('toda');
  const [vez, definirVez] = useState(0);
  const url = enderecoDaPrevia(endereco);
  return (
    <div>
      <div className="flex flex-wrap items-center" style={{ gap: 4, marginBottom: 8 }}>
        <Botao onClick={() => definirLargura((l) => (l === 'toda' ? 'celular' : 'toda'))}>{largura === 'toda' ? 'Ver como no celular' : 'Ver na largura toda'}</Botao>
        {aoApontar && (
          <Botao tipo={apontando === 'sim' ? 'destaque' : 'texto'} aria-pressed={apontando === 'sim'} onClick={() => (apontando === 'sim' || onde ? largar() : definirApontando('pedindo'))}>
            {apontando === 'sim' ? 'Clique no que mudar' : 'Apontar o que mudar'}
          </Botao>
        )}
        <Botao onClick={() => { largar(); definirVez((v) => v + 1); }}>Recarregar</Botao>
        <a href={url} target="_blank" rel="noreferrer" className="text-text-secondary hover:text-text-primary" style={{ fontSize: 'var(--mac-botao-texto)', padding: '0 var(--mac-botao-px)' }}>
          Abrir no navegador
        </a>
      </div>
      {apontando === 'fechada' && <p role="status" className="text-text-secondary" style={{ ...MIUDO, marginBottom: 8 }}>Esta página não deixa apontar. Escreva o que mudar.</p>}
      {onde && (
        <div className="flex flex-wrap items-center" style={{ gap: 8, marginBottom: 8 }}>
          <label className="w-full text-text-primary" style={MIUDO}>
            {`O que mudar n${onde.rotulo}`}
            <textarea
              autoFocus rows={2} value={texto} onChange={(e) => definirTexto(e.target.value)} className={`w-full resize-y ${CAMPO}`} style={{ ...TEXTO, marginTop: 6, display: 'block' }}
              onKeyDown={(e) => {
                if (e.key === 'Escape') largar();
                if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) guardar();
              }}
            />
          </label>
          <Botao tipo="destaque" onClick={guardar} disabled={!texto.trim()}>{botao}</Botao>
          <Botao onClick={largar}>Cancelar</Botao>
        </div>
      )}
      <iframe
        ref={quadro} key={vez} src={url} title={`A página de ${titulo}`} sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"
        style={{ width: largura === 'toda' ? '100%' : 390, maxWidth: '100%', height: 560, border: '1px solid var(--vn-caixa-borda)', borderRadius: 12, background: '#fff', display: 'block' }}
      />
    </div>
  );
}

/** Quem conferiu, o que passou e o que falta, sem dizer "pronto" do que ninguém viu. */
function Conferencia({ e }: { e: Entrega }) {
  const c = e.conferida;
  if (!c || (e.estado !== 'revisao' && e.estado !== 'pronta' && e.estado !== 'parada')) return null;
  const linhas: { ok: boolean | null; texto: string }[] = [];
  if (c.passou !== null && c.passou !== undefined) {
    linhas.push({ ok: c.passou, texto: c.passou ? 'Os testes do projeto passaram.' : c.ja_falhava ? 'Os testes do projeto falham, e já falhavam antes dela.' : 'Os testes do projeto falharam.' });
  }
  if (c.mudou === 0) linhas.push({ ok: false, texto: 'Nenhum arquivo mudou. A resposta está na conversa.' });
  else if (c.por === null) {
    if (!c.falta?.length) linhas.push({ ok: null, texto: 'Nenhuma IA conseguiu conferir: veja com mais calma.' });
  } else linhas.push({ ok: c.pronta, texto: `${cerebro(c.por)} conferiu${c.mesma ? ' (foi ela mesma quem fez, então vale menos)' : ''}: ${c.pronta ? 'faz o que foi pedido.' : 'ainda falta algo.'}` });
  if (c.so_disse) linhas.push({ ok: null, texto: 'Quem fez disse que testou, mas não rodou nem abriu nada: confira você.' });
  return (
    <div style={{ ...MIUDO }}>
      {linhas.map((l, i) => (
        <p key={i} style={{ color: l.ok === false ? 'var(--erro)' : 'var(--text-primary)' }}>{l.texto}</p>
      ))}
      {c.falta?.length > 0 && !c.pronta && (
        <ul className="text-text-secondary list-disc" style={{ paddingLeft: 18, marginTop: 4 }}>{c.falta.map((f, i) => <li key={i}>{f}</li>)}</ul>
      )}
    </div>
  );
}

export function EntregaAberta({ e, aoMudar, aoAbrirConversa }: { e: Entrega; aoMudar: () => void; aoAbrirConversa: (id: number) => void }) {
  const [inteira, definirInteira] = useState<EntregaInteira | null>(null);
  const [comentarios, definirComentarios] = useState<Comentario[]>([]);
  const [texto, definirTexto] = useState('');
  const [erro, definirErro] = useState<string | null>(null);
  const [fazendo, definirFazendo] = useState<string | null>(null);
  const [vendo, definirVendo] = useState(false);
  const [avisado, definirAvisado] = useState(false);
  const [descartando, definirDescartando] = useState(false);
  const [desfazendo, definirDesfazendo] = useState(false);
  const [motivo, definirMotivo] = useState('');
  const [pergunta, definirPergunta] = useState('');
  const [resposta, definirResposta] = useState<{ pergunta: string; resposta: string; por: string } | null>(null);
  const [editando, definirEditando] = useState<{ pedido: string; pronta_quando: string } | null>(null);

  const ler = useCallback(() => void entregas.ver(e.id).then((r) => !naoDeu(r) && definirInteira(r)), [e.id]);
  useEffect(ler, [ler, e.estado, e.atualizada]);

  const agir = async (nome: string, acao: () => Promise<unknown>) => {
    definirFazendo(nome);
    definirErro(null);
    const r = await acao();
    definirFazendo(null);
    if (naoDeu(r)) definirErro(r.motivo);
    else {
      definirComentarios([]);
      definirTexto('');
      definirDescartando(false);
      definirDesfazendo(false);
      definirEditando(null);
    }
    aoMudar();
    ler();
  };
  // Perguntar não muda nada nela: a resposta sai do que ficou registrado.
  const perguntar = async () => {
    const p = pergunta.trim();
    definirFazendo('perguntar');
    definirErro(null);
    const r = await entregas.perguntar(e.id, p);
    definirFazendo(null);
    if (naoDeu(r)) return definirErro(r.motivo);
    definirResposta({ pergunta: p, ...r });
    definirPergunta('');
  };
  const revendo = e.estado === 'revisao' || e.estado === 'parada';
  const andando = e.estado === 'fila' || e.estado === 'fazendo' || e.estado === 'esperando';
  const mudou = (inteira?.arquivos.length ?? 0) > 0;
  const temRecado = Boolean(texto.trim() || comentarios.length);

  return (
    <div className="flex flex-col" style={{ gap: 'var(--agd-campo-gap)', paddingBlock: 'var(--mem-item-pad-y)' }}>
      {editando ? (
        <>
          <textarea value={editando.pedido} rows={4} aria-label="O pedido" onChange={(x) => definirEditando({ ...editando, pedido: x.target.value })} className={`w-full resize-y ${CAMPO}`} style={TEXTO} />
          <textarea value={editando.pronta_quando} rows={3} aria-label="Está pronta quando" placeholder="Está pronta quando…" onChange={(x) => definirEditando({ ...editando, pronta_quando: x.target.value })} className={`w-full resize-y ${CAMPO}`} style={TEXTO} />
          <div className="flex" style={{ gap: 'var(--mac-botao-gap)' }}>
            <Botao tipo="destaque" disabled={!editando.pedido.trim()} onClick={() => void agir('salvar', () => entregas.mudar(e.id, editando))}>Salvar</Botao>
            <Botao onClick={() => definirEditando(null)}>Cancelar</Botao>
          </div>
        </>
      ) : (
        <>
          {e.pedido.trim() !== e.titulo && <p className="text-text-primary whitespace-pre-wrap" style={{ ...MIUDO, textWrap: 'pretty' }}>{e.pedido}</p>}
          {e.pronta_quando && <p className="text-text-secondary whitespace-pre-wrap" style={MIUDO}>{`Está pronta quando:\n${e.pronta_quando}`}</p>}
        </>
      )}
      {inteira && inteira.parecidas.length > 0 && (
        <div style={MIUDO}>
          <p className="text-text-primary">{inteira.parecidas.length === 1 ? 'Já houve uma parecida, e quem faz esta sabe disso:' : 'Já houve parecidas, e quem faz esta sabe disso:'}</p>
          <ul className="text-text-secondary list-disc" style={{ paddingLeft: 18, marginTop: 4 }}>
            {inteira.parecidas.map((p) => <li key={p.id}>{`${p.titulo}: ${p.houve}`}</li>)}
          </ul>
        </div>
      )}
      {e.estado === 'revisao' && e.ordem && e.motivo && <p className="text-text-primary" style={{ ...MIUDO, textWrap: 'pretty' }}>{`${e.motivo[0].toUpperCase()}${e.motivo.slice(1)}.`}</p>}
      <Conferencia e={e} />
      {e.conferida?.resumo && e.conferida.por && <p className="text-text-primary" style={{ ...MIUDO, textWrap: 'pretty' }}>{e.conferida.resumo}</p>}
      {!andando && inteira?.esforco && inteira.esforco.pedidos > 0 && (
        <p className="text-text-secondary" style={MIUDO}>
          {`Quem fez trabalhou ${tempoDeTrabalho(inteira.esforco.segundos)}. Com a conferência, ${inteira.esforco.tokens ? `${tokens(inteira.esforco.tokens)} em ` : ''}${inteira.esforco.pedidos} ${inteira.esforco.pedidos === 1 ? 'pedido' : 'pedidos'} às IAs.`}
        </p>
      )}

      {!vendo && inteira && inteira.fotos.length > 0 && (
        <div className="flex flex-wrap" style={{ gap: 12 }}>
          {inteira.fotos.map((f) => (
            <figure key={f} style={{ flex: '1 1 240px', minWidth: 0, maxWidth: 420 }}>
              <button type="button" onClick={() => definirVendo(true)} aria-label={`Abrir a página (a foto de ${f})`} className="block w-full cursor-pointer">
                <img
                  src={fotoDaEntrega(e.id, f, e.atualizada)} alt={f === 'antes' ? 'A página antes desta entrega' : 'A página depois desta entrega'}
                  className="w-full" style={{ border: '1px solid var(--vn-caixa-borda)', borderRadius: 12, display: 'block', aspectRatio: '1280 / 900', objectFit: 'cover', objectPosition: 'top' }}
                />
              </button>
              <figcaption className="text-text-secondary" style={{ ...MIUDO, marginTop: 4 }}>{f === 'antes' ? 'Antes' : 'Depois'}</figcaption>
            </figure>
          ))}
        </div>
      )}
      {inteira?.previa && (vendo
        ? (
          <Previa
            endereco={inteira.previa} titulo={e.titulo}
            aoApontar={revendo ? (pagina, elemento, t) => definirComentarios((cs) => [...cs, { arquivo: pagina, linha: null, elemento, texto: t }]) : undefined}
          />
        )
        : <div><Botao onClick={() => definirVendo(true)}>Ver a página</Botao></div>)}

      {mudou && inteira && (
        <ul aria-label="Os arquivos que mudaram">
          {inteira.arquivos.map((a, i) => (
            <Arquivo
              key={`${a.caminho}-${e.atualizada}`} id={e.id} a={a} primeiro={i === 0 && e.estado === 'revisao'} comentarios={comentarios.filter((c) => c.arquivo === a.caminho)}
              aoComentar={revendo ? (linha, t) => definirComentarios((cs) => [...cs, { arquivo: a.caminho, linha, texto: t }]) : undefined}
            />
          ))}
        </ul>
      )}

      {comentarios.some((c) => c.elemento) && (
        <ul aria-label="O que você apontou na página">
          {comentarios.map((c, i) => c.elemento && (
            <li key={i} className="flex items-start justify-between border-t border-divider" style={{ gap: 12, padding: '8px 0' }}>
              <p className="min-w-0" style={{ ...MIUDO, overflowWrap: 'anywhere' }}>
                <span className="text-text-primary">{c.texto}</span>
                <span className="block text-text-secondary">{c.elemento.replace(/ \([^()]*(?:\([^()]*\)[^()]*)*\)$/, '')}</span>
              </p>
              <Botao onClick={() => definirComentarios((cs) => cs.filter((_, j) => j !== i))}>Tirar</Botao>
            </li>
          ))}
        </ul>
      )}

      {andando && (
        <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
          <input
            value={texto} onChange={(x) => { definirTexto(x.target.value); definirAvisado(false); }} aria-label="Um recado pra quem está fazendo"
            onKeyDown={(x) => x.key === 'Enter' && texto.trim() && void agir('recado', () => entregas.recado(e.id, texto)).then(() => definirAvisado(true))}
            placeholder={e.estado === 'fazendo' ? 'Um recado: quem está fazendo lê agora e segue' : 'Acrescentar ao pedido'} className={`min-w-0 flex-1 ${CAMPO}`} style={TEXTO}
          />
          <Botao disabled={!texto.trim() || fazendo !== null} onClick={() => void agir('recado', () => entregas.recado(e.id, texto)).then(() => definirAvisado(true))}>Mandar</Botao>
          {avisado && !texto && !erro && <span role="status" className="text-text-secondary" style={MIUDO}>Entrou no pedido.</span>}
        </div>
      )}

      {revendo && (
        <textarea
          value={texto} rows={2} onChange={(x) => definirTexto(x.target.value)} aria-label="O que mudar"
          placeholder={mudou ? 'O que mudar, ou clique numa linha do código pra comentar nela' : 'O que fazer agora'} className={`w-full resize-y ${CAMPO}`} style={TEXTO}
        />
      )}
      {e.conversa !== null && !andando && (
        <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
          <input
            value={pergunta} maxLength={600} onChange={(x) => definirPergunta(x.target.value)} aria-label="Perguntar sobre esta entrega" placeholder="Perguntar: por que você fez assim?"
            onKeyDown={(x) => x.key === 'Enter' && pergunta.trim() && fazendo === null && void perguntar()} className={`min-w-0 flex-1 ${CAMPO}`} style={TEXTO}
          />
          <Botao disabled={!pergunta.trim() || fazendo !== null} onClick={() => void perguntar()}>{fazendo === 'perguntar' ? 'Lendo o registro…' : 'Perguntar'}</Botao>
          {resposta && (
            <div role="status" className="w-full" style={MIUDO}>
              <p className="text-text-secondary">{resposta.pergunta}</p>
              <p className="text-text-primary whitespace-pre-wrap" style={{ marginTop: 4, textWrap: 'pretty' }}>{resposta.resposta}</p>
              <p className="text-text-secondary" style={{ marginTop: 4 }}>{`${resposta.por}, pelo que ficou registrado.`}</p>
            </div>
          )}
        </div>
      )}
      {erro && <p role="alert" className="text-[var(--erro)]" style={MIUDO}>{erro}</p>}

      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
        {revendo && mudou && !temRecado && (
          <Botao tipo="destaque" disabled={fazendo !== null} onClick={() => void agir('aceitar', () => entregas.fazer(e.id, 'aceitar'))}>
            {fazendo === 'aceitar' ? 'Juntando ao projeto…' : 'Aceitar'}
          </Botao>
        )}
        {revendo && temRecado && (
          <Botao tipo="destaque" disabled={fazendo !== null} onClick={() => void agir('devolver', () => entregas.devolver(e.id, texto, comentarios))}>
            {comentarios.length ? `Devolver com ${comentarios.length === 1 ? '1 comentário' : `${comentarios.length} comentários`}` : 'Devolver'}
          </Botao>
        )}
        {(e.estado === 'proposta' || e.estado === 'parada' && !temRecado || e.estado === 'esperando' || (e.estado === 'fila' && e.espera_por.length > 0)) && !editando && (
          <Botao tipo={e.estado === 'proposta' ? 'destaque' : 'texto'} disabled={fazendo !== null} onClick={() => void agir('comecar', () => entregas.fazer(e.id, 'comecar'))}>
            {e.estado === 'proposta' ? 'Começar' : e.estado === 'parada' ? 'Continuar' : e.estado === 'esperando' ? 'Tentar agora' : 'Começar sem esperar'}
          </Botao>
        )}
        {['fila', 'fazendo', 'esperando'].includes(e.estado) && <Botao disabled={fazendo !== null} onClick={() => void agir('parar', () => entregas.fazer(e.id, 'parar'))}>Parar</Botao>}
        {['proposta', 'fila', 'parada'].includes(e.estado) && !editando && !temRecado && <Botao onClick={() => definirEditando({ pedido: e.pedido, pronta_quando: e.pronta_quando })}>Editar</Botao>}
        {e.conversa !== null && <Botao onClick={() => aoAbrirConversa(e.conversa!)}>Ver a conversa</Botao>}
        {e.estado === 'pronta' && (desfazendo ? (
          <>
            <span className="text-text-secondary" style={MIUDO}>O que ela pôs sai do projeto, numa versão nova. O que você fez depois fica.</span>
            <Botao tipo="perigo" disabled={fazendo !== null} onClick={() => void agir('desfazer', () => entregas.fazer(e.id, 'desfazer'))}>{fazendo === 'desfazer' ? 'Tirando…' : 'Tirar do projeto'}</Botao>
            <Botao onClick={() => definirDesfazendo(false)}>Cancelar</Botao>
          </>
        ) : <Botao onClick={() => definirDesfazendo(true)}>Desfazer</Botao>)}
        {!['pronta', 'descartada'].includes(e.estado) && (descartando ? (
          <>
            <span className="text-text-secondary" style={MIUDO}>{mudou ? 'O que ela fez se perde.' : 'Ela sai da lista.'}</span>
            {mudou && (
              <input
                value={motivo} maxLength={300} onChange={(x) => definirMotivo(x.target.value)} aria-label="Por que não serviu" placeholder="Por que não serviu? A próxima parecida vai saber"
                className={`min-w-0 w-full ${CAMPO}`} style={TEXTO}
              />
            )}
            <Botao tipo="perigo" disabled={fazendo !== null} onClick={() => void agir('descartar', () => entregas.descartar(e.id, motivo))}>Descartar mesmo</Botao>
            <Botao onClick={() => definirDescartando(false)}>Cancelar</Botao>
          </>
        ) : <Botao onClick={() => definirDescartando(true)}>Descartar</Botao>)}
      </div>
    </div>
  );
}
