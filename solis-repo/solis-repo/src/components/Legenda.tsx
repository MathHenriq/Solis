import { useEffect, useRef, useState } from 'react';
import type { EstadoLegenda } from '../legenda';
import { Icone } from './icons';

/** A legenda ao vivo do que toca no PC (src/legenda.ts): a caixa preta
 *  translúcida no pé da tela, com o português grande e o original (na língua
 *  que foi dita) embaixo, menor. No fim, a pergunta: guardar no Solis ou
 *  descartar.
 *
 *  Só mostra: quem age é a janela principal (`aoAgir`). No app, isto é o
 *  conteúdo da janela `legenda` (por cima de tudo; arrasta pelo topo); no
 *  navegador, fica no pé da página. Desenho próprio (02/12/2026), números e
 *  porquês em layout.legenda.
 *
 *  Com "Tela" ligado (06/12/2026), o texto em outra língua que apareceu na
 *  janela da frente vem embaixo da do som, num bloco "Na tela", com o nome da
 *  janela; sem ninguém falando, só ele.
 *
 *  Com "Microfone" ligado (06/12/2026, ligado de saída), a voz dele vai pra
 *  ata, marcada "Você:"; na legenda não aparece (ele sabe o que disse). */

export type AcaoLegenda = 'desligar' | 'tela' | 'mic' | 'guardar' | 'descartar' | 'abrir' | 'fechar';

const CHAVE_ORIGINAL = 'solis-legenda-original';

function lerOriginal(): boolean {
  try {
    return localStorage.getItem(CHAVE_ORIGINAL) !== '0';
  } catch {
    return true;
  }
}

const NOME_DO_CAMINHO: Record<string, string> = { gemini: 'Gemini', groq: 'reserva (Groq)', local: 'no PC' };

export function Legenda({
  estado,
  aoAgir,
  naJanela = false,
  aoMedir,
}: {
  estado: EstadoLegenda;
  aoAgir: (acao: AcaoLegenda) => void;
  /** No app: a caixa é a janela inteira, e o topo arrasta a janela. */
  naJanela?: boolean;
  /** O tamanho da caixa (a janela do app acompanha). */
  aoMedir?: (largura: number, altura: number) => void;
}) {
  const [original, definirOriginal] = useState(lerOriginal);
  const caixa = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!aoMedir || !caixa.current) return;
    const medir = new ResizeObserver(([e]) => {
      const r = e.target.getBoundingClientRect();
      aoMedir(Math.ceil(r.width), Math.ceil(r.height));
    });
    medir.observe(caixa.current);
    return () => medir.disconnect();
  }, [aoMedir, estado.fase === null]);

  if (!estado.fase) return null;
  const aoVivo = estado.fase !== 'fim';
  const trocarOriginal = () => {
    definirOriginal((i) => {
      try {
        localStorage.setItem(CHAVE_ORIGINAL, i ? '0' : '1');
      } catch {
        /* sem guardar: vale até fechar */
      }
      return !i;
    });
  };
  const arrastar = naJanela ? { 'data-tauri-drag-region': true } : {};
  const espera =
    estado.fase === 'conectando'
      ? 'Ligando a legenda…'
      : estado.fase === 'terminando'
        ? 'Terminando…'
        : `Ouvindo o som do PC${estado.mic ? ' e você' : ''}${estado.tela ? ', e lendo a tela' : ''}…`;
  const caminho = estado.privado ? 'no PC' : estado.caminho ? NOME_DO_CAMINHO[estado.caminho] : null;
  const naTela = estado.tela && !!(estado.telaPt || estado.telaOriginal);

  return (
    <div className="solis-legenda-faixa font-sans" data-janela={naJanela || undefined}>
      <div ref={caixa} className="solis-legenda" data-calado={(aoVivo && estado.calado) || undefined} role="region" aria-label="Legenda ao vivo">
        <div className="solis-legenda-topo" {...arrastar}>
          <span className="solis-legenda-ponto" data-vivo={(estado.fase === 'ouvindo') || undefined} {...arrastar} />
          <span {...arrastar}>Legenda</span>
          {caminho && (
            <span
              className="solis-legenda-selo"
              title={estado.privado ? 'Cadeado: o som é transcrito e traduzido aqui no PC; nada vai pra nuvem.' : 'Quem está traduzindo agora'}
              {...arrastar}
            >
              {estado.privado && <Icone nome="cadeado" tamanho={11} />}
              {caminho}
            </span>
          )}
          <span style={{ flex: 1, alignSelf: 'stretch' }} {...arrastar} />
          {aoVivo && (
            <button
              type="button"
              className="solis-legenda-botao"
              onClick={() => aoAgir('tela')}
              aria-pressed={estado.tela}
              disabled={estado.fase === 'terminando'}
              title={
                estado.tela
                  ? 'Parar de legendar o texto da tela'
                  : 'Legendar também o que está escrito na tela em outra língua (um programa, um jogo, a legenda de um vídeo)'
              }
            >
              Tela
            </button>
          )}
          {aoVivo && (
            <button
              type="button"
              className="solis-legenda-botao"
              onClick={() => aoAgir('mic')}
              aria-pressed={estado.mic}
              disabled={estado.fase === 'terminando'}
              title={
                estado.mic
                  ? 'O que você fala vai pra ata (não aparece na legenda). Clique pra parar de ouvir o seu microfone.'
                  : 'Ouvir também o seu microfone: o que você falar entra na ata, com as tarefas que você assumir'
              }
            >
              Microfone
            </button>
          )}
          {aoVivo && (
            <button
              type="button"
              className="solis-legenda-botao"
              onClick={trocarOriginal}
              aria-pressed={original}
              title={original ? 'Esconder o original' : 'Mostrar o que foi dito, na língua original'}
            >
              Original
            </button>
          )}
          <button
            type="button"
            className="solis-legenda-botao"
            onClick={() => aoAgir(aoVivo ? 'desligar' : estado.ata && !estado.guardada ? 'descartar' : 'fechar')}
            aria-label={aoVivo ? 'Desligar a legenda' : 'Fechar'}
            title={aoVivo ? 'Desligar a legenda' : 'Fechar'}
            disabled={estado.fase === 'terminando'}
          >
            <Icone nome="adicionar" tamanho={16} style={{ transform: 'rotate(45deg)' }} />
          </button>
        </div>

        {aoVivo ? (
          <>
            {(estado.pt || !naTela) && (
              <p className="solis-legenda-pt" aria-live="polite" data-espera={!estado.pt || undefined}>
                <span>{estado.pt || espera}</span>
              </p>
            )}
            {original && estado.original && (
              <p className="solis-legenda-original">
                <span>{estado.original}</span>
              </p>
            )}
            {naTela && (
              <div className="solis-legenda-tela" data-calado={estado.telaCalado || undefined} data-so={!estado.pt || undefined}>
                <span className="solis-legenda-rotulo">
                  Na tela{estado.telaPrograma ? ` · ${estado.telaPrograma}` : ''}
                </span>
                <p className="solis-legenda-tela-pt" aria-live="polite">
                  <span>{estado.telaPt || estado.telaOriginal}</span>
                </p>
                {original && estado.telaPt && estado.telaOriginal && (
                  <p className="solis-legenda-original">
                    <span>{estado.telaOriginal}</span>
                  </p>
                )}
              </div>
            )}
          </>
        ) : (
          <Fim estado={estado} aoAgir={aoAgir} />
        )}
        {estado.aviso && aoVivo && <p className="solis-legenda-aviso">{estado.aviso}</p>}
      </div>
    </div>
  );
}

function Fim({ estado, aoAgir }: { estado: EstadoLegenda; aoAgir: (acao: AcaoLegenda) => void }) {
  if (estado.guardada) {
    const n = estado.guardada.tarefas;
    return (
      <div className="solis-legenda-fim">
        <p>
          Guardada: {estado.guardada.titulo}
          <small>{n ? `${n} ${n === 1 ? 'tarefa sua foi' : 'tarefas suas foram'} pra lista.` : 'Nenhuma tarefa sua.'}</small>
        </p>
        <button type="button" className="solis-legenda-acao" data-principal onClick={() => aoAgir('abrir')}>
          Abrir
        </button>
      </div>
    );
  }
  if (estado.ata) {
    return (
      <div className="solis-legenda-fim">
        <p>
          {estado.ata.minutos.toLocaleString('pt-BR')} min de legenda. Guardar no Solis?
          <small>
            {estado.erro ??
              (estado.privado
                ? 'O resumo e as suas tarefas são feitos aqui no PC e ficam no Solis, selados.'
                : 'O resumo e as suas tarefas entram no Solis; a transcrição fica junto.')}
          </small>
        </p>
        <button type="button" className="solis-legenda-acao" onClick={() => aoAgir('descartar')} disabled={estado.guardando}>
          Descartar
        </button>
        <button type="button" className="solis-legenda-acao" data-principal onClick={() => aoAgir('guardar')} disabled={estado.guardando}>
          {estado.guardando ? 'Guardando…' : 'Guardar'}
        </button>
      </div>
    );
  }
  return (
    <div className="solis-legenda-fim">
      <p>
        A legenda parou.
        <small>{estado.erro ?? 'Ninguém falou.'}</small>
      </p>
      <button type="button" className="solis-legenda-acao" onClick={() => aoAgir('fechar')}>
        Fechar
      </button>
    </div>
  );
}
