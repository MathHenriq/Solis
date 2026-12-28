import { useEffect, useState } from 'react';
import { ehJanelaChamada, ehJanelaLegenda, noApp } from './tauri';

/** Se a janela do Solis está na frente agora: com o foco e visível. Decide quem
 *  mostra a voz (decisão do Matheus, 16/11/2026): na frente, a esfera dentro
 *  do app (EsferaVoz.tsx); atrás ou minimizada, a ilha por cima das outras
 *  janelas (Chamada.tsx). */

// Guardada na bandeja (src-tauri/src/bandeja.rs), a janela some e a página não
// fica sabendo: medido num Windows em 27/12/2026, `hasFocus` seguia verdadeiro e a
// voz apareceria na esfera de uma janela que ninguém vê. O app avisa quando ela
// some e volta; `data-guardada` pausa as animações (index.css).
let guardada = false;
const ouvintes = new Set<() => void>();
function marcar(nova: boolean) {
  guardada = nova;
  document.documentElement.toggleAttribute('data-guardada', nova);
  ouvintes.forEach((o) => o());
}
if (noApp && !ehJanelaChamada && !ehJanelaLegenda) {
  void (async () => {
    const { listen } = await import('@tauri-apps/api/event');
    const { getCurrentWindow } = await import('@tauri-apps/api/window');
    await listen<boolean>('solis://guardada', (e) => marcar(e.payload));
    marcar(!(await getCurrentWindow().isVisible()));
  })().catch(() => {});
}

function agora(): boolean {
  return !guardada && document.visibilityState === 'visible' && document.hasFocus();
}

export function useJanelaEmFrente(): boolean {
  const [emFrente, definir] = useState(agora);
  useEffect(() => {
    const atualizar = () => definir(agora());
    window.addEventListener('focus', atualizar);
    window.addEventListener('blur', atualizar);
    document.addEventListener('visibilitychange', atualizar);
    ouvintes.add(atualizar);
    atualizar();
    return () => {
      window.removeEventListener('focus', atualizar);
      window.removeEventListener('blur', atualizar);
      document.removeEventListener('visibilitychange', atualizar);
      ouvintes.delete(atualizar);
    };
  }, []);
  return emFrente;
}
