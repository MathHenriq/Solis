import { useCallback, useEffect, useRef, useState } from 'react';
import { escutaLigada } from './escuta';
import { aoMudarFala, falaAutomatica, marcarFalaAoVivo } from './fala';
import { lerNotas, partesDaFala, pegarFalaUrgente, prepararFala, verNotas, type Nota } from './servidor';
import { PedacoDeFala } from './somAosPedacos';

const CONFERE_MS = 15_000;

/** As notas laterais e o urgente falado (backend/solis/notas.py). O servidor diz o
 *  que é urgente; só a tela sabe se dá pra falar agora: com a escuta ligada (ele usa
 *  a voz), "Responder falando" ligado e nada mais usando o som — `ocupado` é uma
 *  resposta em andamento, o modo Conversa ou a legenda de uma reunião. Sem poder, a
 *  fala espera a próxima conferida; se a hora passar, fica só o aviso do Windows. */
export function useNotas(ocupado: boolean) {
  const [notas, definir] = useState<Nota[]>([]);
  const ocupadoAgora = useRef(ocupado);
  ocupadoAgora.current = ocupado;
  const falando = useRef(false); // o Solis falando qualquer coisa, daqui ou de uma resposta
  useEffect(() => aoMudarFala((f) => (falando.current = f)), []);

  const ler = useCallback(async () => {
    const r = await lerNotas();
    if (!r) return;
    definir(r.notas);
    if (!r.falar || falando.current || ocupadoAgora.current || !escutaLigada() || !falaAutomatica()) return;
    if (await pegarFalaUrgente(r.falar.chave)) await dizer(r.falar.texto, r.falar.quem);
  }, []);
  useEffect(() => {
    void ler();
    const t = window.setInterval(() => void ler(), CONFERE_MS);
    return () => window.clearInterval(t);
  }, [ler]);

  const vista = useCallback(async (id?: number) => {
    definir((n) => (id === undefined ? [] : n.filter((x) => x.id !== id)));
    await verNotas(id);
  }, []);
  return { notas, vista, ler };
}

/** Fala um texto curto fora de uma conversa. A escuta pausa enquanto ele fala. */
async function dizer(texto: string, quem: string) {
  marcarFalaAoVivo(true);
  try {
    for (const parte of (await partesDaFala(texto)) ?? []) {
      const url = await prepararFala(parte, null, quem);
      if (!url || !(await new PedacoDeFala(url).tocar(() => {}))) return;
    }
  } finally {
    marcarFalaAoVivo(false);
  }
}
