import { useEffect, useState } from 'react';
import { cameraAberta, type EtapaRecebida } from '../etapas';
import { lerOlhos, mudarOlhos, type Olhos } from '../servidor';
import { Icone } from './icons';

/** Os olhos do Solis na conversa (backend/solis/olhos.py).
 *
 *  - `CameraLigada`: enquanto a câmera está aberta (o instante da foto), o
 *    aviso com o ponto vermelho, como a luz da câmera. Some quando ela fecha.
 *  - `OQueViu`: a foto (ou o print) que foi pro modelo de visão, pequena, pra
 *    ele ver o que o Solis viu. Clicar aumenta.
 *  - `BotaoMemoriaTela`: na caixa de escrever, liga e desliga a memória da
 *    tela; ligada, fica marcada (o sinal de que o último minuto está guardado).
 *
 *  Desenho próprio na moldura do visual novo (decisão do Matheus, 29/11/2026:
 *  sem prints pra aprovação): o chip é o da Legenda e da Pesquisa; o ponto
 *  pisca só por opacidade (docs/PERFORMANCE.md). */

export function CameraLigada({ etapas }: { etapas: EtapaRecebida[] }) {
  if (!cameraAberta(etapas)) return null;
  return (
    <div
      role="status"
      className="inline-flex items-center text-text-primary"
      style={{
        marginTop: 'var(--et-chip-top)',
        height: 'var(--et-chip-h)',
        padding: '0 var(--et-chip-px)',
        gap: 8,
        fontSize: 'var(--et-chip-texto)',
        borderRadius: 999,
        border: '1px solid color-mix(in srgb, var(--erro) 45%, transparent)',
        background: 'color-mix(in srgb, var(--erro) 10%, transparent)',
      }}
    >
      <span aria-hidden className="solis-ponto-camera" />
      Câmera ligada
    </div>
  );
}

export function OQueViu({ etapas }: { etapas: EtapaRecebida[] }) {
  const vistos = etapas.filter((e) => e.etapa === 'visto' && e.imagem).slice(-4);
  const [grande, definirGrande] = useState<number | null>(null);
  if (!vistos.length) return null;
  const daCamera = vistos.every((v) => v.de === 'camera');
  return (
    <div style={{ marginTop: 'var(--et-chip-top)', maxWidth: 'var(--th-texto-max)' }}>
      <div className="text-text-secondary flex items-center" style={{ fontSize: 'var(--et-chip-texto)', gap: 6, marginBottom: 6 }}>
        <Icone nome="visao" tamanho={14} />
        {daCamera ? 'O que eu vi pela câmera' : 'O que eu vi na tela'}
      </div>
      <div className="flex flex-wrap" style={{ gap: 8 }}>
        {vistos.map((v, i) => (
          <button
            key={i}
            type="button"
            onClick={() => definirGrande(grande === i ? null : i)}
            aria-label={grande === i ? 'Diminuir a imagem' : 'Aumentar a imagem'}
            className="border border-divider overflow-hidden"
            style={{ borderRadius: 'var(--et-chip-raio)', padding: 0, lineHeight: 0 }}
          >
            <img
              src={v.imagem}
              alt={v.de === 'camera' ? 'A foto da câmera' : 'O print da tela'}
              style={{
                display: 'block',
                height: grande === i ? 'auto' : 120,
                width: grande === i ? 'min(100%, 360px)' : 'auto',
                maxWidth: '100%',
              }}
            />
          </button>
        ))}
      </div>
    </div>
  );
}

/** O estado dos olhos, relido quando muda (o evento `solis-olhos`) e a cada minuto. */
export function useOlhos(): Olhos | null {
  const [olhos, definirOlhos] = useState<Olhos | null>(null);
  useEffect(() => {
    let vivo = true;
    const ler = () => void lerOlhos().then((o) => vivo && definirOlhos(o));
    ler();
    const t = window.setInterval(ler, 60_000);
    window.addEventListener('solis-olhos', ler);
    return () => {
      vivo = false;
      window.clearInterval(t);
      window.removeEventListener('solis-olhos', ler);
    };
  }, []);
  return olhos;
}

export function BotaoMemoriaTela({ tamanho = 18 }: { tamanho?: number }) {
  const olhos = useOlhos();
  if (!olhos?.memoria_tela.disponivel) return null;
  const ligada = olhos.memoria_tela.ligada;
  const segundos = olhos.memoria_tela.segundos;
  return (
    <button
      type="button"
      onClick={() => void mudarOlhos({ memoria_tela: !ligada })}
      aria-pressed={ligada}
      aria-label="Memória da tela"
      title={
        ligada
          ? `Memória da tela ligada: o último minuto da tela fica só na memória do PC, e vai pro modelo de visão só quando você pergunta ("o que era aquele erro?"). Clique pra desligar e apagar o guardado.`
          : `Memória da tela: o Solis guarda o último minuto (${segundos} s) da tela só na memória do PC, pra você perguntar depois ("o que apareceu agora há pouco?"). Senhas e janelas anônimas ficam de fora.`
      }
      className={`flex items-center justify-center shrink-0 ${ligada ? 'text-accent' : 'text-text-secondary hover:text-text-primary'}`}
      style={{
        height: 'var(--mac-alvo)',
        minWidth: 'var(--mac-alvo)',
        padding: ligada ? '0 12px 0 10px' : 0,
        gap: 6,
        borderRadius: 999,
        fontSize: 'var(--et-dobra-texto)',
        background: ligada ? 'color-mix(in srgb, var(--accent) var(--et-chip-fundo), transparent)' : undefined,
        border: ligada ? '1px solid color-mix(in srgb, var(--accent) var(--et-chip-borda), transparent)' : '1px solid transparent',
      }}
    >
      <Icone nome="visao" tamanho={tamanho} />
      {ligada && 'Tela'}
    </button>
  );
}
