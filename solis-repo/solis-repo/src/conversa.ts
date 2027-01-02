import { useCallback, useEffect, useState } from 'react';
import type { EtapaRecebida } from './etapas';
import { respostaFalada } from './fala';
import {
  COMO_LIGAR,
  NOMES_CEREBRO,
  abrirConversa,
  carregarConversa,
  conversar,
  pararResposta,
  type Anexo,
  type Falha,
  type Mensagem,
  type Voto,
} from './servidor';

/** Estado da conversa aberta. Mora no shell (App), não na tela, pra sobreviver
 *  à troca de tela: ir a Modelos e voltar não pode apagar o que foi dito.
 *
 *  O que está guardado de verdade é o banco do servidor; isto aqui é a cópia
 *  que a tela desenha. Ao abrir, o app reabre a conversa mais recente. */

export type Turno = {
  /** Identidade local do turno: as etapas de fundo de uma resposta chegam
   *  depois que a próxima mensagem já pode ter saído, e têm que cair na
   *  resposta certa, não na última. */
  id: number;
  de: 'pessoa' | 'solis';
  hora: string;
  texto: string;
  /** A resposta ainda está chegando. */
  digitando?: boolean;
  /** No lugar da resposta veio um aviso de erro. Não é guardado no banco. */
  falha?: boolean;
  /** O aviso de erro como se fala: pela voz, sem ele era só silêncio (31/12/2026). */
  falar?: string;
  /** Quem respondeu: uma chave de NOMES_CEREBRO ('local', 'claude', 'groq'...). */
  cerebro?: string | null;
  /** A personalidade que respondeu ('eva', 'ed', 'assessor'); vazio = o Solis. */
  personalidade?: string | null;
  /** O agente que respondeu ("Atlas · Pesquisador"), numa conversa dele. */
  agente?: string | null;
  /** O que o servidor fez pra responder, em ordem, com os tempos. */
  etapas?: EtapaRecebida[];
  /** Fala da pessoa: o id dela no banco, pra editar ou refazer. Chega com a
   *  etapa `guardada`; sem ele, a fala não pode ser editada. */
  mensagem?: number;
  /** Os arquivos que foram junto com a fala. */
  anexos?: Anexo[];
  /** Resposta do Solis: o id dela no banco (chega no `fim`) e o voto do Matheus. */
  resposta?: number;
  voto?: Voto;
};

/** ERROR_STATES.md §2: no lugar da resposta, dizendo quem falhou e o que fazer. */
function aviso(falha: Falha): string {
  switch (falha.tipo) {
    case 'sem-servidor':
      return 'Não consegui falar com o servidor do Solis. ' + COMO_LIGAR;
    case 'sem-ollama':
      return 'Não consegui acessar o modelo local. Verificar se o Ollama está rodando.';
    case 'sem-modelo':
      return 'Nenhum modelo de conversa instalado. Baixar um em Modelos locais.';
    case 'sem-cerebro':
      return `O ${falha.cerebro} não respondeu. Verificar o login e a cota dele, ou mandar de novo sem o comando.`;
    case 'cerebro-de-lado': {
      const min = Math.ceil(falha.volta / 60);
      const quando = falha.volta < 90 ? `${falha.volta} segundos` : min < 90 ? `${min} minutos` : `${Math.round(min / 60)} horas`;
      return `Ninguém pôde responder agora. ${falha.cerebro}: ${falha.motivo}, volta em ${quando}. Com outro cérebro ligado em Configurações, eu passo pra ele.`;
    }
    case 'grande-demais': {
      const n = (x: number) => x.toLocaleString('pt-BR');
      return falha.cabem
        ? `Essa mensagem não coube no limite grátis (${falha.cerebro}): ela tem ${n(falha.letras)} letras, e cabem umas ${n(falha.cabem)} por vez. Dá pra mandar em partes, ou ligar outro cérebro em Configurações, que eu passo pra ele.`
        : `Esse pedido não coube no limite grátis (${falha.cerebro}). Uma conversa nova, ou outro cérebro ligado em Configurações, resolve.`;
    }
    case 'nenhum-cerebro':
      return 'Nenhum cérebro ligado neste computador. O caminho mais rápido é a chave grátis da Groq, em Configurações, Cérebros. O modelo local também serve, se o Ollama estiver rodando.';
    case 'cerebro-falhou':
      return `Ninguém pôde responder agora. ${falha.cerebro}: ${falha.motivo}. Mandar de novo, ou ver o cérebro em Configurações.`;
    case 'psia-sem-cerebro':
      return 'A PSIA só responde pelos cérebros que você liberou pra ela e pelo modelo do seu PC, e nenhum respondeu agora. Não mandei pra mais ninguém.';
    case 'privado-sem-local':
      if (falha.noPc)
        return 'Isto só o modelo do seu PC pode ler, e ele está desligado (é o Ollama). Não mandei pra mais ninguém. Conta, hora, lembrete, gasto e agenda eu faço sem ele. Pra outro cérebro ler o que é privado, ligue em Configurações, Cérebros; senha não vai pra nenhum.';
      return 'Nenhum cérebro daqui pode ler isto: ou é uma senha, ou não há ninguém ligado em Configurações, Cérebros, "Quem lê o que é privado". Conta, hora, lembrete, gasto e agenda eu faço assim mesmo.';
  }
}

/** O mesmo aviso, curto, pra quem perguntou falando. Sem servidor não há voz que fale. */
function avisoFalado(falha: Falha): string {
  if (falha.tipo === 'sem-servidor') return '';
  if (falha.tipo !== 'cerebro-de-lado') return aviso(falha);
  const min = Math.ceil(falha.volta / 60);
  const quando = falha.volta < 90 ? `${falha.volta} segundos` : min < 90 ? `${min} minutos` : `${Math.round(min / 60)} horas`;
  return `Ninguém conseguiu me ajudar a responder agora. ${falha.cerebro} volta em ${quando}.`;
}

/** "/claude explica X" chega na tela como "explica X" — igual ao que o servidor
 *  guarda. O comando escolhe quem responde; não faz parte do que foi dito. */
const COMANDO_CEREBRO = new RegExp(`^/(${Object.keys(NOMES_CEREBRO).join('|')})\\s+(?=\\S)`, 'i');
const semComando = (texto: string) => texto.replace(COMANDO_CEREBRO, '');

/** Começa uma conversa nova, como o botão do painel. Ficou de quando não
 *  havia o botão — e continua valendo pra quem prefere o teclado. */
const COMANDO_NOVA = '/nova';

const hora = (d: Date) => d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });

let proximoId = 0;
const novoId = () => ++proximoId;

const turnosDe = (mensagens: Mensagem[], agente: string | null): Turno[] =>
  mensagens.map((m) => ({
    id: novoId(),
    de: m.papel,
    texto: m.texto,
    hora: hora(new Date(m.criada)),
    cerebro: m.cerebro,
    personalidade: m.personalidade ?? null,
    agente: m.personalidade ? null : agente,
    etapas: m.etapas ?? undefined,
    mensagem: m.papel === 'pessoa' ? m.id : undefined,
    resposta: m.papel === 'solis' ? m.id : undefined,
    voto: m.voto ?? null,
    anexos: m.anexos?.length ? m.anexos : undefined,
  }));

export function useConversa() {
  const [turnos, definirTurnos] = useState<Turno[]>([]);
  // null = a próxima mensagem cria uma conversa nova.
  const [conversa, definirConversa] = useState<number | null>(null);
  const [respondendo, definirRespondendo] = useState(false);
  // Muda quando a lista de conversas do painel ficou velha: uma conversa nova
  // nasceu, ou uma antiga ganhou mensagem e sobe pro topo.
  const [versao, definirVersao] = useState(0);

  useEffect(() => {
    let vivo = true;
    carregarConversa().then((c) => {
      if (!vivo || !c) return;
      definirConversa(c.id);
      definirTurnos(turnosDe(c.mensagens, c.agente));
    });
    return () => {
      vivo = false;
    };
  }, []);

  const mudar = (id: number, mudar: (t: Turno) => Turno) =>
    definirTurnos((ts) => ts.map((t) => (t.id === id ? mudar(t) : t)));

  /** A anterior continua no banco; só deixa de ser a aberta. */
  const nova = useCallback(() => {
    definirConversa(null);
    definirTurnos([]);
  }, []);

  /** Volta a uma conversa antiga. Uma resposta ainda chegando na que estava
   *  aberta não se perde: o servidor a termina e guarda, e ela aparece ao
   *  voltar pra lá. */
  const abrir = useCallback(async (id: number) => {
    const c = await abrirConversa(id);
    if (!c) return;
    definirConversa(c.id);
    definirTurnos(turnosDe(c.mensagens, c.agente));
  }, []);

  /** `desde`: editar ou refazer — a thread volta a antes da fala com esse id
   *  no banco (ela e tudo depois saem) e `texto` vai no lugar dela. */
  const enviar = useCallback(
    async (texto: string, desde?: number, anexos?: Anexo[], pesquisa = false, privada = false, emNova = false) => {
      // Só o anexo, sem texto, também vale (como no Claude).
      const limpo = texto.trim() || (anexos?.length ? 'Veja o que eu anexei.' : '');
      if (!limpo || respondendo) return;

      if (limpo === COMANDO_NOVA && desde === undefined) {
        nova();
        return;
      }

      const agora = hora(new Date());
      const id = novoId();
      const pessoa = novoId();
      if (emNova) nova();
      definirTurnos((ts) => {
        const corte = desde === undefined ? -1 : ts.findIndex((t) => t.mensagem === desde);
        return [
          ...(corte === -1 ? ts : ts.slice(0, corte)),
          { id: pessoa, de: 'pessoa', hora: agora, texto: semComando(limpo), anexos: anexos?.length ? anexos : undefined },
          { id, de: 'solis', hora: agora, texto: '', digitando: true, etapas: [] },
        ];
      });
      definirRespondendo(true);
      let terminou = false;

      const falha = await conversar(emNova ? null : conversa, limpo, {
        aoReceber: (pedaco) => mudar(id, (t) => ({ ...t, texto: t.texto + pedaco })),
        aoCriar: definirConversa,
        aoEtapa: (etapa) => {
          if (etapa.etapa === 'guardada') {
            mudar(pessoa, (t) => ({ ...t, mensagem: etapa.pessoa }));
            return;
          }
          // A saída de um comando rodando: a nova toma o lugar da anterior
          // (são o fim da saída inteira até agora, várias por segundo).
          if (etapa.etapa === 'saida') {
            mudar(id, (t) => ({
              ...t,
              etapas: [...(t.etapas ?? []).filter((e) => !(e.etapa === 'saida' && e.id === etapa.id)), etapa],
            }));
            return;
          }
          mudar(id, (t) => ({
            ...t,
            etapas: [...(t.etapas ?? []), { ...etapa, recebida: Date.now() }],
            cerebro: etapa.etapa === 'primeira_palavra' ? etapa.cerebro : t.cerebro,
            personalidade: etapa.etapa === 'personalidade' ? etapa.quem : t.personalidade,
            agente: etapa.etapa === 'personalidade' ? etapa.agente : t.agente,
            digitando: etapa.etapa === 'fim' ? false : t.digitando,
            resposta: etapa.etapa === 'fim' && etapa.mensagem ? etapa.mensagem : t.resposta,
            // Parou antes da primeira palavra: no lugar da resposta, o aviso
            // (texto secundário, como um erro — não é fala do Solis).
            ...(etapa.etapa === 'fim' && etapa.parada && !t.texto
              ? { texto: 'Você parou antes da resposta.', falha: true }
              : {}),
          }));
          // A mensagem já está no banco quando a busca na memória termina: a
          // conversa entra (ou sobe) na lista do painel. E o título, quando o
          // modelo local o dá depois da resposta, troca a primeira fala nela.
          if (etapa.etapa === 'memoria' || etapa.etapa === 'titulo') definirVersao((v) => v + 1);
          // A conversa libera no fim da resposta; o aprendizado e o resumo
          // seguem chegando no mesmo stream sem prender o campo.
          if (etapa.etapa === 'fim') {
            terminou = true;
            definirRespondendo(false);
          }
        },
      }, respostaFalada.proxima, desde, anexos?.map((a) => a.caminho), pesquisa, privada);

      // Depois do `fim` a próxima mensagem já pode estar respondendo: liberar o
      // campo de novo aqui o soltaria no meio dela.
      if (terminou) return;
      mudar(id, (t) =>
        falha ? { ...t, texto: aviso(falha), falar: avisoFalado(falha), digitando: false, falha: true } : { ...t, digitando: false },
      );
      definirRespondendo(false);
    },
    [conversa, respondendo, nova],
  );

  const parar = useCallback(() => {
    if (conversa !== null) void pararResposta(conversa);
  }, [conversa]);

  /** Refaz a última resposta: a última fala da pessoa vai de novo, no lugar
   *  dela mesma. */
  const refazer = useCallback(() => {
    const fala = [...turnos].reverse().find((t) => t.de === 'pessoa');
    if (fala?.mensagem !== undefined) void enviar(fala.texto, fala.mensagem, fala.anexos);
  }, [turnos, enviar]);

  /** Voltar atrás com a conversa junto: a fala com esse id no banco e tudo
   *  depois saem da thread (o servidor já apagou). */
  const cortarDesde = useCallback((desde: number) => {
    definirTurnos((ts) => {
      const corte = ts.findIndex((t) => t.mensagem === desde);
      return corte === -1 ? ts : ts.slice(0, corte);
    });
  }, []);

  return { turnos, respondendo, enviar, conversa, abrir, nova, versao, parar, refazer, cortarDesde };
}
