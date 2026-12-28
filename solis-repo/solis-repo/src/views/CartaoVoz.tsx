import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Botao, Interruptor, Segmentado } from '../components/Controles';
import { Icone } from '../components/icons';
import { definirEscutaLigada, definirEscutaRapida, escutaLigada, escutaRapida } from '../escuta';
import { TesteEscuta } from './TesteEscuta';
import { VozesFish } from './VozesFish';
import { definirFalaAutomatica, falaAutomatica } from '../fala';
import { nomeDaPessoa } from '../pessoa';
import {
  COMO_LIGAR,
  ajustarFala,
  amostraDeVoz,
  amostraFish,
  escolherVozFish,
  esquecerChaveFish,
  estadoAtivacao,
  estadoFish,
  guardarChaveFish,
  type EstadoFish,
  lerAjustesFala,
  listarCerebros,
  type AjustesFala,
  type EstadoAtivacao,
  lerNotas,
  mudarFalarUrgente,
} from '../servidor';

/** Configurações → Voz: como o Solis fala as respostas.
 *
 *  Desenho próprio, aprovado pelo Matheus em 09/11/2026
 *  (design/voz-configuracoes-validacao.png) — com as peças já aprovadas da tela:
 *  a moldura e as linhas do cartão Aparência (layout.configuracoes), o
 *  segmentado da Navegação e o interruptor da imagem de fundo. Nenhuma medida
 *  nova. O seletor de voz é o select do sistema, na largura e altura do
 *  segmentado, e o "Ouvir" ao lado toca uma amostra da voz (gasta um pedido da
 *  cota do Gemini — dito na dica, pra não ser surpresa). */

const NOME_MODELO: Record<string, string> = {
  'gemini-3.8-flash-lite-tts': 'Flash-Lite',
  'gemini-3.8-flash-tts': 'Flash',
};

function Linha({ rotulo, dica, children }: { rotulo: string; dica?: ReactNode; children?: ReactNode }) {
  return (
    <div
      className="flex items-center justify-between border-t border-divider first:border-t-0"
      style={{ paddingTop: 'var(--cfg-linha-pad)', paddingBottom: 'var(--cfg-linha-pad)', gap: 'var(--cer-controles-gap)' }}
    >
      <div className="min-w-0">
        <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{rotulo}</div>
        {dica && (
          <div
            className="text-text-secondary"
            style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' }}
          >
            {dica}
          </div>
        )}
      </div>
      {children}
    </div>
  );
}

/** "Solis" pra ouvir, sem clicar (backend/solis/ativacao.py). Aprovada pelo
 *  Matheus pelos prints em 09/11/2026 (design/ativacao-validacao.png): a
 *  linha é a mesma das outras do cartão (aprovadas), com o interruptor da
 *  "Responder falando"; o que muda é só o texto, que diz o estado. Quem ouve a
 *  palavra hoje é o Whisper, o mesmo do microfone — nada a configurar. */
function PalavraAtivacao() {
  const [estado, definirEstado] = useState<EstadoAtivacao | null | undefined>(undefined);
  const [ligada, definirLigada] = useState(escutaLigada);

  useEffect(() => {
    estadoAtivacao().then((r) => definirEstado(r.estado === 'ok' ? r.ativacao : null));
  }, []);

  const pronta = !!estado?.motor;
  const dica =
    estado === undefined
      ? ' '
      : estado === null
        ? 'Servidor do Solis desligado.'
        : !pronta
          ? 'Falta o modelo do Whisper, o mesmo do microfone.'
          : ligada
            ? 'Ligada: diga "Solis" e o pedido, sem clicar. O "Solis" é conferido aqui no computador; com internet, só o pedido (o que vem depois dele) vai pra Groq transcrever. O que for privado fica aqui.'
            : 'Diga "Solis" e o pedido, sem clicar. O microfone fica aberto enquanto estiver ligada.';

  return (
    <Linha rotulo="Palavra de ativação" dica={dica}>
      <Interruptor
        ligado={ligada && pronta}
        rotulo="Ouvir a palavra Solis"
        aoTrocar={
          pronta
            ? (v) => {
                definirLigada(v);
                definirEscutaLigada(v);
              }
            : undefined
        }
      />
    </Linha>
  );
}

/** Escuta rápida (17/11/2026, escolha do Matheus): o Whisper na placa de vídeo o
 *  tempo todo (1,2 GB) ou só enquanto é usado. Aprovada pelo Matheus pelos prints
 *  (17/11/2026, design/escuta-rapida-validacao.png): a mesma linha e o mesmo
 *  interruptor das outras do cartão; só o texto é novo. Vale pro Whisper local —
 *  a regra dele é online primeiro, o computador só quando não der. */
function EscutaRapida() {
  const [rapida, definirRapida] = useState(escutaRapida);
  const dica = rapida
    ? 'Ligada: o Whisper que confere o "Solis" fica na placa de vídeo enquanto a escuta estiver ligada (453 MB com internet; 1,2 GB sem) e a primeira chamada responde na hora.'
    : 'Desligada: o Whisper sai da placa de vídeo depois de 10 minutos parado (libera até 1,2 GB), e a primeira chamada depois disso demora de 1 a 7 segundos.';
  return (
    <Linha rotulo="Escuta rápida" dica={dica}>
      <Interruptor
        ligado={rapida}
        rotulo="Escuta rápida"
        aoTrocar={(v) => {
          definirRapida(v);
          definirEscutaRapida(v);
        }}
      />
    </Linha>
  );
}

/** A Fish Audio, em teste (11/11/2026, backend/solis/fala.py): quando tem
 *  chave, fala antes do Gemini. PROVISÓRIO — desenho próprio, com as peças já
 *  aprovadas do cartão: a linha, o "Ouvir", o select na medida do segmentado e
 *  o campo de chave do cartão Cérebros. Precisa do aval do Matheus pelos prints. */
function VozDaFish() {
  const [estado, definirEstado] = useState<EstadoFish | null | undefined>(undefined);
  const [escolhendo, definirEscolhendo] = useState(false);
  const [colando, definirColando] = useState(false);
  const [chave, definirChave] = useState('');
  const [conferindo, definirConferindo] = useState(false);
  const [aviso, definirAviso] = useState<string | null>(null);
  const [ouvindo, definirOuvindo] = useState(false);
  const tocando = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    let vivo = true;
    estadoFish().then((e) => vivo && definirEstado(e));
    return () => {
      vivo = false;
      tocando.current?.pause();
    };
  }, []);
  if (!estado) return null;

  async function salvar() {
    definirConferindo(true);
    definirAviso(null);
    const r = await guardarChaveFish(chave);
    definirConferindo(false);
    if (r === 'recusada') definirAviso('A Fish recusou essa chave. Confira se copiou inteira.');
    else if (!r) definirAviso('Não consegui falar com a Fish agora. Tente de novo em instantes.');
    else {
      definirEstado(r);
      definirColando(false);
      definirChave('');
    }
  }

  async function ouvir() {
    if (ouvindo || !estado) return;
    tocando.current?.pause();
    definirOuvindo(true);
    definirAviso(null);
    const r = await amostraFish(estado.voz);
    if (!r || r === 'sem-voz') {
      definirOuvindo(false);
      definirAviso(r === 'sem-voz' ? 'A Fish não respondeu agora. Tente de novo em instantes.' : 'Não consegui tocar a amostra.');
      return;
    }
    definirAviso(`A Fish levou ${r.segundos.toFixed(1).replace('.', ',')} s pra devolver essa frase.`);
    const url = URL.createObjectURL(r.audio);
    const el = new Audio(url);
    tocando.current = el;
    el.onended = el.onerror = () => {
      URL.revokeObjectURL(url);
      definirOuvindo(false);
    };
    el.play().catch(() => definirOuvindo(false));
  }

  if (!estado.chave) {
    return (
      <Linha
        rotulo="Voz da Fish Audio (em teste)"
        dica={
          aviso ??
          'Grátis por enquanto, sem data pra acabar. Com a chave, ela fala antes do Gemini (o privado continua na voz local).'
        }
      >
        {!colando && <Botao onClick={() => definirColando(true)}>Colar a chave</Botao>}
        {colando && (
          <div className="flex items-center shrink-0" style={{ gap: 'var(--mac-botao-gap)' }}>
            <input
              autoFocus
              type="password"
              value={chave}
              autoComplete="off"
              spellCheck={false}
              onChange={(e) => definirChave(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && chave.trim()) salvar();
                else if (e.key === 'Escape') definirColando(false);
              }}
              placeholder="Cole a chave da Fish"
              aria-label="Chave da Fish Audio"
              className="bg-transparent outline-none text-text-primary placeholder:text-text-secondary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
              style={{
                width: 'var(--cfg-seg-l)',
                fontSize: 'var(--cfg-dica)',
                borderRadius: 'var(--mac-campo-raio)',
                padding: 'var(--mac-campo-py) var(--mac-campo-px)',
              }}
            />
            <Botao tipo="destaque" onClick={salvar} disabled={conferindo || !chave.trim()}>
              {conferindo ? 'Conferindo…' : 'Salvar'}
            </Botao>
            <Botao onClick={() => definirColando(false)}>Cancelar</Botao>
          </div>
        )}
      </Linha>
    );
  }

  return (
    <>
      <Linha
        rotulo="Voz da Fish Audio (em teste)"
        dica={
          <>
            {aviso ?? `Em uso: ${estado.nome ?? 'a padrão da Fish'}. Fala antes do Gemini; o privado continua na voz local.`}{' '}
            <button
              type="button"
              className="text-accent hover:underline"
              onClick={async () => definirEstado((await esquecerChaveFish()) ?? estado)}
            >
              Tirar a chave
            </button>
          </>
        }
      >
        <div className="flex items-center shrink-0" style={{ gap: 'var(--mac-botao-gap)' }}>
          <button
            type="button"
            onClick={ouvir}
            disabled={ouvindo}
            title="Ouvir a voz em uso"
            aria-label="Ouvir a voz da Fish em uso"
            className={`flex items-center justify-center ${ouvindo ? 'text-accent solis-ouvindo' : 'text-text-secondary hover:text-text-primary'}`}
            style={{ width: 'var(--mac-alvo)', height: 'var(--mac-alvo)', borderRadius: 'var(--mac-botao-raio)' }}
          >
            <Icone nome="fala" tamanho="var(--mac-icone)" />
          </button>
          <Botao onClick={() => definirEscolhendo((e) => !e)} aria-expanded={escolhendo}>
            {escolhendo ? 'Fechar' : 'Escolher voz'}
          </Botao>
        </div>
      </Linha>
      {escolhendo && (
        <VozesFish
          emUso={estado.voz}
          aoUsar={async (v) => definirEstado((await escolherVozFish(v.id, v.nome)) ?? estado)}
        />
      )}
    </>
  );
}

export function CartaoVoz() {
  // undefined = perguntando; null = servidor desligado.
  const [ajustes, definirAjustes] = useState<AjustesFala | null | undefined>(undefined);
  const [temChave, definirTemChave] = useState<boolean | null>(null);
  const [auto, definirAuto] = useState(falaAutomatica);
  const [ouvindo, definirOuvindo] = useState(false);
  const [aviso, definirAviso] = useState<string | null>(null);
  const tocando = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    let vivo = true;
    lerAjustesFala().then((a) => vivo && definirAjustes(a));
    listarCerebros().then((l) => vivo && definirTemChave(!!l?.find((c) => c.nome === 'gemini')?.instalado));
    return () => {
      vivo = false;
      tocando.current?.pause();
    };
  }, []);

  async function trocar(campos: { voz?: string; modelo?: string }) {
    const antes = ajustes;
    if (ajustes) definirAjustes({ ...ajustes, ...campos });
    definirAjustes((await ajustarFala(campos)) ?? antes);
  }

  async function ouvir() {
    if (!ajustes || ouvindo) return;
    tocando.current?.pause();
    definirOuvindo(true);
    definirAviso(null);
    const r = await amostraDeVoz(ajustes.voz, nomeDaPessoa());
    if (!r || r === 'sem-voz') {
      definirOuvindo(false);
      definirAviso(
        r === 'sem-voz'
          ? 'Nenhuma voz respondeu agora (Gemini, Ava e a local). Tente de novo em instantes.'
          : 'Não consegui tocar a amostra. O servidor do Solis está ligado?',
      );
      return;
    }
    // Se não foi o Gemini que falou (sem chave, ou cota do dia acabou), quem
    // ouviu precisa saber que aquela não é a voz escolhida.
    if (r.voz !== 'gemini') definirAviso('O Gemini não respondeu agora (cota do dia ou sem chave): essa foi a voz de reserva.');
    const url = URL.createObjectURL(r.audio);
    const el = new Audio(url);
    tocando.current = el;
    el.onended = el.onerror = () => {
      URL.revokeObjectURL(url);
      definirOuvindo(false);
    };
    el.play().catch(() => definirOuvindo(false));
  }

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Voz</h2>
      <p
        className="text-text-secondary"
        style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' }}
      >
        Como o Solis fala as respostas. Primeiro a Fish Audio, se tiver a chave (em teste); depois a voz do Gemini; se
        ele chegar ao limite do dia ou cair, a Ava; sem internet, e sempre que a conversa tiver algo privado, a voz
        local.
      </p>

      {ajustes === null && (
        <p className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cer-linha-pad)' }}>
          Servidor do Solis desligado: a voz fica guardada nele. {COMO_LIGAR}
        </p>
      )}

      {ajustes && (
        <div style={{ marginTop: 'var(--cfg-linha-pad)' }}>
          <VozDaFish />

          <Linha
            rotulo="Voz do Gemini"
            dica={
              temChave === false
                ? 'Sem a chave do Gemini, quem fala é a Ava. Cole a chave em Cérebros, logo acima.'
                : aviso ?? 'Ouvir uma voz gasta um pedido da cota do Gemini.'
            }
          >
            <div className="flex items-center shrink-0" style={{ gap: 'var(--mac-botao-gap)' }}>
              <button
                type="button"
                onClick={ouvir}
                disabled={ouvindo}
                title="Ouvir esta voz"
                aria-label={`Ouvir a voz ${ajustes.voz}`}
                className={`flex items-center justify-center ${ouvindo ? 'text-accent solis-ouvindo' : 'text-text-secondary hover:text-text-primary'}`}
                style={{ width: 'var(--mac-alvo)', height: 'var(--mac-alvo)', borderRadius: 'var(--mac-botao-raio)' }}
              >
                <Icone nome="fala" tamanho="var(--mac-icone)" />
              </button>
              <select
                value={ajustes.voz}
                onChange={(e) => trocar({ voz: e.target.value })}
                aria-label="Voz do Gemini"
                className="solis-data bg-canvas text-text-primary border border-[var(--vn-caixa-borda)] outline-none focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
                style={{
                  width: 'var(--cfg-seg-l)',
                  height: 'var(--cfg-seg-h)',
                  borderRadius: 'var(--cfg-seg-raio)',
                  padding: '0 var(--mac-campo-px)',
                  fontSize: 'var(--cfg-rotulo)',
                }}
              >
                {ajustes.vozes.map((v) => (
                  <option key={v} value={v}>{v}</option>
                ))}
              </select>
            </div>
          </Linha>

          <Linha
            rotulo="Modelo"
            dica="Flash-Lite: cota grátis maior. Flash: um pouco mais natural, mas 10 pedidos por dia no plano grátis."
          >
            <Segmentado
              opcoes={ajustes.modelos.map((m) => [m, NOME_MODELO[m] ?? m] as const)}
              valor={ajustes.modelo}
              aoTrocar={(m) => trocar({ modelo: m })}
              rotulo="Modelo de voz do Gemini"
            />
          </Linha>

          <PalavraAtivacao />
          <EscutaRapida />
          <TesteEscuta />

          <Linha rotulo="Responder falando" dica="Quando você fala com o microfone, a resposta é lida em voz alta">
            <Interruptor
              ligado={auto}
              rotulo="Responder falando"
              aoTrocar={(v) => {
                definirAuto(v);
                definirFalaAutomatica(v);
              }}
            />
          </Linha>
          <FalarUrgente />
        </div>
      )}
    </section>
  );
}

/** O nível urgente (backend/solis/notas.py): o único em que o Solis fala sem ser chamado. */
function FalarUrgente() {
  const [ligado, definir] = useState<boolean | null>(null);
  useEffect(() => {
    void lerNotas().then((n) => n && definir(n.falando));
  }, []);
  if (ligado === null) return null;
  return (
    <Linha
      rotulo="Avisar em voz alta antes de um compromisso"
      dica="10 minutos antes, das 7h às 22h, com a escuta ligada e sem reunião na legenda. O aviso do Windows sai sempre"
    >
      <Interruptor
        ligado={ligado}
        rotulo="Avisar em voz alta antes de um compromisso"
        aoTrocar={(v) => void mudarFalarUrgente(v).then((r) => r !== null && definir(r))}
      />
    </Linha>
  );
}
