import { useEffect, useState } from 'react';
import type { FaseChamada } from './components/Chamada';
import type { AcaoLegenda } from './components/Legenda';
import type { EstadoLegenda } from './legenda';
import { aoNivel, escreverNivel } from './nivel';

/** A ponte com o app Tauri (docs/PLANO.md, bloco 1). No navegador nada disto
 *  roda: `noApp` é falso e a ilha aparece dentro da página.
 *
 *  No app, a ilha é OUTRA janela (label `chamada` no tauri.conf.json):
 *  transparente, sem moldura, por cima de tudo e fora da barra de tarefas. A
 *  janela principal — onde a escuta e a conversa moram — mostra ela, põe no
 *  alto e no centro do monitor, e manda por evento a fase, a legenda, a
 *  resposta e o nível da voz (o microfone só existe na janela principal). */

export const noApp = typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;

/** Esta página é a janela da ilha? (index.html?janela=chamada) */
export const ehJanelaChamada = new URLSearchParams(window.location.search).get('janela') === 'chamada';

/** `camera`: a câmera está aberta agora (backend/solis/olhos.py): a ilha mostra. */
export type EstadoIlha = { fase: FaseChamada | null; legenda?: string; resposta?: string; camera?: boolean };

const EVENTO = 'solis://chamada';
const EVENTO_NIVEL = 'solis://nivel';

/** Janela principal: a ilha segue o estado da chamada. */
export function useIlhaNoApp(estado: EstadoIlha) {
  const { fase, legenda, resposta, camera } = estado;
  useEffect(() => {
    if (!noApp) return;
    let vivo = true;
    (async () => {
      const { WebviewWindow } = await import('@tauri-apps/api/webviewWindow');
      const { emitTo } = await import('@tauri-apps/api/event');
      const ilha = await WebviewWindow.getByLabel('chamada');
      if (!ilha || !vivo) return;
      if (fase) {
        await posicionar(ilha);
        await ilha.show();
      }
      await emitTo('chamada', EVENTO, { fase, legenda, resposta, camera } satisfies EstadoIlha);
      // A saída é animada na própria ilha; ela some depois (fase null).
      if (!fase) await ilha.hide();
    })();
    return () => {
      vivo = false;
    };
  }, [fase, legenda, resposta, camera]);

  // O nível da voz vai junto enquanto ouve.
  useEffect(() => {
    if (!noApp || fase !== 'ouvindo') return;
    let parar = () => {};
    (async () => {
      const { emitTo } = await import('@tauri-apps/api/event');
      parar = aoNivel((opacidade, transform) => void emitTo('chamada', EVENTO_NIVEL, { opacidade, transform }));
    })();
    return () => parar();
  }, [fase]);
}

/** No alto e no centro do monitor onde está a janela principal. */
/** No alto e no centro do monitor da janela principal. A largura é a que a
 *  ilha VAI ter lá: com monitores de escalas diferentes (o do Matheus: um a
 *  100% e o do notebook a 125%), o Windows muda o tamanho da janela quando ela
 *  troca de tela — 520 viram 650 —, e o centro calculado com a largura de
 *  antes deixava a ilha ~65 px pro lado (relato dele, 18/11/2026). Depois de
 *  mover, confere a largura de novo e acerta, se mudou. */
function xCentrado(monitor: { x: number; largura: number }, larguraLogica: number, escala: number): number {
  return monitor.x + Math.round((monitor.largura - Math.round(larguraLogica * escala)) / 2);
}

async function posicionar(ilha: {
  outerSize(): Promise<{ width: number }>;
  scaleFactor(): Promise<number>;
  setPosition(p: unknown): Promise<void>;
}) {
  const { currentMonitor, primaryMonitor, PhysicalPosition } = await import('@tauri-apps/api/window');
  const monitor = (await currentMonitor()) ?? (await primaryMonitor());
  if (!monitor) return;
  const tela = { x: monitor.position.x, largura: monitor.size.width };
  const logica = (await ilha.outerSize()).width / (await ilha.scaleFactor());
  await ilha.setPosition(new PhysicalPosition(xCentrado(tela, logica, monitor.scaleFactor), monitor.position.y));
  const { width } = await ilha.outerSize();
  const x = tela.x + Math.round((tela.largura - width) / 2);
  if (x !== xCentrado(tela, logica, monitor.scaleFactor)) await ilha.setPosition(new PhysicalPosition(x, monitor.position.y));
}

// — A legenda ao vivo (src/legenda.ts): outra janela, `legenda` ————————————————
//
// Transparente, sem moldura, por cima de tudo, no pé do monitor. A principal (que
// tem o WebSocket) mostra, põe no lugar e manda o estado; a da legenda mostra e
// devolve os cliques (desligar, guardar...). Ela mesma acompanha o tamanho da
// caixa: a parte transparente de uma janela ainda pega o clique, e uma janela
// maior que a caixa tamparia os botões do Teams/Meet que ficam embaixo.

/** Esta página é a janela da legenda? (index.html?janela=legenda) */
export const ehJanelaLegenda = new URLSearchParams(window.location.search).get('janela') === 'legenda';

const EVENTO_LEGENDA = 'solis://legenda';
const EVENTO_ACAO_LEGENDA = 'solis://legenda-acao';

/** Janela principal: a janela da legenda segue o estado, e os cliques dela voltam. */
export function useLegendaNoApp(estado: EstadoLegenda, aoAgir: (acao: AcaoLegenda) => void) {
  const visivel = estado.fase !== null;
  useEffect(() => {
    if (!noApp) return;
    let parar = () => {};
    let vivo = true;
    (async () => {
      const { listen } = await import('@tauri-apps/api/event');
      const p = await listen<AcaoLegenda>(EVENTO_ACAO_LEGENDA, (e) => aoAgir(e.payload));
      if (vivo) parar = p;
      else p();
    })();
    return () => {
      vivo = false;
      parar();
    };
  }, [aoAgir]);

  useEffect(() => {
    if (!noApp) return;
    void (async () => {
      const { WebviewWindow } = await import('@tauri-apps/api/webviewWindow');
      const janela = await WebviewWindow.getByLabel('legenda');
      if (!janela) return;
      if (visivel) {
        await posicionarNoPe(janela);
        await janela.show();
      } else await janela.hide();
    })();
  }, [visivel]);

  useEffect(() => {
    if (!noApp) return;
    void (async () => {
      const { emitTo } = await import('@tauri-apps/api/event');
      await emitTo('legenda', EVENTO_LEGENDA, estado);
    })();
  }, [estado]);
}

/** No pé do monitor da janela principal, no meio, acima da barra de tarefas. */
async function posicionarNoPe(janela: {
  outerSize(): Promise<{ width: number; height: number }>;
  setPosition(p: unknown): Promise<void>;
}) {
  const { currentMonitor, primaryMonitor, PhysicalPosition } = await import('@tauri-apps/api/window');
  const monitor = (await currentMonitor()) ?? (await primaryMonitor());
  if (!monitor) return;
  const area = monitor.workArea ?? { position: monitor.position, size: monitor.size };
  const { width, height } = await janela.outerSize();
  const pe = Math.round(24 * monitor.scaleFactor); // layout.legenda.bottom
  await janela.setPosition(
    new PhysicalPosition(
      area.position.x + Math.round((area.size.width - width) / 2),
      area.position.y + area.size.height - height - pe,
    ),
  );
}

/** Janela da legenda: o estado que a principal manda. */
export function useEstadoDaLegenda(): EstadoLegenda | null {
  const [estado, definir] = useState<EstadoLegenda | null>(null);
  useEffect(() => {
    let parar = () => {};
    let vivo = true;
    (async () => {
      const { listen } = await import('@tauri-apps/api/event');
      const p = await listen<EstadoLegenda>(EVENTO_LEGENDA, (e) => definir(e.payload));
      if (vivo) parar = p;
      else p();
    })();
    return () => {
      vivo = false;
      parar();
    };
  }, []);
  return estado;
}

/** Janela da legenda: um clique vai pra principal. */
export function agirNaLegenda(acao: AcaoLegenda) {
  void (async () => {
    const { emitTo } = await import('@tauri-apps/api/event');
    await emitTo('main', EVENTO_ACAO_LEGENDA, acao);
  })();
}

/** Janela da legenda: do tamanho da caixa, com o pé e o meio no mesmo lugar
 *  (se ele arrastou, fica onde ele pôs). */
export async function ajustarJanelaDaLegenda(largura: number, altura: number) {
  const { getCurrentWindow, PhysicalPosition, PhysicalSize } = await import('@tauri-apps/api/window');
  const janela = getCurrentWindow();
  const escala = await janela.scaleFactor();
  const [pos, tam] = await Promise.all([janela.outerPosition(), janela.outerSize()]);
  const nova = { width: Math.round(largura * escala), height: Math.round(altura * escala) };
  if (Math.abs(nova.width - tam.width) < 2 && Math.abs(nova.height - tam.height) < 2) return;
  await janela.setSize(new PhysicalSize(nova.width, nova.height));
  await janela.setPosition(
    new PhysicalPosition(pos.x + Math.round((tam.width - nova.width) / 2), pos.y + tam.height - nova.height),
  );
}

/** Janela da ilha: o estado que a principal manda. */
export function useEstadoDaIlha(): EstadoIlha {
  const [estado, definirEstado] = useState<EstadoIlha>({ fase: null });
  useEffect(() => {
    const parar: Array<() => void> = [];
    (async () => {
      const { listen } = await import('@tauri-apps/api/event');
      parar.push(await listen<EstadoIlha>(EVENTO, (e) => definirEstado(e.payload)));
      parar.push(
        await listen<{ opacidade: string; transform: string }>(EVENTO_NIVEL, (e) =>
          escreverNivel(e.payload.opacidade, e.payload.transform),
        ),
      );
    })();
    return () => parar.forEach((p) => p());
  }, []);
  return estado;
}
