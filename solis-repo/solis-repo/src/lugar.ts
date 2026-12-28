import { useEffect } from 'react';
import { aoMudarFala } from './fala';
import { useNivelLigado } from './nivel';
import { avisarVozNoLugar } from './servidor';

/** Conta pro servidor quando o Solis está ouvindo ou falando, pro galpão em 3D mostrar
 *  (docs/ESCRITORIO.md, "nada finge"): só a tela sabe quando o som começa e acaba. Repete
 *  enquanto dura, porque o servidor esquece em 45 s (backend/solis/lugar.py, VOZ_VALE). */
const REPETE_MS = 30_000;

let falando = false;
let ouvindo = false;
let relogio: number | undefined;
let dito: string | null = null;

function contar() {
  const agora = falando ? 'falando' : ouvindo ? 'ouvindo' : null;
  if (agora === dito) return;
  dito = agora;
  window.clearInterval(relogio);
  avisarVozNoLugar(agora);
  if (agora) relogio = window.setInterval(() => avisarVozNoLugar(agora), REPETE_MS);
}

export function useVozNoLugar() {
  const nivel = useNivelLigado();
  useEffect(() => {
    ouvindo = nivel;
    contar();
  }, [nivel]);
  useEffect(
    () =>
      aoMudarFala((fala) => {
        falando = fala;
        contar();
      }),
    [],
  );
}
