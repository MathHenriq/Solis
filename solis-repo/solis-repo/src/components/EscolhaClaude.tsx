import { useEffect, useRef, useState } from 'react';
import { guardarAjustesClaude, lerAjustesClaude, type AjustesClaude } from '../servidor';
import { Icone } from './icons';

/** O modelo do Claude e o quanto ele pensa, no campo de digitar — como o
 *  seletor do Claude Desktop (docs/PARIDADE.md). Vale pra toda resposta do
 *  Claude a partir da próxima; os outros cérebros não mudam.
 *
 *  PROVISÓRIO — desenho próprio (11/11/2026), base no Claude: o nome do modelo
 *  em texto secundário dentro do campo, e o menu abrindo pra cima, na caixa
 *  dos menus do Conhecimento (layout.conhecimento, --kn-menu-*). */

const MODELO: Record<string, string> = { fable: 'Fable', opus: 'Opus', sonnet: 'Sonnet', haiku: 'Haiku' };
const ESFORCO: Record<string, string> = {
  low: 'Pouco',
  medium: 'Médio',
  high: 'Alto',
  xhigh: 'Muito alto',
  max: 'Máximo',
};

/** A altura do menu inteiro, com os modelos e os esforços (medida: 482 px). */
const MENU_H = 500;
/** A largura (--kn-menu-l). */
const MENU_L = 236;

function Opcao({ marcada, aoEscolher, children }: { marcada: boolean; aoEscolher: () => void; children: string }) {
  return (
    <button
      type="button"
      role="menuitemradio"
      aria-checked={marcada}
      onClick={aoEscolher}
      className="flex items-center justify-between w-full text-left text-text-primary hover:bg-[var(--mem-hover)]"
      style={{
        height: 'var(--kn-menu-item-h)',
        padding: '0 var(--kn-menu-item-px)',
        borderRadius: 'calc(var(--kn-menu-raio) - var(--kn-menu-pad))',
        fontSize: 'var(--mac-botao-texto)',
      }}
    >
      {children}
      {marcada && <Icone nome="feito" tamanho="var(--mac-icone)" className="text-accent" />}
    </button>
  );
}

function Titulo({ children }: { children: string }) {
  return (
    <div
      className="text-text-secondary"
      style={{ fontSize: 'var(--et-chip-texto)', padding: '8px var(--kn-menu-item-px) 4px' }}
    >
      {children}
    </div>
  );
}

export function EscolhaClaude() {
  const [ajustes, definirAjustes] = useState<AjustesClaude | null>(null);
  const [aberto, definirAberto] = useState(false);
  const caixa = useRef<HTMLDivElement>(null);
  // Na tela vazia a caixa fica no meio da janela: o menu abre pro lado com mais espaço, e rola
  // se nem ali couber inteiro.
  const [lado, definirLado] = useState({ acima: true, altura: 0, direita: 0 });
  const abrir = () => {
    const r = caixa.current?.getBoundingClientRect();
    if (r) {
      const [cima, baixo] = [r.top, window.innerHeight - r.bottom];
      const acima = cima >= Math.min(MENU_H, baixo);
      // No celular, encostado no botão ele sairia pela esquerda da tela, e por cima da barra do topo.
      definirLado({ acima, altura: (acima ? cima - (window.innerWidth < 768 ? 60 : 0) : baixo) - 16, direita: Math.min(0, r.right - MENU_L - 8) });
    }
    definirAberto((a) => !a);
  };

  useEffect(() => {
    lerAjustesClaude().then(definirAjustes);
  }, []);

  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => !caixa.current?.contains(e.target as Node) && definirAberto(false);
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && definirAberto(false);
    document.addEventListener('mousedown', fora);
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('mousedown', fora);
      document.removeEventListener('keydown', esc);
    };
  }, [aberto]);

  // Sem servidor, ou sem o Claude neste computador, não há o que escolher: o seletor some.
  if (!ajustes?.instalado) return null;

  const escolher = async (modelo: string | null, esforco: string | null) => {
    const novos = await guardarAjustesClaude(modelo, esforco);
    if (novos) definirAjustes(novos);
  };
  const rotulo =
    (ajustes.modelo ? MODELO[ajustes.modelo] ?? ajustes.modelo : 'Claude') +
    (ajustes.esforco ? ` · ${ESFORCO[ajustes.esforco] ?? ajustes.esforco}` : '');

  return (
    <div ref={caixa} className="relative shrink-0">
      <button
        type="button"
        onClick={abrir}
        aria-haspopup="menu"
        aria-expanded={aberto}
        aria-label={`Modelo do Claude: ${rotulo}`}
        title="O modelo do Claude e o quanto ele pensa"
        className="flex items-center text-text-secondary hover:text-text-primary"
        style={{ height: 'var(--mac-alvo)', padding: '0 8px', gap: 4, fontSize: 'var(--mac-botao-texto)', borderRadius: 'var(--mac-botao-raio)' }}
      >
        {rotulo}
        <Icone nome="chevron" tamanho={16} style={{ transform: aberto ? 'rotate(180deg)' : undefined }} />
      </button>
      {aberto && (
        <div
          role="menu"
          aria-label="Modelo do Claude"
          className="absolute z-10 border border-divider bg-canvas overflow-y-auto"
          style={{
            [lado.acima ? 'bottom' : 'top']: 'calc(100% + var(--kn-menu-top))',
            right: lado.direita,
            maxHeight: lado.altura,
            width: 'var(--kn-menu-l)',
            padding: 'var(--kn-menu-pad)',
            borderRadius: 'var(--kn-menu-raio)',
            boxShadow: '0 8px 24px rgb(0 0 0 / 0.25)',
          }}
        >
          <Titulo>Modelo do Claude</Titulo>
          <Opcao marcada={ajustes.modelo === null} aoEscolher={() => escolher(null, ajustes.esforco)}>
            Padrão da conta
          </Opcao>
          {ajustes.modelos.map((m) => (
            <Opcao key={m} marcada={ajustes.modelo === m} aoEscolher={() => escolher(m, ajustes.esforco)}>
              {MODELO[m] ?? m}
            </Opcao>
          ))}
          <div className="border-t border-divider" style={{ margin: '6px 0' }} />
          <Titulo>Quanto ele pensa</Titulo>
          <Opcao marcada={ajustes.esforco === null} aoEscolher={() => escolher(ajustes.modelo, null)}>
            Padrão
          </Opcao>
          {ajustes.esforcos.map((e) => (
            <Opcao key={e} marcada={ajustes.esforco === e} aoEscolher={() => escolher(ajustes.modelo, e)}>
              {ESFORCO[e] ?? e}
            </Opcao>
          ))}
        </div>
      )}
    </div>
  );
}
