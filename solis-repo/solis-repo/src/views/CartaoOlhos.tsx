import { useEffect, useState } from 'react';
import { Interruptor } from '../components/Controles';
import { lerOlhos, mudarOlhos, type Olhos } from '../servidor';

/** Configurações → Olhos: a câmera sob demanda e a memória da tela
 *  (backend/solis/camera.py, memoria_tela.py, olhos.py), com qualquer cérebro: a
 *  imagem vira texto pelo modelo de visão (o Gemini Flash-Lite primeiro; na
 *  conversa com o cadeado, o do computador).
 *
 *  Desenho próprio na moldura do cartão Controle da tela (CartaoTela.tsx): o
 *  mesmo cartão, uma linha por interruptor. Sem prints pra aprovação (decisão
 *  do Matheus, 29/11/2026). */

export function CartaoOlhos() {
  const [olhos, definirOlhos] = useState<Olhos | null | undefined>(undefined);
  const [erro, definirErro] = useState('');
  useEffect(() => {
    void lerOlhos().then(definirOlhos);
  }, []);

  const trocar = async (mudar: { camera?: boolean; memoria_tela?: boolean }) => {
    definirErro('');
    const r = await mudarOlhos(mudar);
    if (r) definirOlhos(r);
    else definirErro('Não consegui trocar agora: o servidor do Solis não respondeu.');
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Olhos</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        Diga "Solis, olha isso" e ele olha pela câmera ou pela tela, com qualquer cérebro. A imagem vai pro modelo de
        visão (o Gemini, grátis) só na hora em que você pede; na conversa com o cadeado, fica no PC.
      </p>

      {olhos === undefined && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Vendo…</p>}
      {olhos === null && (
        <p className="text-text-secondary" style={{ ...dica, ...linha }}>
          Servidor do Solis desligado. Iniciar com npm run backend.
        </p>
      )}
      {olhos && (
        <>
          <div className="flex items-center justify-between border-t border-divider" style={{ ...linha, gap: 'var(--cer-controles-gap)' }}>
            <div className="min-w-0">
              <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>Câmera, quando você pede</div>
              <div className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
                {!olhos.camera.disponivel
                  ? 'Só funciona no Windows.'
                  : 'Abre só no instante da foto e fecha em seguida. Enquanto está aberta, a luz da câmera acende e a conversa mostra "Câmera ligada"; a foto aparece na resposta. Se o pedido já leu uma página ou um arquivo, ele pergunta antes.'}
              </div>
            </div>
            <Interruptor
              ligado={olhos.camera.ligada}
              rotulo="Câmera, quando você pede"
              aoTrocar={olhos.camera.disponivel ? (v) => void trocar({ camera: v }) : undefined}
            />
          </div>
          <div className="flex items-center justify-between border-t border-divider" style={{ ...linha, gap: 'var(--cer-controles-gap)' }}>
            <div className="min-w-0">
              <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>Memória da tela</div>
              <div className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
                {!olhos.memoria_tela.disponivel
                  ? 'Só funciona no Windows.'
                  : `Guarda o último minuto da tela (${olhos.memoria_tela.segundos} s) só na memória do PC, nunca no disco, pra você perguntar depois ("o que era aquele erro?"). Senhas e janelas anônimas ficam de fora. Desligar apaga o guardado.`}
              </div>
            </div>
            <Interruptor
              ligado={olhos.memoria_tela.ligada}
              rotulo="Memória da tela"
              aoTrocar={olhos.memoria_tela.disponivel ? (v) => void trocar({ memoria_tela: v }) : undefined}
            />
          </div>
        </>
      )}
      {erro && (
        <div className="text-[var(--erro)]" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}>
          {erro}
        </div>
      )}
    </section>
  );
}
