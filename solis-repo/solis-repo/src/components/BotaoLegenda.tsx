import { alternarLegenda, legendaLigada, useLegenda } from '../legenda';
import { Icone } from './icons';

/** A legenda ao vivo do que toca no PC (src/legenda.ts), na caixa de escrever: liga
 *  e desliga. Com o cadeado da caixa ligado, a legenda nasce no cadeado (nada
 *  sai do PC). O desenho é o do cadeado e da Pesquisa: ligado, o chip em accent
 *  com o nome. */
export function BotaoLegenda({ privado = false, tamanho = 18 }: { privado?: boolean; tamanho?: number }) {
  const estado = useLegenda();
  const ligada = legendaLigada(estado);
  return (
    <button
      type="button"
      onClick={() => alternarLegenda(privado)}
      aria-pressed={ligada}
      aria-label="Legenda ao vivo"
      title={
        ligada
          ? 'Desligar a legenda'
          : `Legenda ao vivo: o que toca no PC (uma reunião, um vídeo, um jogo), de qualquer língua, aparece em português por cima da tela${
              privado ? ', tudo aqui no PC (cadeado)' : ''
            }. Ou diga "Solis, liga a legenda".`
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
      <Icone nome="legenda" tamanho={tamanho} />
      {ligada && 'Legenda'}
    </button>
  );
}
