import { useEffect, useState } from 'react';
import { descartarAta, guardarAta, urlLegenda } from './servidor';

/** A legenda ao vivo do que toca no PC (backend/solis/legenda.py, 02/12/2026):
 *  o som que sai do PC (o Teams, o Meet, um vídeo, um jogo) em português
 *  enquanto a pessoa fala, de qualquer língua. Liga pelo botão da caixa de escrever ou falando
 *  ("Solis, liga a legenda"); a legenda aparece numa janela por cima de tudo
 *  (no app; no navegador, no pé da página).
 *
 *  O estado mora aqui, fora do React, como o do modo Conversa: quem liga é a
 *  janela principal (o WebSocket é dela), e a janela da legenda só mostra. No
 *  fim, o que foi legendado fica esperando ele decidir: guardar (vira conversa,
 *  com o resumo e as tarefas dele) ou descartar. Reunião de trabalho é dado da
 *  empresa: nada entra no Solis sem ele pedir.
 *
 *  O texto da tela (backend/solis/legenda_tela.py, 06/12/2026): com o botão
 *  "Tela" da caixa (ou "Solis, liga a legenda da tela"), o que aparece escrito
 *  em outra língua na janela da frente (um programa, um jogo, a legenda de um
 *  vídeo) também aparece em português, embaixo da do som. A escolha fica
 *  guardada pra próxima legenda.
 *
 *  A sua voz na ata (backend/solis/legenda_voz.py, 06/12/2026): com o botão
 *  "Microfone" (ligado de saída), o que ele fala também é ouvido, só pra ata:
 *  não aparece na legenda, e na ata vem marcado "Você:" (as tarefas que ele
 *  assumiu viram dele). O eco da caixa de som fica de fora. */

export type FaseLegenda = 'conectando' | 'ouvindo' | 'terminando' | 'fim';

export type EstadoLegenda = {
  fase: FaseLegenda | null;
  privado: boolean;
  /** O fim do texto, o que cabe em duas linhas. */
  pt: string;
  /** O que foi dito, na língua que for. */
  original: string;
  /** Quem está traduzindo agora: 'gemini', 'groq' (a reserva) ou 'local' (o PC). */
  caminho: string | null;
  aviso: string | null;
  erro: string | null;
  /** Quando quem fala parou por um tempo: a legenda esmaece. */
  calado: boolean;
  /** A legenda do texto na tela ligada. */
  tela: boolean;
  /** O texto que apareceu na janela da frente, em português (o fim, ~3 linhas). */
  telaPt: string;
  /** Como estava escrito, na língua que for. */
  telaOriginal: string;
  /** A janela de onde veio (o título, curto). */
  telaPrograma: string | null;
  /** Sem texto novo na tela por um tempo: esmaece. */
  telaCalado: boolean;
  /** O microfone dele ligado (a voz dele vai pra ata). */
  mic: boolean;
  /** No fim: o que foi legendado, esperando ele decidir. */
  ata: { senha: string; minutos: number; falas: number } | null;
  guardando: boolean;
  guardada: { conversa: number; titulo: string; tipo: string; tarefas: number } | null;
};

const VAZIO: EstadoLegenda = {
  fase: null,
  privado: false,
  pt: '',
  original: '',
  caminho: null,
  aviso: null,
  erro: null,
  calado: false,
  tela: false,
  telaPt: '',
  telaOriginal: '',
  telaPrograma: null,
  telaCalado: false,
  mic: false,
  ata: null,
  guardando: false,
  guardada: null,
};

const CALADO_MS = 6000; // sem texto novo por isso: esmaece
const TELA_CALADA_MS = 15000; // o texto da tela fica mais (ele lê no ritmo dele)
const CHAVE_TELA = 'solis-legenda-tela';

function lerTela(): boolean {
  try {
    return localStorage.getItem(CHAVE_TELA) === '1';
  } catch {
    return false;
  }
}

function guardarTela(valor: boolean) {
  try {
    localStorage.setItem(CHAVE_TELA, valor ? '1' : '0');
  } catch {
    /* sem guardar: vale até fechar */
  }
}

const CHAVE_MIC = 'solis-legenda-mic';

/** O microfone vem ligado de saída: numa reunião, o que ele fala é metade da ata. */
function lerMic(): boolean {
  try {
    return localStorage.getItem(CHAVE_MIC) !== '0';
  } catch {
    return true;
  }
}

function guardarMic(valor: boolean) {
  try {
    localStorage.setItem(CHAVE_MIC, valor ? '1' : '0');
  } catch {
    /* sem guardar: vale até fechar */
  }
}
const AVISO_MS = 8000;
const GUARDADA_MS = 10000; // o "guardada" fica isso e some

let estado: EstadoLegenda = VAZIO;
const ouvintes = new Set<(e: EstadoLegenda) => void>();
let ws: WebSocket | null = null;
let relogioCalado: ReturnType<typeof setTimeout> | undefined;
let relogioTela: ReturnType<typeof setTimeout> | undefined;
let relogioAviso: ReturnType<typeof setTimeout> | undefined;
let relogioSumir: ReturnType<typeof setTimeout> | undefined;

function mudar(parte: Partial<EstadoLegenda>) {
  estado = { ...estado, ...parte };
  ouvintes.forEach((o) => o(estado));
}

export function estadoDaLegenda(): EstadoLegenda {
  return estado;
}

export function useLegenda(): EstadoLegenda {
  const [atual, definir] = useState(estado);
  useEffect(() => {
    ouvintes.add(definir);
    definir(estado);
    return () => {
      ouvintes.delete(definir);
    };
  }, []);
  return atual;
}

/** Ligada (ouvindo, ou começando, ou terminando). */
export const legendaLigada = (e: EstadoLegenda = estado) =>
  e.fase === 'conectando' || e.fase === 'ouvindo' || e.fase === 'terminando';

export function ligarLegenda(privado = false, tela = lerTela(), mic = lerMic()) {
  if (ws) return;
  clearTimeout(relogioSumir);
  // Uma reunião que ficou sem decidir: a nova começa, e a de antes é descartada
  // (ela pediu uma nova legenda sem guardar a outra).
  if (estado.ata && !estado.guardada) void descartarAta(estado.ata.senha);
  mudar({ ...VAZIO, fase: 'conectando', privado, tela, mic });
  const conexao = new WebSocket(urlLegenda(privado, tela, mic));
  ws = conexao;
  conexao.onmessage = (m) => {
    let e: Record<string, unknown>;
    try {
      e = JSON.parse(String(m.data));
    } catch {
      return;
    }
    switch (e.tipo) {
      case 'pronta':
        mudar({ fase: 'ouvindo', caminho: (e.caminho as string) ?? null });
        break;
      case 'legenda':
        mudar({ pt: String(e.pt ?? ''), original: String(e.original ?? ''), caminho: (e.caminho as string) ?? estado.caminho, calado: false });
        clearTimeout(relogioCalado);
        relogioCalado = setTimeout(() => mudar({ calado: true }), CALADO_MS);
        break;
      case 'legenda_tela':
        mudar({
          telaPt: String(e.pt ?? ''),
          telaOriginal: String(e.original ?? ''),
          telaPrograma: (e.programa as string) ?? null,
          telaCalado: false,
        });
        clearTimeout(relogioTela);
        relogioTela = setTimeout(() => mudar({ telaCalado: true }), TELA_CALADA_MS);
        break;
      case 'tela':
      case 'microfone':
        mudar(e.tipo === 'tela' ? { tela: !!e.ligada } : { mic: !!e.ligado });
        if (e.motivo) {
          mudar({ aviso: String(e.motivo) });
          clearTimeout(relogioAviso);
          relogioAviso = setTimeout(() => mudar({ aviso: null }), AVISO_MS);
        }
        break;
      case 'aviso':
        mudar({ aviso: String(e.texto ?? '') });
        clearTimeout(relogioAviso);
        relogioAviso = setTimeout(() => mudar({ aviso: null }), AVISO_MS);
        break;
      case 'erro':
        mudar({ erro: String(e.motivo ?? 'a legenda parou'), fase: 'fim' });
        break;
      case 'fim': {
        const senha = e.ata as string | null;
        mudar({
          fase: 'fim',
          ata: senha ? { senha, minutos: Number(e.minutos ?? 0), falas: Number(e.falas ?? 0) } : null,
        });
        if (!senha && !estado.erro) fecharLegenda();
        break;
      }
    }
  };
  conexao.onclose = () => {
    if (ws === conexao) ws = null;
    clearTimeout(relogioCalado);
    clearTimeout(relogioTela);
    if (estado.fase !== 'fim' && estado.fase !== null)
      mudar({ fase: 'fim', erro: estado.fase === 'terminando' ? null : 'a conexão com o Solis caiu' });
    if (estado.fase === 'fim' && !estado.ata && !estado.erro) fecharLegenda();
  };
}

export function desligarLegenda() {
  if (!ws) {
    if (estado.fase && estado.fase !== 'fim') mudar({ fase: null });
    return;
  }
  mudar({ fase: 'terminando' });
  if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ fim: true }));
  else ws.close();
}

export function alternarLegenda(privado = false) {
  if (legendaLigada()) desligarLegenda();
  else ligarLegenda(privado);
}

/** Liga ou desliga a legenda do texto na tela; com a legenda desligada, liga
 *  as duas. Fica guardado pra próxima. */
export function ligarTelaNaLegenda(valor: boolean) {
  guardarTela(valor);
  if (!ws) {
    if (valor) ligarLegenda(false, true);
    return;
  }
  mudar(valor ? { tela: true } : { tela: false, telaPt: '', telaOriginal: '', telaPrograma: null });
  const conexao = ws;
  const enviar = () => conexao.send(JSON.stringify({ tela: valor }));
  if (conexao.readyState === WebSocket.OPEN) enviar();
  else if (conexao.readyState === WebSocket.CONNECTING) conexao.addEventListener('open', enviar, { once: true });
}

export function alternarTelaNaLegenda() {
  ligarTelaNaLegenda(!estado.tela);
}

/** Liga ou desliga o microfone dele (a voz dele na ata); com a legenda
 *  desligada, liga a legenda com ele. Fica guardado pra próxima. */
export function ligarMicNaLegenda(valor: boolean) {
  guardarMic(valor);
  if (!ws) {
    if (valor) ligarLegenda(false, lerTela(), true);
    return;
  }
  mudar({ mic: valor });
  const conexao = ws;
  const enviar = () => conexao.send(JSON.stringify({ mic: valor }));
  if (conexao.readyState === WebSocket.OPEN) enviar();
  else if (conexao.readyState === WebSocket.CONNECTING) conexao.addEventListener('open', enviar, { once: true });
}

export function alternarMicNaLegenda() {
  ligarMicNaLegenda(!estado.mic);
}

/** Guarda o que foi legendado: vira conversa, e as tarefas dele vão pra lista. */
export async function guardarReuniao() {
  if (!estado.ata || estado.guardando) return;
  mudar({ guardando: true, erro: null });
  const r = await guardarAta(estado.ata.senha);
  if ('erro' in r) {
    mudar({ guardando: false, erro: r.erro });
    return;
  }
  mudar({ guardando: false, guardada: { conversa: r.conversa, titulo: r.titulo, tipo: r.tipo ?? 'Legenda', tarefas: r.tarefas.length } });
  relogioSumir = setTimeout(fecharLegenda, GUARDADA_MS);
}

export function descartarReuniao() {
  if (estado.ata && !estado.guardada) void descartarAta(estado.ata.senha);
  fecharLegenda();
}

/** Some com a legenda (o cartão do fim incluído). */
export function fecharLegenda() {
  clearTimeout(relogioSumir);
  clearTimeout(relogioCalado);
  clearTimeout(relogioTela);
  clearTimeout(relogioAviso);
  mudar(VAZIO);
}

/** Abre a reunião guardada na janela principal. */
export function abrirReuniao() {
  if (!estado.guardada) return;
  window.dispatchEvent(new CustomEvent('solis-abrir-conversa', { detail: estado.guardada.conversa }));
  fecharLegenda();
}

/** "Solis, liga a legenda" / "legenda da reunião" / "desliga a legenda"; com
 *  "tela" ("liga a legenda da tela", "desliga a legenda da tela"), só a do
 *  texto na tela; com "microfone" ("desliga o microfone da legenda"), só o
 *  microfone dele. */
export function pedeLegenda(
  texto: string,
): 'ligar' | 'desligar' | 'ligar-tela' | 'desligar-tela' | 'ligar-mic' | 'desligar-mic' | null {
  if (!/\blegenda/i.test(texto)) return null;
  const tela = /\btela\b/i.test(texto);
  const desligar = /\b(desliga|desligar|para|parar|tira|tirar|fecha|fechar|chega)\b/i.test(texto);
  if (/\bmicrofone\b/i.test(texto) && !tela) return desligar ? 'desligar-mic' : 'ligar-mic';
  if (desligar) return tela ? 'desligar-tela' : 'desligar';
  if (tela && /\b(liga|ligar|abre|abrir|bota|botar|p[õo]e|coloca|colocar|ativa|ativar|mostra|mostrar|quero|traduz)\b|legenda\s+(da|na|do que .*)\s+tela/i.test(texto))
    return 'ligar-tela';
  if (/\b(liga|ligar|abre|abrir|bota|botar|p[õo]e|coloca|colocar|ativa|ativar|mostra|mostrar|quero|traduz)\b|legenda\s+(da|na|pra)\s+reuni/i.test(texto))
    return 'ligar';
  return null;
}
