import { useEffect, useState, type ReactNode } from 'react';
import { Botao, Interruptor } from '../components/Controles';
import {
  atalhoDe,
  lerNoWindows,
  mudarAtalho,
  mudarFicar,
  mudarIniciar,
  nomeDoAtalho,
  type NoWindows,
} from '../noWindows';
import { noApp } from '../tauri';

/** Configurações → Geral → No Windows: iniciar com ele, ficar perto do relógio e o
 *  atalho. Só no app; na moldura das outras seções (layout.visualNovo.config). */
export function CartaoNoWindows({
  Linha,
}: {
  Linha: (p: { rotulo: string; dica?: string; children?: ReactNode }) => ReactNode;
}) {
  const [estado, definirEstado] = useState<NoWindows | null>(null);
  const [erro, definirErro] = useState<string | null>(null);
  const [gravando, definirGravando] = useState(false);

  useEffect(() => {
    if (noApp) void lerNoWindows().then(definirEstado, () => {});
  }, []);

  async function mudar(acao: Promise<void>) {
    definirErro(null);
    try {
      await acao;
    } catch (e) {
      definirErro(`Não mudei: ${typeof e === 'string' ? e : 'o Windows não deixou'}.`);
    }
    definirEstado(await lerNoWindows());
  }

  // Escolhendo o atalho: as próximas teclas viram ele; Esc desiste.
  useEffect(() => {
    if (!gravando) return;
    const tecla = (e: KeyboardEvent) => {
      e.preventDefault();
      e.stopPropagation();
      if (e.code === 'Escape') {
        definirGravando(false);
        return;
      }
      const novo = atalhoDe(e);
      if (!novo) return;
      definirGravando(false);
      void mudar(mudarAtalho(novo));
    };
    const saiu = () => definirGravando(false);
    window.addEventListener('keydown', tecla, true);
    window.addEventListener('blur', saiu);
    return () => {
      window.removeEventListener('keydown', tecla, true);
      window.removeEventListener('blur', saiu);
    };
  }, [gravando]);

  if (!estado) return null;
  const falhou = erro ?? (estado.atalho_falhou && `${nomeDoAtalho(estado.atalho)} não pegou: ${estado.atalho_falhou}.`);

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>No Windows</h2>
      {estado.instalado && (
        <>
          <Linha rotulo="Iniciar com o Windows" dica="Abre sem janela, só o ícone perto do relógio">
            <Interruptor ligado={estado.iniciar} rotulo="Iniciar com o Windows" aoTrocar={(v) => void mudar(mudarIniciar(v))} />
          </Linha>
          <Linha rotulo="Continuar ligado ao fechar a janela" dica="Pra sair de vez: botão direito no ícone perto do relógio">
            <Interruptor ligado={estado.ficar} rotulo="Continuar ligado ao fechar a janela" aoTrocar={(v) => void mudar(mudarFicar(v))} />
          </Linha>
        </>
      )}
      <Linha
        rotulo="Atalho pra chamar"
        dica={falhou || (gravando ? 'Aperte as teclas juntas, ou Esc pra desistir' : 'De qualquer programa, no lugar de dizer "Solis"')}
      >
        <div className="flex items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
          <Botao onClick={() => definirGravando(true)}>
            {gravando ? 'Aperte as teclas…' : estado.atalho ? nomeDoAtalho(estado.atalho) : 'Escolher'}
          </Botao>
          {estado.atalho && !gravando && <Botao onClick={() => void mudar(mudarAtalho(''))}>Tirar</Botao>}
        </div>
      </Linha>
    </section>
  );
}
