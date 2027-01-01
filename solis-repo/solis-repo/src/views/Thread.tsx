import { aprovacoesPendentes, planoB } from '../etapas';
import { BotaoCadeado } from '../components/BotaoCadeado';
import { BotaoLegenda } from '../components/BotaoLegenda';
import { BotaoMemoriaTela, CameraLigada, OQueViu } from '../components/Olhos';
import { useEffect, useRef, useState } from 'react';
import {
  ArquivosCriados,
  AvisosDepois,
  CartoesAprovacao,
  DobraEtapas,
  ehArtefato,
  FontesResposta,
  PlanoResposta,
  ListaEtapas,
  TerminaisAoVivo,
} from '../components/EtapasResposta';
import { PainelArtefato } from '../components/PainelArtefato';
import { BotaoMicrofone } from '../components/BotaoMicrofone';
import { BotaoEnviar, CaixaEscrever, estiloBotaoCaixa } from '../components/CaixaEscrever';
import { Botao } from '../components/Controles';
import { BarraProjeto } from '../components/BarraProjeto';
import { AvisoCota } from '../components/AvisoCota';
import { ComandosFundo } from '../components/ComandosFundo';
import { EscolhaClaude } from '../components/EscolhaClaude';
import { EscolhaEstilo } from '../components/EscolhaEstilo';
import { Markdown } from '../components/Markdown';
import { Icone } from '../components/icons';
import { SolisEstado } from '../components/SolisEstado';
import { SolisSimbolo } from '../components/SolisSimbolo';
import { VoltarAtras } from '../components/VoltarAtras';
import type { Turno } from '../conversa';
import {
  CORES_PERSONALIDADE,
  NOMES_CEREBRO,
  NOMES_PERSONALIDADE,
  abrirArquivo,
  enviarAnexo,
  imagemDoAnexo,
  lerVolta,
  votarResposta,
  type Anexo,
  type Voto,
} from '../servidor';
import { falaAutomatica, marcarRespostaFalada, respostaFalada, useFala } from '../fala';
import { useFundo } from '../fundo';

/** Quanto um pedido de voz fica calado até o "Ainda estou nisso.". */
const DEMORA_MS = 25_000;
import { useVoz } from '../voz';


/** Conversa com thread em andamento — o outro estado da tela de Conversa.
 *  Referência: referencias/telas/18-conversa-thread.png.
 *
 *  A conversa vive numa COLUNA CENTRAL de até --th-coluna (768px), na
 *  proporção do Claude, e tudo se alinha a ela: a mensagem da pessoa à direita
 *  da coluna, a resposta ocupando a largura dela, o campo de digitar com a
 *  mesma largura. Antes a resposta ficava num teto de 540px encostada à
 *  esquerda e o balão ia pra borda direita da janela — numa janela larga
 *  sobrava um vazio no meio (pedido do Matheus, 08/11/2026).
 *
 *  A diferença entre quem fala é deliberadamente SUTIL, e não dois balões
 *  coloridos de aplicativo de mensagem:
 *
 *    - a pessoa vem à direita, num bloco com véu de fundo e teto de 66% da
 *      largura, porque o que ela escreve é curto e delimitado;
 *    - o Solis vem à esquerda, sem fundo nenhum, com o símbolo marcando quem
 *      fala. A resposta dele é texto longo, e enfiar texto longo dentro de um
 *      balão o transforma numa coluna estreita e cansativa. Sem balão, mas com
 *      teto de leitura (--th-texto-max): a referência quebra a linha em ~70
 *      caracteres, e sem teto uma janela larga passava de 200.
 *
 *  Não há confirmação de leitura. Uma das gerações da referência trouxe os dois
 *  tiquinhos de "lida", e foi descartada: não existe entrega nem leitura aqui —
 *  o Solis roda na mesma máquina, não há rede entre as pontas e não há outra
 *  pessoa do outro lado. Ver referencias/telas/_variantes/LEIA-ME.md.
 *
 *  A resposta chega em pedaços e o cursor fica no fim enquanto ela chega. */

/** Uma resposta do Solis. Enquanto não há texto, o símbolo pensa (glow no
 *  estado real) e as etapas aparecem embaixo do cabeçalho; quando o texto
 *  começa, elas recolhem numa linha acima dele, e o que veio depois da resposta
 *  (memória guardada) aparece embaixo do texto. Ref. 20-conversa-etapas.png. */
/** Ouvir a resposta. Desenho próprio, aprovado pelo Matheus em 09/11/2026
 *  (design/fala-validacao.png): o alto-falante no
 *  fim da linha da hora, que aparece no hover (como as ações da Memória) e fica
 *  à vista enquanto fala; falando, vira o quadrado de parar em accent. */
function BotaoOuvir({
  falando,
  preparando,
  falhou,
  aoOuvir,
  aoParar,
}: {
  falando: boolean;
  preparando: boolean;
  falhou: boolean;
  aoOuvir: () => void;
  aoParar: () => void;
}) {
  return (
    <>
      <button
        type="button"
        onClick={falando ? aoParar : aoOuvir}
        title={falando ? 'Parar' : 'Ouvir'}
        aria-label={falando ? 'Parar de falar' : 'Ouvir a resposta'}
        aria-pressed={falando}
        className={`inline-flex items-center justify-center align-middle transition-opacity
                    ${falando ? 'text-accent opacity-100' : 'text-text-secondary hover:text-text-primary opacity-0 group-hover:opacity-100 focus:opacity-100'}
                    ${preparando ? 'solis-ouvindo' : ''}`}
        style={{ width: 'var(--mac-alvo)', height: 'var(--mac-alvo)', borderRadius: 'var(--mac-botao-raio)', marginLeft: 4, marginTop: -4, marginBottom: -4 }}
      >
        <Icone nome={falando ? 'parar' : 'fala'} tamanho="var(--mac-icone)" />
      </button>
      {falhou && <span className="text-[var(--erro)]"> · não consegui falar</span>}
    </>
  );
}

/** Ação pequena embaixo de uma fala (copiar, refazer, editar), no desenho do
 *  Ouvir: aparece no hover da fala, some fora dele. PROVISÓRIO — desenho
 *  próprio (11/11/2026), base no Claude: as ações discretas ao lado da hora. */
function BotaoAcao({
  icone,
  rotulo,
  aoClicar,
  feito = false,
  marcado,
}: {
  icone: 'copiar' | 'refazer' | 'lapis' | 'feito' | 'desfazer' | 'polegar' | 'polegar-baixo';
  rotulo: string;
  aoClicar: () => void;
  feito?: boolean;
  /** Um botão que liga e desliga (o voto): ligado, fica à vista fora do hover. */
  marcado?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={aoClicar}
      title={rotulo}
      aria-label={rotulo}
      aria-pressed={marcado}
      className={`inline-flex items-center justify-center align-middle transition-opacity
                  ${feito ? 'text-accent opacity-100' : marcado ? 'text-text-primary opacity-100' : 'text-text-secondary hover:text-text-primary opacity-0 group-hover:opacity-100 focus:opacity-100'}`}
      style={{ width: 'var(--mac-alvo)', height: 'var(--mac-alvo)', borderRadius: 'var(--mac-botao-raio)', marginLeft: 4, marginTop: -4, marginBottom: -4 }}
    >
      <Icone nome={feito ? 'feito' : icone} tamanho="var(--mac-icone)" />
    </button>
  );
}

function BotaoCopiar({ texto }: { texto: string }) {
  const [copiado, definirCopiado] = useState(false);
  return (
    <BotaoAcao
      icone="copiar"
      rotulo={copiado ? 'Copiado' : 'Copiar a resposta'}
      feito={copiado}
      aoClicar={async () => {
        try {
          await navigator.clipboard.writeText(texto);
          definirCopiado(true);
          setTimeout(() => definirCopiado(false), 1500);
        } catch {
          /* sem permissão de área de transferência: o botão só não confirma */
        }
      }}
    />
  );
}

/** O voto na resposta (IDEIAS.md, princípio 4: a taxa de acerto). É ele que
 *  diz se a resposta ACERTOU — o Solis sozinho só sabe se ela rodou. Opcional:
 *  resposta sem voto não conta. Clicar no mesmo de novo tira.
 *  Desenho próprio (17/11/2026), com o Claude como base: os polegares
 *  discretos ao lado do copiar, no mesmo botão das outras ações. Aprovado pelo
 *  Matheus pelos prints (17/11/2026, design/voto-validacao.png). */
function BotoesVoto({ resposta, inicial }: { resposta: number; inicial: Voto }) {
  const [voto, definirVoto] = useState<Voto>(inicial);
  const votar = async (v: 1 | -1) => {
    const novo = voto === v ? null : v;
    const antes = voto;
    definirVoto(novo);
    if (!(await votarResposta(resposta, novo))) definirVoto(antes);
  };
  return (
    <>
      <BotaoAcao icone="polegar" rotulo={voto === 1 ? 'Tirar o voto' : 'Resposta boa'} marcado={voto === 1} aoClicar={() => void votar(1)} />
      <BotaoAcao icone="polegar-baixo" rotulo={voto === -1 ? 'Tirar o voto' : 'Resposta ruim'} marcado={voto === -1} aoClicar={() => void votar(-1)} />
    </>
  );
}

/** A fala do Matheus, com o editar no hover: a fala vira um campo; Enviar
 *  manda o texto novo no lugar dela (o que vinha depois sai), Esc cancela.
 *  PROVISÓRIO — desenho próprio, base no Claude. */
/** Um arquivo que vai (ou foi) junto com a fala. PROVISÓRIO — desenho
 *  próprio, base no Claude: a ficha do arquivo acima do texto, no tamanho dos
 *  chips da resposta (--et-chip-*), com a borda neutra. */
function FichaAnexo({
  nome,
  estado,
  aoRemover,
  imagem,
  aoAbrir,
}: {
  nome: string;
  estado?: 'enviando' | 'falhou';
  aoRemover?: () => void;
  /** A imagem (no campo, a do próprio arquivo; na fala, a do servidor): a ficha vira a miniatura. */
  imagem?: string;
  aoAbrir?: () => void;
}) {
  const [quebrou, definirQuebrou] = useState(false);
  if (imagem && estado !== 'falhou' && !quebrou) {
    // Aprovado pelo Matheus em 19/11/2026 (design/anexo-miniatura-validacao.png)
    // — desenho próprio, base no Claude (layout.thread.attachThumb no
    // solis-tokens.json): o quadrado da imagem no lugar da ficha, do tamanho
    // de duas fichas empilhadas (28 + 8 + 28 = 64), na borda neutra da ficha
    // e no raio dos blocos (--cod-raio).
    return (
      <span
        title={nome}
        className="relative inline-block shrink-0 border border-divider overflow-hidden"
        style={{
          width: 'var(--th-anexo-mini)',
          height: 'var(--th-anexo-mini)',
          borderRadius: 'var(--cod-raio)',
          opacity: estado === 'enviando' ? 0.6 : 1,
        }}
      >
        <button
          type="button"
          onClick={aoAbrir}
          disabled={!aoAbrir}
          aria-label={`Abrir ${nome}`}
          className="block w-full h-full"
          style={{ cursor: aoAbrir ? 'pointer' : 'default' }}
        >
          <img src={imagem} alt={nome} onError={() => definirQuebrou(true)} className="w-full h-full" style={{ objectFit: 'cover' }} />
        </button>
        {aoRemover && (
          <button
            type="button"
            onClick={aoRemover}
            aria-label={`Tirar ${nome}`}
            className="absolute flex items-center justify-center text-text-primary"
            style={{
              top: 'var(--space-xs)',
              right: 'var(--space-xs)',
              width: 'var(--icon-sm)',
              height: 'var(--icon-sm)',
              borderRadius: 'var(--radius-pill)',
              background: 'color-mix(in srgb, var(--canvas) 80%, transparent)',
            }}
          >
            <Icone nome="adicionar" tamanho={14} style={{ transform: 'rotate(45deg)' }} />
          </button>
        )}
      </span>
    );
  }
  return (
    <span
      title={nome}
      className={`inline-flex items-center border border-divider ${estado === 'falhou' ? 'text-[var(--erro)]' : 'text-text-primary'}`}
      style={{
        maxWidth: 260,
        height: 'var(--et-chip-h)',
        padding: '0 var(--et-chip-px)',
        gap: 8,
        fontSize: 'var(--et-chip-texto)',
        borderRadius: 'var(--et-chip-raio)',
        opacity: estado === 'enviando' ? 0.6 : 1,
      }}
    >
      <Icone nome="documento" tamanho={14} className="text-text-secondary shrink-0" />
      <span className="truncate">{estado === 'falhou' ? `${nome} — não foi` : nome}</span>
      {aoRemover && (
        <button
          type="button"
          onClick={aoRemover}
          aria-label={`Tirar ${nome}`}
          className="text-text-secondary hover:text-text-primary shrink-0"
          style={{ marginRight: -4 }}
        >
          <Icone nome="adicionar" tamanho={14} style={{ transform: 'rotate(45deg)' }} />
        </button>
      )}
    </span>
  );
}

/** As regras que o Solis manda junto com uma entrega (entregas._regras) são pra IA, e não pra ele ler. */
const semAsRegras = (texto: string) => texto.replace(/\n\n\[Você está numa cópia separada do projeto:[\s\S]*\]$/, '');

function FalaPessoa({
  t,
  aoEditar,
  volta,
}: {
  t: Turno;
  aoEditar?: (texto: string) => void;
  /** Um cérebro mudou arquivo desta fala em diante: ela pode voltar atrás. */
  volta?: { conversa: number; aoVoltar: (comConversa: boolean) => void };
}) {
  const [editando, definirEditando] = useState(false);
  // O painel aberto guarda o voltar com que abriu: depois de voltar, a fala
  // pode não ter mais o que voltar (o botão some), e o painel ainda mostra o
  // que voltou.
  const [painel, definirPainel] = useState<NonNullable<typeof volta> | null>(null);
  const [texto, definirTexto] = useState(t.texto);
  // PROVISÓRIO — o balão do visual novo (layout.visualNovo.thread, 27/11/2026).
  const caixa = {
    maxWidth: 'var(--vn-balao-max)',
    background: 'var(--vn-balao)',
    borderRadius: 'var(--vn-balao-raio)',
    padding: 'var(--vn-balao-py) var(--vn-balao-px)',
    fontSize: 'var(--vn-balao-texto)',
    lineHeight: 'var(--vn-balao-lh)',
  } as const;
  if (editando && aoEditar) {
    const mandar = () => {
      if (!texto.trim()) return;
      definirEditando(false);
      aoEditar(texto);
    };
    return (
      <div className="flex flex-col items-end" style={{ marginTop: 'var(--vn-turno-gap)' }}>
        <textarea
          autoFocus
          value={texto}
          onChange={(e) => definirTexto(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Escape') definirEditando(false);
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              mandar();
            }
          }}
          aria-label="Editar a mensagem"
          rows={Math.min(8, Math.max(2, texto.split('\n').length))}
          className="text-text-primary bg-transparent outline-none resize-none w-full"
          style={{ ...caixa, maxWidth: 'var(--th-balao-max)', border: '1px solid var(--divider)' }}
        />
        <div className="flex" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
          <Botao onClick={() => definirEditando(false)}>Cancelar</Botao>
          <Botao tipo="destaque" onClick={mandar} disabled={!texto.trim()}>
            Enviar
          </Botao>
        </div>
      </div>
    );
  }
  return (
    <div style={{ marginTop: 'var(--vn-turno-gap)' }}>
      {t.anexos && (
        <div className="flex flex-wrap items-end justify-end" style={{ gap: 8, marginBottom: 8 }}>
          {t.anexos.map((a) => (
            <FichaAnexo
              key={a.caminho}
              nome={a.nome}
              imagem={imagemDoAnexo(a)}
              aoAbrir={() => void abrirArquivo(a.caminho)}
            />
          ))}
        </div>
      )}
      <div className="group flex items-start justify-end gap-lg">
        {/* A hora e as ações só no hover, como no Claude: o balão fica sozinho. */}
        <span className="text-text-secondary shrink-0 flex items-center" style={{ fontSize: 'var(--vn-meta)', paddingTop: 8 }}>
          {volta && (
            <BotaoAcao icone="desfazer" rotulo="Voltar atrás" aoClicar={() => definirPainel((p) => (p ? null : volta))} />
          )}
          {aoEditar && (
            <BotaoAcao
              icone="lapis"
              rotulo="Editar a mensagem"
              aoClicar={() => {
                definirTexto(t.texto);
                definirEditando(true);
              }}
            />
          )}
          <span
            className="opacity-0 group-hover:opacity-100 transition-opacity"
            style={{ marginLeft: aoEditar || volta ? 6 : 0 }}
          >
            {t.hora}
          </span>
        </span>
        <div className="text-text-primary whitespace-pre-wrap" style={{ ...caixa, overflowWrap: 'anywhere' }}>
          {semAsRegras(t.texto)}
        </div>
      </div>
      {painel && t.mensagem !== undefined && (
        <div className="flex justify-end">
          <VoltarAtras
            conversa={painel.conversa}
            desde={t.mensagem}
            aoFechar={() => definirPainel(null)}
            aoVoltar={painel.aoVoltar}
          />
        </div>
      )}
    </div>
  );
}

function RespostaSolis({
  t,
  ouvir,
  aoRefazer,
  aoVer,
}: {
  t: Turno;
  /** Abre um artefato (página, .svg) no painel ao lado. */
  aoVer?: (caminho: string) => void;
  ouvir?: { falando: boolean; preparando: boolean; falhou: boolean; aoOuvir: () => void; aoParar: () => void };
  /** Só na última resposta, e fora de uma resposta em andamento. */
  aoRefazer?: () => void;
}) {
  const [aberta, definirAberta] = useState(false);
  const etapas = t.etapas ?? [];
  const vivo = !!t.digitando;
  const pensando = vivo && !t.texto;
  // Fora disto, a coluna do texto: símbolo + respiro, a mesma da resposta.
  const coluna = 'calc(var(--vn-simbolo) + var(--vn-simbolo-gap))';
  // PROVISÓRIO (visual novo, 27/11/2026, da direção C): quem respondeu, na cor
  // dela (personalidades.py) misturada ao texto — clareia no escuro, escurece
  // nos claros. O Solis de sempre fica no accent e sem nome.
  const cor = t.personalidade ? CORES_PERSONALIDADE[t.personalidade] : undefined;
  const tinta = cor ? `color-mix(in srgb, ${cor} var(--vn-persona-mix), var(--text-primary))` : 'var(--accent)';
  const nome = t.personalidade ? NOMES_PERSONALIDADE[t.personalidade] ?? t.agente : t.agente;
  // O símbolo (16 de altura) no meio da primeira linha: a do nome (19) ou a do
  // texto (15,5 × 1,65 = 25,6).
  const alturaSimbolo = nome ? 2 : 5;
  return (
    <div className="group" style={{ marginTop: 'var(--vn-turno-gap)', ['--tinta' as string]: tinta }}>
      {!pensando && etapas.length > 0 && (
        <div style={{ paddingLeft: coluna }}>
          <DobraEtapas etapas={etapas} vivo={vivo} aberta={aberta} aoAlternar={() => definirAberta((a) => !a)} />
          {aberta && <ListaEtapas etapas={etapas} vivo={vivo} />}
        </div>
      )}
      <div className="flex items-start" style={{ gap: 'var(--vn-simbolo-gap)' }}>
        {/* Só o símbolo, sem o wordmark: no tamanho de avatar a palavra SOLIS
            vira borrão, e wordmark ilegível é pior que nenhum. Ao vivo, o
            símbolo com glow no estado real (pensando, respondendo); pronto,
            o símbolo parado — na cor de quem fala (--tinta). */}
        {vivo ? (
          <SolisEstado
            estado={pensando ? 'thinking' : 'responding'}
            halo="avatar"
            className="shrink-0 [&_.solis-arte]:text-[var(--tinta)]"
            style={{ width: 'var(--vn-simbolo)', marginTop: alturaSimbolo }}
          />
        ) : (
          <SolisSimbolo
            className="shrink-0"
            style={{ width: 'var(--vn-simbolo)', height: 'auto', marginTop: alturaSimbolo, color: 'var(--tinta)' }}
          />
        )}
        {/* min-w-0: sem ele, um conteúdo largo (o caminho no cartão de
            aprovação, uma linha longa de código) esticava a coluna da resposta
            pra fora da conversa — visto no print do diff, 12/11/2026. */}
        <div className="flex-1 min-w-0">
          {nome && (
            <div style={{ fontSize: 'var(--vn-nome)', fontWeight: 500, color: 'var(--tinta)', marginBottom: 6 }}>{nome}</div>
          )}
          {pensando ? (
            <div style={{ marginTop: nome ? 0 : 'var(--et-cabecalho)' }}>
              <ListaEtapas etapas={etapas} vivo />
            </div>
          ) : (
            <div className="vn-resposta text-text-primary" style={{ fontSize: 'var(--vn-resposta)', lineHeight: 'var(--vn-resposta-lh)' }}>
              {/* Aviso de erro em texto secundário: é o Solis falando do
                  sistema, não respondendo à pergunta. */}
              <div className={t.falha ? 'text-text-secondary' : undefined} style={{ maxWidth: 'var(--th-texto-max)' }}>
                <Markdown texto={t.texto} escrevendo={!!t.digitando} />
              </div>
            </div>
          )}
          <PlanoResposta etapas={etapas} vivo={vivo} />
          {vivo && <CameraLigada etapas={etapas} />}
          <OQueViu etapas={etapas} />
          {vivo && <TerminaisAoVivo etapas={etapas} />}
          {vivo && <CartoesAprovacao etapas={etapas} />}
          {!vivo && <FontesResposta etapas={etapas} />}
          <ArquivosCriados etapas={etapas} aoVer={aoVer} />
          <AvisosDepois etapas={etapas} />
          {/* A hora, quem respondeu e as ações embaixo, como no Claude. O
              cérebro só quando não é o local: o que foi dito saiu da máquina, e
              o Matheus precisa saber disso; o local é o padrão silencioso. */}
          {!pensando && (
            <div
              className="text-text-secondary flex items-center flex-wrap"
              style={{ fontSize: 'var(--vn-meta)', marginTop: 4, minHeight: 'var(--mac-alvo)' }}
            >
              {t.hora}
              {t.cerebro && t.cerebro !== 'local' && NOMES_CEREBRO[t.cerebro] && ` · ${NOMES_CEREBRO[t.cerebro]}`}
              {!vivo && planoB(etapas) && ` · ${planoB(etapas)}`}
              {ouvir && !vivo && !t.falha && t.texto && <BotaoOuvir {...ouvir} />}
              {!vivo && !t.falha && t.texto && <BotaoCopiar texto={t.texto} />}
              {!vivo && !t.falha && t.resposta !== undefined && (
                <BotoesVoto key={t.resposta} resposta={t.resposta} inicial={t.voto ?? null} />
              )}
              {!vivo && aoRefazer && <BotaoAcao icone="refazer" rotulo="Refazer a resposta" aoClicar={aoRefazer} />}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function Thread({
  turnos,
  respondendo,
  aoEnviar,
  conversa = null,
  ouvindo = false,
  aoParar,
  aoRefazer,
  aoCortar,
  aoRecarregar,
  aoCriarEstilo,
}: {
  turnos: Turno[];
  respondendo: boolean;
  /** `desde`: editar — a fala com esse id no banco sai, e o que vinha depois. */
  aoEnviar: (texto: string, desde?: number, anexos?: Anexo[], pesquisa?: boolean, privada?: boolean) => void;
  /** Para a resposta em andamento. */
  aoParar?: () => void;
  /** Refaz a última resposta. */
  aoRefazer?: () => void;
  /** Voltar atrás com a conversa: a fala com esse id e o que veio depois saem. */
  aoCortar?: (desde: number) => void;
  /** Lê a conversa de novo do banco (chegou uma resposta que o Claude começou sozinho). */
  aoRecarregar?: () => void;
  /** "Criar ou editar estilos", no menu do estilo: abre Configurações. */
  aoCriarEstilo?: () => void;
  conversa?: number | null;
  /** A palavra "Solis" foi ouvida e o que vem depois está sendo escutado. */
  ouvindo?: boolean;
}) {
  const [rascunho, definirRascunho] = useState('');
  // O botão Pesquisa: a próxima mensagem vai como pesquisa longa (fica ligado
  // até desligar, como no claude.ai).
  const [pesquisa, definirPesquisa] = useState(false);
  // Os arquivos que vão com a próxima mensagem: sobem assim que escolhidos
  // (como no Claude), e a mensagem só sai quando todos subiram.
  // `previa`: a imagem do próprio arquivo (sem esperar o servidor), pra miniatura.
  const [pendentes, definirPendentes] = useState<
    { id: number; nome: string; estado: 'enviando' | 'pronto' | 'falhou'; anexo?: Anexo; previa?: string }[]
  >([]);
  const seletor = useRef<HTMLInputElement>(null);
  const anexar = (arquivos: FileList | File[]) => {
    for (const arquivo of Array.from(arquivos)) {
      const id = Math.random();
      const nome = arquivo.name || 'colado.png';
      const previa = arquivo.type.startsWith('image/') ? URL.createObjectURL(arquivo) : undefined;
      definirPendentes((ps) => [...ps, { id, nome, estado: 'enviando', previa }]);
      void enviarAnexo(arquivo).then((anexo) =>
        definirPendentes((ps) => ps.map((p) => (p.id === id ? { ...p, estado: anexo ? 'pronto' : 'falhou', anexo: anexo ?? undefined } : p))),
      );
    }
  };
  const subindo = pendentes.some((p) => p.estado === 'enviando');
  const campo = useRef<HTMLInputElement>(null);
  // O rascunho veio da voz: a resposta desta mensagem é falada sozinha.
  const ditado = useRef(false);
  // O cadeado (BotaoCadeado): a próxima mensagem é privada — a fala gravada
  // com ele ligado também fica no Solis. Lido na hora de gravar e de enviar.
  const [privado, definirPrivado] = useState(false);
  const privadoAgora = useRef(false);
  privadoAgora.current = privado;
  const voz = useVoz((texto) => {
    definirRascunho((r) => (r.trim() ? `${r.trimEnd()} ${texto}` : texto));
    ditado.current = true;
    campo.current?.focus();
  }, () => privadoAgora.current);
  const fala = useFala(conversa);
  // Falou, ouve: a resposta de uma mensagem ditada é lida em voz alta ENQUANTO
  // chega (a cascata do IDEIAS.md) — cada frase completa já vai pra voz, e o
  // resto no fim. Antes esperava a resposta inteira: com o Claude, segundos.
  const ultima = turnos[turnos.length - 1];
  useEffect(() => {
    if (!ultima || ultima.de !== 'solis' || !respostaFalada.proxima) return;
    const acabou = !ultima.digitando || !!ultima.falha;
    if (ultima.falha) fala.falhar(ultima.id, ultima.falar ?? '');
    else fala.acompanhar(ultima.id, ultima.texto, acabou);
    if (acabou) respostaFalada.proxima = false;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ultima?.id, ultima?.texto, ultima?.digitando, ultima?.falha]);
  // A narração: pela voz, quando o pedido vai pro Claude ou pro Codex (passou
  // pra quem tem ferramentas, ou os rápidos caíram), uma frase fixa avisa
  // enquanto ele trabalha — sem ela, eram 3,5 a 14 s de silêncio.
  const lento = ultima?.digitando
    ? ultima.etapas?.find((e) => e.etapa === 'cerebro' && (e.cerebro === 'claude' || e.cerebro === 'codex'))?.cerebro
    : undefined;
  useEffect(() => {
    if (!lento || !respostaFalada.proxima || respostaFalada.narrou) return;
    respostaFalada.narrou = true;
    fala.narrar(lento);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lento]);
  // E quando um cérebro com o corpo (a Groq, o Gemini...) vai pesquisar antes de
  // ter dito qualquer coisa: "Deixa eu ver." (22/11/2026: eram 3 a 5 s de silêncio).
  const pesquisando =
    !!ultima?.digitando && !ultima.texto?.trim() && !!ultima.etapas?.some((e) => e.etapa === 'buscando');
  useEffect(() => {
    if (!pesquisando || !respostaFalada.proxima || respostaFalada.narrou) return;
    respostaFalada.narrou = true;
    fala.narrar('pesquisa');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pesquisando]);
  // Um cérebro caiu e outro assumiu (o plano B); o cartão que espera ele, um aviso por
  // cartão; e, num trabalho longo, uma vez só, que ainda está nisso.
  const caiu = !!ultima?.digitando && !!ultima.etapas?.some((e) => e.etapa === 'queda' && e.motivo !== 'precisa de ferramenta');
  useEffect(() => {
    if (!caiu || !respostaFalada.proxima || respostaFalada.narrou) return;
    respostaFalada.narrou = true;
    fala.narrar('reserva');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caiu]);
  const cartoes = ultima?.digitando ? aprovacoesPendentes(ultima.etapas ?? []).length : 0;
  useEffect(() => {
    if (cartoes > respostaFalada.cartoes && respostaFalada.proxima) fala.narrar('cartao');
    respostaFalada.cartoes = cartoes;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cartoes]);
  const calado = !!ultima?.digitando && !ultima.texto?.trim() && !cartoes;
  useEffect(() => {
    if (!calado) return;
    const t = window.setTimeout(() => {
      if (!respostaFalada.proxima || respostaFalada.demorou) return;
      respostaFalada.demorou = true;
      fala.narrar('demora');
    }, DEMORA_MS);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [calado, ultima?.id]);
  // Voltar atrás: a última fala depois da qual um cérebro mudou arquivo (dela
  // pra trás, toda fala pode voltar). Relida no fim de cada resposta.
  const [ultimaVolta, definirUltimaVolta] = useState<number | null>(null);
  const [releVolta, definirReleVolta] = useState(0);
  useEffect(() => {
    if (conversa === null) return definirUltimaVolta(null);
    if (!respondendo) void lerVolta(conversa).then(definirUltimaVolta);
  }, [conversa, respondendo, releVolta]);

  // O que o Claude deixou rodando em segundo plano, e a resposta que ele
  // começa sozinho quando um comando acaba.
  const fundo = useFundo(conversa, respondendo, () => aoRecarregar?.());

  // O artefato aberto ao lado (o caminho), e a versão: muda no fim de cada
  // resposta, que pode ter editado ele.
  const [artefato, definirArtefato] = useState<string | null>(null);
  const [versaoArtefato, definirVersaoArtefato] = useState(0);
  useEffect(() => definirArtefato(null), [conversa]);
  // Um artefato novo na resposta que acabou de terminar abre sozinho, como no Claude.
  const ultimaVista = useRef<number | null>(null);
  const fimDaUltima = turnos[turnos.length - 1];
  useEffect(() => {
    if (!fimDaUltima || fimDaUltima.de !== 'solis' || fimDaUltima.digitando) return;
    definirVersaoArtefato((v) => v + 1);
    if (ultimaVista.current === null) {
      // Ao abrir a conversa: nada abre sozinho.
      ultimaVista.current = fimDaUltima.id;
      return;
    }
    if (ultimaVista.current === fimDaUltima.id) return;
    ultimaVista.current = fimDaUltima.id;
    const novo = (fimDaUltima.etapas ?? []).find((e) => e.etapa === 'arquivos')?.lista?.find(ehArtefato);
    if (novo) definirArtefato(novo);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fimDaUltima?.id, fimDaUltima?.digitando]);

  // Com a thread aberta o horizonte vira a faixa baixa do rodapé (visual novo,
  // .cena-camada em index.css); ao sair dela (conversa nova, outra tela), volta.
  useEffect(() => {
    document.documentElement.dataset.conversa = 'thread';
    return () => {
      delete document.documentElement.dataset.conversa;
    };
  }, []);

  const rolagem = useRef<HTMLDivElement>(null);
  // A thread segue o texto que chega SÓ se a pessoa está no fim dela. Quem rolou
  // pra cima pra reler não pode ser puxado de volta a cada pedaço.
  const grudada = useRef(true);

  useEffect(() => {
    const el = rolagem.current;
    if (el && grudada.current) el.scrollTop = el.scrollHeight;
  }, [turnos]);

  return (
    <>
    <main
      // Sem fundo próprio: o horizonte do rodapé aparece atrás da caixa (o body já é o canvas).
      className="relative flex-1 flex flex-col overflow-hidden min-w-0"
      style={{ zIndex: 1 }}
      // Arrastar arquivo pra conversa anexa, como no Claude.
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes('Files')) e.preventDefault();
      }}
      onDrop={(e) => {
        if (!e.dataTransfer.files.length) return;
        e.preventDefault();
        anexar(e.dataTransfer.files);
      }}
    >
      {/* A thread rola e a primeira mensagem entra cortada pela borda de cima —
          é o corte que diz que há histórico acima. */}
      <div
        ref={rolagem}
        onScroll={(e) => {
          const el = e.currentTarget;
          grudada.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        }}
        className="flex-1 overflow-y-auto"
        // A barra de rolagem come a largura de um lado só e tirava a coluna 6 px
        // do eixo da caixa de escrever (medido): a calha dos dois lados devolve.
        style={{
          paddingLeft: 'var(--mem-pad-l)',
          paddingRight: 'var(--mem-pad-r)',
          paddingTop: 'var(--vn-turno-gap)',
          scrollbarGutter: 'stable both-edges',
        }}
      >
        <div style={{ maxWidth: 'var(--vn-coluna)', marginInline: 'auto' }}>
          {turnos.map((t, i) =>
            t.de === 'pessoa' ? (
              <FalaPessoa
                key={t.id}
                t={t}
                aoEditar={!respondendo && t.mensagem !== undefined ? (texto) => aoEnviar(texto, t.mensagem, t.anexos) : undefined}
                volta={
                  !respondendo && conversa !== null && t.mensagem !== undefined && ultimaVolta !== null && t.mensagem <= ultimaVolta
                    ? {
                        conversa,
                        aoVoltar: (comConversa) => {
                          definirReleVolta((n) => n + 1);
                          if (!comConversa || t.mensagem === undefined) return;
                          // A conversa voltou: a fala sai da thread e vai pro
                          // campo, pra mandar de novo (ou mudar antes).
                          aoCortar?.(t.mensagem);
                          definirRascunho(t.texto);
                          campo.current?.focus();
                        },
                      }
                    : undefined
                }
              />
            ) : (
              <RespostaSolis
                key={t.id}
                t={t}
                aoRefazer={
                  !respondendo && i === turnos.length - 1 && turnos[i - 1]?.mensagem !== undefined ? aoRefazer : undefined
                }
                aoVer={definirArtefato}
                ouvir={{
                  falando: fala.falando === t.id,
                  preparando: fala.falando === t.id && fala.preparando,
                  falhou: fala.falhou === t.id,
                  // A resposta sem personalidade é do Solis de sempre.
                  aoOuvir: () => fala.ouvir(t.id, t.texto, t.personalidade ?? 'solis'),
                  aoParar: fala.parar,
                }}
              />
            ),
          )}
          {/* Sem stream aberto: vem da leitura do segundo plano, ao vivo, e
              some quando vai pro banco (a conversa é lida de novo). */}
          {fundo.resposta && (
            <RespostaSolis
              t={{
                id: -1,
                de: 'solis',
                hora: '',
                texto: fundo.resposta.texto,
                digitando: true,
                cerebro: 'claude',
                etapas: fundo.resposta.etapas,
              }}
            />
          )}
          {/* Um ajudante pediu aprovação depois que a resposta acabou: o cartão
              vem pela leitura do segundo plano, embaixo de tudo. */}
          {!fundo.resposta && !!fundo.aprovacoes?.length && (
            <div style={{ paddingLeft: 'calc(var(--vn-simbolo) + var(--vn-simbolo-gap))' }}>
              <CartoesAprovacao etapas={fundo.aprovacoes} />
            </div>
          )}
          <div style={{ height: 'var(--vn-turno-gap)' }} />
        </div>
      </div>

      <div
        className="shrink-0"
        style={{
          paddingLeft: 'var(--mem-pad-l)',
          paddingRight: 'var(--mem-pad-r)',
          paddingBottom: 'var(--vn-caixa-base)',
        }}
      >
        <CaixaEscrever
          acima={
            <>
              {pendentes.length > 0 && (
                <div className="flex flex-wrap items-end" style={{ gap: 8, marginBottom: 8 }}>
                  {pendentes.map((p) => (
                    <FichaAnexo
                      key={p.id}
                      nome={p.nome}
                      estado={p.estado === 'pronto' ? undefined : p.estado}
                      imagem={p.previa}
                      aoAbrir={p.anexo ? () => void abrirArquivo(p.anexo!.caminho) : undefined}
                      aoRemover={() => {
                        if (p.previa) URL.revokeObjectURL(p.previa);
                        definirPendentes((ps) => ps.filter((x) => x.id !== p.id));
                      }}
                    />
                  ))}
                </div>
              )}
              <div className="flex items-start justify-between" style={{ gap: 16 }}>
                <BarraProjeto conversa={conversa} respondendo={respondendo} />
                <div className="ml-auto flex items-center" style={{ marginBottom: 6, paddingRight: 12, gap: 16 }}>
                  <AvisoCota
                    respondendo={respondendo}
                    ultimoCerebro={[...turnos].reverse().find((t) => t.de === 'solis')?.cerebro}
                  />
                  <ComandosFundo conversa={conversa} comandos={fundo.comandos} />
                </div>
              </div>
            </>
          }
          aoEnviar={(e) => {
            e.preventDefault();
            // O rascunho continua editável enquanto o Solis responde; só o
            // envio espera — duas perguntas cruzadas embaralhariam a thread.
            const prontos = pendentes.flatMap((p) => (p.anexo ? [p.anexo] : []));
            if (respondendo || subindo || (!rascunho.trim() && !prontos.length)) return;
            grudada.current = true;
            marcarRespostaFalada(ditado.current && falaAutomatica());
            ditado.current = false;
            aoEnviar(rascunho, undefined, prontos, pesquisa, privado);
            definirRascunho('');
            definirPrivado(false); // vale pra uma mensagem: não fica ligado esquecido
            // A fala enviada mostra a imagem pelo servidor: a do arquivo já pode sair.
            pendentes.forEach((p) => p.previa && URL.revokeObjectURL(p.previa));
            definirPendentes([]);
          }}
          campo={
            <>
              <input
                ref={campo}
                autoFocus
                value={rascunho}
                onChange={(e) => definirRascunho(e.target.value)}
                // Colar imagem (um print) anexa, como no Claude.
                onPaste={(e) => {
                  if (!e.clipboardData.files.length) return;
                  e.preventDefault();
                  anexar(e.clipboardData.files);
                }}
                className={`w-full bg-transparent outline-none text-text-primary ${voz.erro ? 'placeholder:text-[var(--erro)]' : 'placeholder:text-text-placeholder'}`}
                style={{ fontSize: 'var(--vn-caixa-texto)', padding: '4px 0' }}
                placeholder={ouvindo ? 'Ouvindo… pode falar' : voz.dica ?? 'Fale com o Solis…'}
                aria-label="Fale com o Solis"
              />
              <input
                ref={seletor}
                type="file"
                multiple
                hidden
                onChange={(e) => {
                  if (e.target.files) anexar(e.target.files);
                  e.target.value = '';
                }}
              />
            </>
          }
          esquerda={
            <>
              <button
                type="button"
                onClick={() => seletor.current?.click()}
                aria-label="Anexar arquivo"
                title="Anexar arquivo (ou arraste, ou cole uma imagem)"
                className="flex items-center justify-center text-text-secondary hover:text-text-primary hover:bg-[var(--mem-hover)] shrink-0"
                style={estiloBotaoCaixa}
              >
                <Icone nome="adicionar" tamanho="var(--vn-caixa-icone)" />
              </button>
              {/* Aprovado pelo Matheus em 15/11/2026 — desenho próprio, base no Research do
                  claude.ai: ligado, a pílula em accent com o nome; desligado, só o
                  ícone, como os outros (layout.thread.etapas._sources). */}
              <button
                type="button"
                onClick={() => definirPesquisa((p) => !p)}
                aria-pressed={pesquisa}
                aria-label="Pesquisa longa"
                title="Pesquisa longa: o Claude busca e lê várias fontes e responde com citações"
                className={`flex items-center justify-center shrink-0 ${pesquisa ? 'text-accent' : 'text-text-secondary hover:text-text-primary hover:bg-[var(--mem-hover)]'}`}
                style={{
                  height: 'var(--vn-caixa-alvo)',
                  minWidth: 'var(--vn-caixa-alvo)',
                  padding: pesquisa ? '0 12px 0 10px' : 0,
                  gap: 6,
                  borderRadius: 999,
                  fontSize: 'var(--et-dobra-texto)',
                  background: pesquisa ? 'color-mix(in srgb, var(--accent) var(--et-chip-fundo), transparent)' : undefined,
                  border: pesquisa ? '1px solid color-mix(in srgb, var(--accent) var(--et-chip-borda), transparent)' : '1px solid transparent',
                }}
              >
                <Icone nome="web" tamanho="var(--vn-caixa-icone)" />
                {pesquisa && 'Pesquisa'}
              </button>
              <BotaoCadeado ligado={privado} aoTrocar={definirPrivado} tamanho={18} />
              <BotaoLegenda privado={privado} />
              <BotaoMemoriaTela />
              <EscolhaEstilo aoCriar={aoCriarEstilo} />
            </>
          }
          direita={
            <>
              <EscolhaClaude />
              <BotaoMicrofone estado={ouvindo ? 'ouvindo' : voz.estado} aoClicar={voz.alternar} tamanho={18} />
              {/* Respondendo, a seta vira o parar (como no Claude): o mesmo
                  círculo, o quadrado no lugar da seta. */}
              <BotaoEnviar parar={respondendo && !!aoParar} desligado={respondendo && !aoParar} aoParar={aoParar} />
            </>
          }
        />
      </div>
    </main>
    {artefato && <PainelArtefato caminho={artefato} versao={versaoArtefato} aoFechar={() => definirArtefato(null)} />}
    </>
  );
}
