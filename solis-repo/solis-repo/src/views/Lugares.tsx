import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Botao } from '../components/Controles';
import { EstadoVazio } from '../components/Tela';
import { LinhaColuna } from '../components/TelaNova';
import { COMO_LIGAR, enderecoDoPredio, listarPredios, type Predio } from '../servidor';

/** Agentes → Lugares: a porta do escritório e do mundo em 3D (backend/solis/lugar.py, LUGARES).
 *
 *  O mundo não é o foco do Solis, então não ocupa a navegação: fica junto de quem trabalha nele.
 *  O lugar instalado abre aqui dentro, por cima do app, e mostra o que é de verdade. O que não
 *  está instalado abre no navegador, pela página particular, e a linha diz o que muda.
 *
 *  PROVISÓRIO — desenho próprio, na moldura do visual novo. */

const MIUDO = { fontSize: 'var(--cfg-dica)', lineHeight: 1.5 } as const;

export function Lugares() {
  const [lista, definirLista] = useState<Predio[] | null | undefined>(undefined);
  const [dentro, definirDentro] = useState<Predio | null>(null);
  useEffect(() => void listarPredios().then(definirLista), []);
  if (lista === null) return <EstadoVazio icone="agentes" titulo="Servidor desligado" corpo={COMO_LIGAR} />;
  if (!lista) return null;
  const faltam = lista.some((p) => !p.instalado);
  return (
    <>
      {lista.map((p) => (
        <LinhaColuna key={p.id} fixa>
          <div className="flex flex-wrap items-center justify-between" style={{ gap: '8px 16px' }}>
            <div className="min-w-0" style={{ flex: '1 1 260px' }}>
              <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)' }}>{p.nome}</p>
              <p className="text-text-secondary" style={{ ...MIUDO, textWrap: 'pretty' }}>{p.faz}</p>
            </div>
            {p.instalado ? (
              <Botao tipo="destaque" aria-label={`Entrar: ${p.nome}`} onClick={() => definirDentro(p)}>Entrar</Botao>
            ) : (
              <a
                href={p.link} target="_blank" rel="noreferrer" aria-label={`Abrir o link: ${p.nome}`}
                className="text-accent hover:underline whitespace-nowrap" style={{ fontSize: 'var(--mac-botao-texto)', padding: '8px 0' }}
              >
                Abrir o link
              </a>
            )}
          </div>
        </LinhaColuna>
      ))}
      {faltam && (
        <p className="text-text-secondary" style={{ ...MIUDO, marginTop: 14, textWrap: 'pretty' }}>
          Os que têm link não estão neste computador. Eles abrem no navegador, com a sua conta do Claude, e por lá não falam com o Solis: a estante fica vazia e
          as janelas acesas são de exemplo.
        </p>
      )}
      {dentro && <Dentro predio={dentro} aoSair={() => definirDentro(null)} />}
    </>
  );
}

/** O lugar por cima do app inteiro. Sem Esc pra sair: dentro dele, Esc solta o mouse. */
function Dentro({ predio, aoSair }: { predio: Predio; aoSair: () => void }) {
  return createPortal(
    <div role="dialog" aria-label={predio.nome} className="fixed inset-0 font-sans" style={{ zIndex: 50, background: '#0c0a08' }}>
      <iframe
        src={enderecoDoPredio(predio.id)} title={predio.nome} allow="fullscreen; autoplay; gamepad"
        ref={(q) => q?.focus()} style={{ width: '100%', height: '100%', border: 0, display: 'block' }}
      />
      <button
        type="button" onClick={aoSair} className="absolute"
        style={{ top: 12, left: 12, minHeight: 36, padding: '0 14px', borderRadius: 8, fontSize: 'var(--mac-botao-texto)', color: '#f3ead6', background: '#14100bd9' }}
      >
        Voltar ao Solis
      </button>
    </div>,
    document.body,
  );
}
