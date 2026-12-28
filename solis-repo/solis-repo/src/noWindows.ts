import { useEffect, useRef } from 'react';
import { noApp } from './tauri';

/** Morar no Windows (27/12/2026): iniciar com ele, ficar perto do relógio e o
 *  atalho de qualquer lugar. Quem faz é o app (src-tauri/src/bandeja.rs); aqui a
 *  tela pergunta como está, muda e ouve o atalho. No navegador nada disto existe. */

export type NoWindows = {
  /** Veio do instalador: no de desenvolvimento, fechar sai e nada inicia sozinho. */
  instalado: boolean;
  iniciar: boolean;
  ficar: boolean;
  /** "Ctrl+Alt+KeyS"; vazio: sem atalho. */
  atalho: string;
  atalho_falhou: string | null;
};

async function pedir<T>(comando: string, args?: Record<string, unknown>): Promise<T> {
  const { invoke } = await import('@tauri-apps/api/core');
  return invoke<T>(comando, args);
}

export const lerNoWindows = () => pedir<NoWindows>('app_estado');
export const mudarIniciar = (ligado: boolean) => pedir<void>('app_iniciar', { ligado });
export const mudarFicar = (ligado: boolean) => pedir<void>('app_ficar', { ligado });
export const mudarAtalho = (atalho: string) => pedir<void>('app_atalho', { atalho });
export const mostrarJanela = () => pedir<void>('app_mostrar');

/** O atalho foi apertado, com qualquer programa na frente. */
export const useAtalho = (aoApertar: () => void) => useEvento('solis://atalho', aoApertar);

/** Clicou na ilha da chamada (outra janela): a conversa abre na janela principal. */
export const useIlhaClicada = (aoClicar: () => void) => useEvento('solis://ilha', aoClicar);

export async function clicarNaIlha() {
  const { emitTo } = await import('@tauri-apps/api/event');
  await emitTo('main', 'solis://ilha');
}

function useEvento(nome: string, aoVir: () => void) {
  const atual = useRef(aoVir);
  atual.current = aoVir;
  useEffect(() => {
    if (!noApp) return;
    let vivo = true;
    let parar = () => {};
    void (async () => {
      const { listen } = await import('@tauri-apps/api/event');
      const p = await listen(nome, () => atual.current());
      if (vivo) parar = p;
      else p();
    })();
    return () => {
      vivo = false;
      parar();
    };
  }, [nome]);
}

const SO_MODIFICADOR = /^(Control|Alt|Shift|Meta|OS)(Left|Right)?$|^AltGraph$/;

/** As teclas apertadas, como o app entende; null enquanto só tem Ctrl, Alt... */
export function atalhoDe(e: Pick<KeyboardEvent, 'code' | 'ctrlKey' | 'altKey' | 'shiftKey' | 'metaKey'>): string | null {
  if (!e.code || SO_MODIFICADOR.test(e.code)) return null;
  return [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', e.metaKey && 'Super', e.code]
    .filter(Boolean)
    .join('+');
}

const NOMES: Record<string, string> = { Super: 'Windows', Space: 'Espaço' };

/** "Ctrl+Alt+KeyS" → "Ctrl + Alt + S". */
export function nomeDoAtalho(atalho: string): string {
  return atalho
    .split('+')
    .map((t) => NOMES[t] ?? t.replace(/^(Key|Digit)(?=.$)/, ''))
    .join(' + ');
}
