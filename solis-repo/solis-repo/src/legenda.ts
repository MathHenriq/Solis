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
 *  empresa: nada entra no Solis sem ele pedir. */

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
  ata: null,
  guardando: false,
  guardada: null,
};

const CALADO_MS = 6000; // sem texto novo por isso: esmaece
const AVISO_MS = 8000;
const GUARDADA_MS = 10000; // o "guardada" fica isso e some

let estado: EstadoLegenda = VAZIO;
const ouvintes = new Set<(e: EstadoLegenda) => void>();
let ws: WebSocket | null = null;
let relogioCalado: ReturnType<typeof setTimeout> | undefined;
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

export function ligarLegenda(privado = false) {
  if (ws) return;
  clearTimeout(relogioSumir);
  // Uma reunião que ficou sem decidir: a nova começa, e a de antes é descartada
  // (ela pediu uma nova legenda sem guardar a outra).
  if (estado.ata && !estado.guardada) void descartarAta(estado.ata.senha);
  mudar({ ...VAZIO, fase: 'conectando', privado });
  const conexao = new WebSocket(urlLegenda(privado));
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
  clearTimeout(relogioAviso);
  mudar(VAZIO);
}

/** Abre a reunião guardada na janela principal. */
export function abrirReuniao() {
  if (!estado.guardada) return;
  window.dispatchEvent(new CustomEvent('solis-abrir-conversa', { detail: estado.guardada.conversa }));
  fecharLegenda();
}

/** "Solis, liga a legenda" / "legenda da reunião" / "desliga a legenda". */
export function pedeLegenda(texto: string): 'ligar' | 'desligar' | null {
  if (!/\blegenda/i.test(texto)) return null;
  if (/\b(desliga|desligar|para|parar|tira|tirar|fecha|fechar|chega)\b/i.test(texto)) return 'desligar';
  if (/\b(liga|ligar|abre|abrir|bota|botar|p[õo]e|coloca|colocar|ativa|ativar|mostra|mostrar|quero|traduz)\b|legenda\s+(da|na|pra)\s+reuni/i.test(texto))
    return 'ligar';
  return null;
}
