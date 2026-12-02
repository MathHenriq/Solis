import { useEffect } from 'react';
import { Legenda } from './components/Legenda';
import { agirNaLegenda, ajustarJanelaDaLegenda, useEstadoDaLegenda } from './tauri';

/** A página da janela `legenda` do app Tauri: só a caixa da legenda, num fundo
 *  transparente, por cima de tudo. O estado vem da janela principal, e os
 *  cliques voltam pra ela (tauri.ts). A janela fica do tamanho da caixa. */
export function JanelaLegenda() {
  const estado = useEstadoDaLegenda();
  useEffect(() => {
    document.documentElement.style.background = 'transparent';
    document.body.style.background = 'transparent';
  }, []);
  if (!estado) return null;
  return <Legenda estado={estado} aoAgir={agirNaLegenda} naJanela aoMedir={medir} />;
}

function medir(largura: number, altura: number) {
  void ajustarJanelaDaLegenda(largura, altura);
}
