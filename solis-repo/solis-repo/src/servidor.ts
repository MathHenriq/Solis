/** Ponto único de conversa com o servidor local (backend/, FastAPI).
 *
 *  As telas não fazem `fetch` direto: recebem um resultado que já diz QUEM
 *  falhou, porque o texto do erro muda com isso (ERROR_STATES.md — "nunca é
 *  vago sobre o que aconteceu"). Servidor desligado e Ollama desligado são
 *  problemas diferentes, com consertos diferentes. */

import { useEffect, useState } from 'react';
import { escrever, ler } from './theme/config';

/** No app do PC (Tauri) e no Vite do dev (porta 1420), o servidor é o do próprio
 *  PC. Aberta pelo endereço de um servidor (o celular abrindo o cérebro na nuvem,
 *  backend/solis/nuvem.py), a tela fala com quem a entregou: o mesmo endereço, e
 *  o cookie do login vai sozinho, até nos WebSockets. */
const NO_PC = 'http://127.0.0.1:8765';
const doServidor =
  typeof window !== 'undefined' &&
  window.location.protocol.startsWith('http') &&
  window.location.port !== '1420' &&
  window.location.hostname !== 'tauri.localhost';
export const BASE = import.meta.env.VITE_SOLIS_SERVIDOR ?? (doServidor ? window.location.origin : NO_PC);
/** A tela veio do servidor (o celular), e não do app do PC. */
export const abertoPeloServidor = doServidor;

/** O que dizer com o servidor desligado. Ele liga junto com o Solis e religa se cair, no
 *  app instalado (src-tauri/src/lib.rs) e no dev (backend/junto.mjs): não há comando a rodar. */
export const COMO_LIGAR = 'Ele religa sozinho em instantes; se não voltar, feche e abra o Solis.';

/** Todo pedido deste arquivo passa por aqui. Sem resposta nenhuma (o servidor caiu, ou ainda está subindo), o Solis
 *  fica de olho e avisa quando ele voltar: antes a tela que tinha perguntado naquele instante dizia "desligado" até ele
 *  trocar de tela (9 de 10 telas, medido em 31/12/2026). */
const fetch: typeof window.fetch = async (...pedido) => {
  try {
    const r = await window.fetch(...pedido);
    if (r.headers.get('X-Solis-Nuvem') === 'fora') {
      const { motivo } = (await r.clone().json().catch(() => ({}))) as { motivo?: string };
      void olharANuvem(motivo || 'A nuvem não respondeu.');
    }
    return r;
  } catch (e) {
    const nome = (e as Error)?.name;
    if (nome !== 'AbortError' && nome !== 'TimeoutError') void olharAVolta();
    throw e;
  }
};

const VOLTOU = 'solis-servidor-voltou';
let olhando = false;

async function olharAVolta() {
  if (olhando) return;
  olhando = true;
  // De 1 em 1 s no começo, que é quando ele está religando; depois, de 5 em 5.
  for (let vez = 0; ; vez++) {
    await new Promise((pronto) => setTimeout(pronto, vez < 30 ? 1000 : 5000));
    if (await window.fetch(`${BASE}/saude`, { signal: AbortSignal.timeout(2000) }).then((r) => r.ok, () => false)) break;
  }
  olhando = false;
  window.dispatchEvent(new Event(VOLTOU));
}

/** Com a casa na nuvem (backend/solis/casa.py), quem pode sumir é ela: o Solis do PC responde, e diz por quê. */
const NUVEM = 'solis-nuvem';
let nuvemFora: string | null = null;

async function olharANuvem(motivo: string) {
  const ja = nuvemFora !== null;
  nuvemFora = motivo;
  window.dispatchEvent(new Event(NUVEM));
  if (ja) return;
  for (let vez = 0; nuvemFora !== null; vez++) {
    await new Promise((pronto) => setTimeout(pronto, vez < 12 ? 5000 : 20000));
    // /pessoa: a rota mais leve que atravessa a ponte. Se ele voltou a morar no PC, ela também responde.
    if (await window.fetch(`${BASE}/pessoa`, { signal: AbortSignal.timeout(12000) }).then((r) => r.ok, () => false)) nuvemFora = null;
  }
  window.dispatchEvent(new Event(NUVEM));
  window.dispatchEvent(new Event(VOLTOU));
}

/** Por que a nuvem não responde agora, ou null. */
export function useNuvemFora(): string | null {
  const [fora, definir] = useState(nuvemFora);
  useEffect(() => {
    const mudou = () => definir(nuvemFora);
    window.addEventListener(NUVEM, mudou);
    return () => window.removeEventListener(NUVEM, mudou);
  }, []);
  return fora;
}

/** Quantas vezes o servidor voltou depois de sumir: como `key` ou dependência, faz a tela perguntar de novo. */
export function useVoltasDoServidor(): number {
  const [voltas, definir] = useState(0);
  useEffect(() => {
    const voltou = () => definir((v) => v + 1);
    window.addEventListener(VOLTOU, voltou);
    return () => window.removeEventListener(VOLTOU, voltou);
  }, []);
  return voltas;
}

/** O que a tela conta pro galpão em 3D: ouvindo, falando ou nada (lugar.ts). Se não
 *  chegar, só o desenho perde o gesto. */
export function avisarVozNoLugar(estado: 'ouvindo' | 'falando' | null) {
  void fetch(`${BASE}/lugar/voz`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ estado }),
  }).catch(() => {});
}

/** Um lugar do mundo em 3D (backend/solis/lugar.py, LUGARES). Instalado, o Solis o serve e ele mostra o que é
 *  de verdade; sem isso, sobra a página particular no navegador. */
export type Predio = { id: string; nome: string; faz: string; link: string; instalado: boolean };

export async function listarPredios(): Promise<Predio[] | null> {
  try {
    const r = await fetch(`${BASE}/predios`);
    return r.ok ? ((await r.json()) as Predio[]) : null;
  } catch {
    return null;
  }
}

export const enderecoDoPredio = (id: string) => `${BASE}/${id}/`;

/** Espera o servidor responder (GET /saude), até `ate` ms. No app instalado ele
 *  sobe junto com a janela e leva uns 2,5 s (medido em 06/12/2026): as telas só
 *  montam depois disso, e não mostram "desligado" à toa na abertura. */
export async function esperarServidor(ate = 20000): Promise<boolean> {
  const fim = Date.now() + ate;
  while (Date.now() < fim) {
    try {
      const r = await fetch(`${BASE}/saude`, { signal: AbortSignal.timeout(1000) });
      if (r.ok) return true;
    } catch {
      // ainda subindo
    }
    await new Promise((pronto) => setTimeout(pronto, 250));
  }
  return false;
}

export type Modelo = {
  nome: string;
  bytes: number;
  quantizacao: string | null;
  contexto: number | null;
  /** Na memória do Ollama agora. Não é o "Em uso" — ver `modeloEmUso`. */
  carregado: boolean;
  embeddings: boolean;
};

export type Resultado<T> =
  | { estado: 'ok'; dados: T }
  | { estado: 'sem-servidor' }
  | { estado: 'sem-ollama' };

export async function listarModelos(): Promise<Resultado<Modelo[]>> {
  let r: Response;
  try {
    r = await fetch(`${BASE}/modelos`);
  } catch {
    // fetch só rejeita quando não houve resposta nenhuma: ninguém na porta.
    return { estado: 'sem-servidor' };
  }
  if (r.status === 503) return { estado: 'sem-ollama' };
  if (!r.ok) return { estado: 'sem-servidor' };
  const corpo = (await r.json()) as { modelos: Modelo[] };
  return { estado: 'ok', dados: corpo.modelos };
}

/** `privada`: selada no banco, e só leem os cérebros que ele liberou (quemLe). */
/** `area`: a personalidade que aprendeu (backend/solis/banco.py); sem ela, o Solis. */
export type Memoria = {
  id: number;
  texto: string;
  tema: string;
  pedido: boolean;
  privada: boolean;
  /** Íntima (backend/solis/psia.py): selada como a privada, e só a PSIA lê. */
  intima?: boolean;
  criada: string;
  area?: string | null;
};

/** `busca`: só as que batem — por palavra, por prefixo e sem diferença de
 *  acento (o índice FTS5 do servidor). */
export async function listarMemorias(busca = ''): Promise<Resultado<Memoria[]>> {
  try {
    const r = await fetch(`${BASE}/memorias${busca.trim() ? `?q=${encodeURIComponent(busca)}` : ''}`);
    if (!r.ok) return { estado: 'sem-servidor' };
    return { estado: 'ok', dados: ((await r.json()) as { memorias: Memoria[] }).memorias };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

/** Troca o texto de uma memória. A memória como ficou, ou null se não deu. */
export async function corrigirMemoria(id: number, texto: string): Promise<Memoria | null> {
  try {
    const r = await fetch(`${BASE}/memorias/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ texto }),
    });
    return r.ok ? ((await r.json()) as { memoria: Memoria }).memoria : null;
  } catch {
    return null;
  }
}

/** Esquece uma memória (a que ela substituiu, se houver, volta a valer). */
export async function esquecerMemoria(id: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/memorias/${id}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

/** Os nomes dos cérebros, num lugar só (o servidor tem o mesmo em
 *  cerebros.NOMES). Daqui saem o "· Groq" embaixo da resposta, o "o Gemini" das
 *  etapas e os comandos /groq, /gemini... que o campo de digitar reconhece. */
export const NOMES_CEREBRO: Record<string, string> = {
  local: 'Modelo local',
  claude: 'Claude',
  codex: 'Codex',
  groq: 'Groq',
  gemini: 'Gemini',
  mistral: 'Mistral',
  openrouter: 'OpenRouter',
};

/** As personalidades (backend/solis/personalidades.py): quem respondeu, no
 *  topo da resposta. O Solis de sempre não leva nome — é o normal. */
export const NOMES_PERSONALIDADE: Record<string, string> = {
  eva: 'Eva',
  ed: 'Ed',
  assessor: 'Assessor',
  psia: 'PSIA',
};

/** A cor de cada uma, a mesma do campo `cor` em backend/solis/personalidades.py
 *  (a esfera da voz): o nome e o símbolo de quem respondeu saem nela, misturada
 *  ao texto (--vn-persona-mix). O teste test_personalidades confere que as duas
 *  listas batem. */
export const CORES_PERSONALIDADE: Record<string, string> = {
  eva: '#C77DFF',
  ed: '#3DDC97',
  assessor: '#F25F5C',
  psia: '#E8A0B4',
};

/** Quem usa este Solis (backend/solis/pessoa.py). `primeira_abertura`: a tela que
 *  pergunta o nome e liga um cérebro ainda não terminou. */
export type Pessoa = { nome: string | null; primeira_abertura: boolean };

async function pessoa(caminho: string, init?: RequestInit): Promise<Pessoa | null> {
  try {
    const r = await fetch(`${BASE}${caminho}`, init);
    return r.ok ? ((await r.json()) as Pessoa) : null;
  } catch {
    return null;
  }
}

/** null: servidor desligado. */
export const lerPessoa = () => pessoa('/pessoa');

export const guardarPessoa = (nome: string) =>
  pessoa('/pessoa', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ nome }),
  });

export const terminarPrimeiraAbertura = () => pessoa('/pessoa/pronta', { method: 'POST' });

/** Um cérebro em Configurações → Cérebros, na ordem em que é tentado.
 *  `pausa.ate` é epoch em segundos: depois de falhar (cota, login, limite
 *  grátis), o cérebro fica de lado até lá. O local nunca desliga nem pausa.
 *  `tipo` api: `instalado` quer dizer que há uma chave guardada (ela mesma
 *  nunca vem pra cá); `modelo` é o que o Solis escolheu entre os do serviço,
 *  `nota` o preço do grátis, `site` onde criar a chave. */
export type Cerebro = {
  nome: string;
  rotulo: string;
  tipo: 'local' | 'cli' | 'api';
  ligado: boolean;
  instalado: boolean;
  pausa: { ate: number; motivo: string } | null;
  modelo?: string | null;
  nota?: string;
  site?: string;
  /** Só do Claude, no servidor: a conta dele entra por um token de um ano (`claude setup-token`). null: ainda não entrou. */
  token?: { vale_ate: string | null };
  /** Só do Codex, no servidor: dá pra entrar na conta do ChatGPT pela tela (backend/solis/entrar_codex.py). */
  entra?: boolean;
};

async function cerebros(caminho: string, init?: RequestInit): Promise<Cerebro[] | null> {
  try {
    const r = await fetch(`${BASE}${caminho}`, init);
    return r.ok ? ((await r.json()) as { cerebros: Cerebro[] }).cerebros : null;
  } catch {
    return null;
  }
}

/** null: servidor desligado. */
export const listarCerebros = () => cerebros('/cerebros');

/** Em dólar por milhão de tokens; o grátis tem zero nos dois. Só a OpenRouter conta. */
export type PrecoDoModelo = { entrada: number; saida: number };
/** `padrao`: o que ele usa quando ninguém escolhe; null: o da conta. Lista vazia: o serviço não contou. */
export type ModelosDoCerebro = { padrao: string | null; modelos: { id: string; rotulo: string; preco?: PrecoDoModelo }[] };

export async function modelosDoCerebro(nome: string): Promise<ModelosDoCerebro | null> {
  try {
    const r = await fetch(`${BASE}/cerebros/${nome}/modelos`);
    return r.ok ? ((await r.json()) as ModelosDoCerebro) : null;
  } catch {
    return null;
  }
}

/** Guarda a ordem e o liga/desliga; devolve a lista como o servidor ficou. */
export const ordenarCerebros = (ordem: Pick<Cerebro, 'nome' | 'ligado'>[]) =>
  cerebros('/cerebros', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ordem: ordem.map(({ nome, ligado }) => ({ nome, ligado })) }),
  });

export const retomarCerebro = (nome: string) => cerebros(`/cerebros/${nome}/retomar`, { method: 'POST' });

/** O servidor confere a chave no próprio serviço antes de guardar. */
export type ResultadoChave =
  | { estado: 'ok'; cerebros: Cerebro[] }
  | { estado: 'recusada' | 'vazia' | 'servico-fora' | 'sem-servidor'; detalhe?: string };

export async function guardarChave(nome: string, chave: string): Promise<ResultadoChave> {
  try {
    const r = await fetch(`${BASE}/cerebros/${nome}/chave`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chave }),
    });
    if (r.ok) return { estado: 'ok', cerebros: ((await r.json()) as { cerebros: Cerebro[] }).cerebros };
    const { erro, detalhe } = (await r.json().catch(() => ({}))) as { erro?: string; detalhe?: string };
    if (erro === 'chave_recusada') return { estado: 'recusada', detalhe };
    if (erro === 'chave_vazia') return { estado: 'vazia' };
    if (erro === 'provedor_fora') return { estado: 'servico-fora' };
    return { estado: 'sem-servidor' };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

export const apagarChave = (nome: string) => cerebros(`/cerebros/${nome}/chave`, { method: 'DELETE' });

export type EntradaCodex = {
  estado: 'parado' | 'pedindo' | 'esperando' | 'entrou' | 'falhou';
  link?: string;
  codigo?: string;
  motivo?: string;
  cerebros?: Cerebro[];
};

async function entradaCodex(method: 'GET' | 'POST'): Promise<EntradaCodex | null> {
  try {
    const r = await fetch(`${BASE}/cerebros/codex/entrar`, { method });
    return r.ok ? ((await r.json()) as EntradaCodex) : null;
  } catch {
    return null;
  }
}
/** Pede o link e o código, que valem 15 minutos. */
export const entrarNoCodex = () => entradaCodex('POST');
export const comoVaiOCodex = () => entradaCodex('GET');
export const sairDoCodex = () => cerebros('/cerebros/codex/entrar', { method: 'DELETE' });

const CHAVE_MODELO = 'solis.modelo';

export function escolherModelo(nome: string): void {
  escrever(CHAVE_MODELO, nome);
}

/** O modelo que a Conversa usa — é o "Em uso" da tela de Modelos.
 *
 *  O escolhido, se ainda estiver instalado; senão o primeiro que conversa. O
 *  padrão existe pra o Solis responder de primeira, sem exigir uma visita a
 *  Modelos antes; e o "Em uso" na tela mostra qual foi, então não é escondido.
 *  Modelo de embeddings não conversa e nunca entra. */
export function modeloEmUso(modelos: Modelo[]): string | null {
  const conversam = modelos.filter((m) => !m.embeddings);
  const escolhido = ler(CHAVE_MODELO);
  return conversam.find((m) => m.nome === escolhido)?.nome ?? conversam[0]?.nome ?? null;
}

/** Uma etapa do que o servidor fez pra responder, com `t` em segundos desde o
 *  pedido (backend/solis/etapas.py). Nomes: memoria, cerebro, processo,
 *  primeira_linha, pensando, primeira_palavra, queda, fim, e depois da
 *  resposta titulo, aprendizado, indexacao, resumo. */
export type Etapa = {
  etapa: string;
  t: number;
  cerebro?: string;
  motivo?: string;
  /** Quanto falta pro limite por minuto de um cérebro voltar (a etapa `esperando`). */
  segundos?: number;
  /** No `encurtado`: o que se cortou foi o começo da conversa, e não uma leitura. */
  conversa?: boolean;
  memorias?: number;
  trechos?: number;
  /** Trechos dos arquivos do Conhecimento que entraram no pedido. */
  arquivos?: number;
  novas?: number;
  /** As memórias guardadas depois da resposta. */
  textos?: string[];
  /** As tarefas tiradas da mensagem depois da resposta. */
  tarefas?: { texto: string; prazo: string | null; hora: string | null }[];
  /** Os compromissos tirados da mensagem depois da resposta. */
  compromissos?: { titulo: string; dia: string; hora: string | null; repete?: string }[];
  vetores?: number;
  resumiu?: boolean;
  /** O título que a conversa ganhou. */
  titulo?: string;
  cortada?: boolean;
  /** Etapa `ferramenta`: qual (listar_pasta, buscar_arquivos, ler_arquivo), em
   *  quê (o caminho ou a busca) e se deu certo. */
  ferramenta?: string;
  alvo?: string;
  ok?: boolean;
  /** Etapa `rapida`: o que foi respondido em código (hora, data, agenda...). */
  tipo?: string;
  /** Etapa `personalidade`: quem responde ('ed'), o nome ('Ed') e se acabou de entrar na conversa. */
  quem?: string;
  nome?: string;
  entrou?: boolean;
  /** Etapas `aprovacao` e `aprovacao_resposta` (backend/solis/agente.py): o
   *  pedido do Claude pra escrever, editar, rodar ou ler fora das pastas, o
   *  resumo dele em português, e o que o Matheus respondeu. */
  id?: string;
  resumo?: string;
  aprovado?: boolean;
  /** Etapa `guardada`: o id da mensagem da pessoa no banco — é por ele que a
   *  tela edita a mensagem ou refaz a resposta. */
  pessoa?: number;
  /** Etapa `fim`: o Matheus parou a resposta no meio. */
  parada?: boolean;
  /** Etapa `fim`: o id da resposta no banco (pro voto). */
  mensagem?: number;
  /** Etapa `aprovacao` de uma edição: o que muda, em diff unificado. */
  diff?: string;
  /** Etapa `modo`: o modo da conversa mudou (o plano aprovado volta pra "pedir"). */
  modo?: string;
  /** Etapa `ferramenta` de um comando: o fim da saída dele. Etapa `saida`
   *  (só ao vivo, não fica no banco): o fim da saída até agora, do comando
   *  `comando`, com o `id` do uso da ferramenta. */
  saida?: string;
  comando?: string;
  /** Etapa `ferramenta` de um comando deixado rodando em segundo plano. */
  fundo?: boolean;
  /** Etapa `aprovacao` pedida por um ajudante (subagente): a tarefa dele. */
  ajudante?: string;
  /** Etapa `aprovacao` pedida por um agente chamado desta conversa: o nome dele. */
  agente?: string;
  /** Etapa `aprovacao` de um conector: o que vai ser mandado (JSON). */
  entrada?: string;
  /** Etapa `aprovacao` do navegador: o site da página aberta ("loja.com.br");
   *  na tela, o programa onde a ação cai ("Bloco de Notas"). */
  site?: string;
  /** Etapa `aprovacao` na tela: o print marcado (data URL). Etapa `visto`
   *  (backend/solis/olhos.py): o que o Solis viu, pequeno (data URL). */
  imagem?: string;
  /** Num comando que publica: o que o Guardião achou no projeto (guardiao.py). */
  guardiao?: Guardiao;
  /** Na aprovação: o arquivo é da parte de outra IA (caderno.py). */
  da_parte?: { dono: string; caminho: string };
  /** No caderno: o que a resposta mudou da parte de outra. */
  fora?: { caminho: string; dono: string }[];
  /** Etapa `camera`: a câmera abriu (true) ou fechou (false). */
  ligada?: boolean;
  /** Etapa `visto`: de onde veio a imagem. */
  de?: 'camera' | 'tela';
  /** Etapa `proibido` (backend/solis/proibido.py): o grupo da lista e o que
   *  bateu ("o site itau.com.br"); nunca o número de cartão ou o CPF. */
  categoria?: string;
  grupo?: string;
  o_que?: string;
  /** Etapa `arquivos`: os documentos que o Claude criou nesta resposta (caminhos). */
  lista?: string[];
  /** Etapa `ferramenta` de uma busca na web: os resultados (as fontes encontradas). */
  links?: { titulo: string; url: string }[];
  /** Etapa `fonte`: uma página que um ajudante leu. */
  url?: string;
  /** Etapa `plano`: a lista de tarefas do Claude como está agora. */
  itens?: { id: string; texto: string; estado: 'pendente' | 'fazendo' | 'feita' }[];
  /** Etapa `fontes`: as fontes da rodada, numa resposta que veio sozinha (o relatório). */
  fontes?: { url: string; titulo: string; lida: boolean }[];
};

/** `cerebro`: quem respondeu — uma chave de NOMES_CEREBRO. Nulo nas falas da
 *  pessoa e nas respostas antigas, de antes de existir mais de um. `etapas`:
 *  nulo nas falas da pessoa e nas respostas de antes das etapas existirem. */
/** Um arquivo anexado a uma mensagem: mora na pasta de trabalho do Solis. */
export type Anexo = { nome: string; caminho: string; tipo: string; tamanho: number };

export type Mensagem = {
  id: number;
  anexos?: Anexo[];
  papel: 'pessoa' | 'solis';
  texto: string;
  criada: string;
  cerebro: string | null;
  /** A personalidade que respondeu (backend/solis/personalidades.py); null = o Solis. */
  personalidade?: string | null;
  etapas: Etapa[] | null;
  /** O voto do Matheus na resposta (1, -1), ou null. */
  voto?: Voto;
};
export type Voto = 1 | -1 | null;

/** O 👍/👎 numa resposta (null tira). false se não deu. */
export async function votarResposta(mensagem: number, voto: Voto): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/mensagens/${mensagem}/voto`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ voto }),
    });
    return r.ok;
  } catch {
    return false;
  }
}
export type Falha =
  | { tipo: 'cerebro-de-lado'; cerebro: string; motivo: string; volta: number }
  /** A mensagem não coube no limite dele: `cabem`, quantas letras dela caberiam (0 = nem assim). */
  | { tipo: 'grande-demais'; cerebro: string; letras: number; cabem: number }
  | { tipo: 'cerebro-falhou'; cerebro: string; motivo: string }
  | { tipo: 'nenhum-cerebro' }
  | { tipo: 'sem-servidor' | 'sem-ollama' | 'sem-modelo' | 'psia-sem-cerebro' }
  | { tipo: 'privado-sem-local'; noPc: boolean }
  /** Um cérebro escolhido com /claude, /groq... não respondeu. */
  | { tipo: 'sem-cerebro'; cerebro: string };

/** A conversa mais recente guardada — o app reabre nela. null quando o servidor
 *  não responde: aí a tela começa vazia, que é o que dá pra mostrar. */
/** O modelo do Claude e o quanto ele pensa. null = o padrão da conta. */
export type AjustesClaude = { modelo: string | null; esforco: string | null; modelos: string[]; esforcos: string[]; instalado: boolean };

export async function lerAjustesClaude(): Promise<AjustesClaude | null> {
  try {
    const r = await fetch(`${BASE}/cerebros/claude/ajustes`);
    return r.ok ? ((await r.json()) as AjustesClaude) : null;
  } catch {
    return null;
  }
}

export async function guardarAjustesClaude(modelo: string | null, esforco: string | null): Promise<AjustesClaude | null> {
  try {
    const r = await fetch(`${BASE}/cerebros/claude/ajustes`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ modelo, esforco }),
    });
    return r.ok ? ((await r.json()) as AjustesClaude) : null;
  } catch {
    return null;
  }
}

/** Manda um arquivo pro servidor antes da mensagem; o caminho volta e vai
 *  junto com ela. null se não deu (servidor fora, grande demais). */
export async function enviarAnexo(arquivo: File): Promise<Anexo | null> {
  try {
    const r = await fetch(`${BASE}/anexos?nome=${encodeURIComponent(arquivo.name || 'colado.png')}`, {
      method: 'POST',
      body: arquivo,
    });
    return r.ok ? ((await r.json()) as Anexo) : null;
  } catch {
    return null;
  }
}

/** A imagem de um anexo já guardado, pra miniatura na fala (o servidor só
 *  serve imagem de dentro da pasta de anexos). undefined se não é imagem. */
export function imagemDoAnexo(a: Anexo): string | undefined {
  return a.tipo?.startsWith('image/') ? `${BASE}/anexos/arquivo?caminho=${encodeURIComponent(a.caminho)}` : undefined;
}

/** A pasta de projeto da conversa e o modo do Claude nela. */
export type Projeto = {
  pasta: string | null;
  modo: 'pedir' | 'aceitar' | 'planejar' | 'entrevistar';
  recentes: string[];
  /** O projeto da conversa (instruções, arquivos fixos, pasta), ou null. */
  projeto: { id: number; nome: string } | null;
};

/** Um projeto: nome, instruções, arquivos fixos e, se quiser, a pasta de código. */
export type ArquivoProjeto = { id: number; nome: string; caminho: string; tipo: string; tamanho: number };
export type ProjetoSolis = {
  id: number;
  nome: string;
  instrucoes: string;
  pasta: string | null;
  /** Na lista: quantos; num projeto aberto: os arquivos. */
  arquivos: number | ArquivoProjeto[];
  conversas?: number;
};

export async function listarProjetos(): Promise<ProjetoSolis[] | null> {
  try {
    const r = await fetch(`${BASE}/projetos`);
    return r.ok ? ((await r.json()) as { projetos: ProjetoSolis[] }).projetos : null;
  } catch {
    return null;
  }
}

export async function lerProjetoSolis(id: number): Promise<ProjetoSolis | null> {
  try {
    const r = await fetch(`${BASE}/projetos/${id}`);
    return r.ok ? ((await r.json()) as ProjetoSolis) : null;
  } catch {
    return null;
  }
}

/** Cria (sem id) ou edita. Erro: 'pasta-inexistente', 'sem-nome' ou null (servidor fora). */
export async function salvarProjetoSolis(
  dados: { id?: number; nome: string; instrucoes: string; pasta: string | null },
): Promise<ProjetoSolis | 'pasta-inexistente' | 'sem-nome' | null> {
  try {
    const r = await fetch(`${BASE}/projetos${dados.id ? `/${dados.id}` : ''}`, {
      method: dados.id ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nome: dados.nome, instrucoes: dados.instrucoes, pasta: dados.pasta }),
    });
    if (r.status === 400) return (await r.json()).erro === 'sem_nome' ? 'sem-nome' : 'pasta-inexistente';
    return r.ok ? ((await r.json()) as ProjetoSolis) : null;
  } catch {
    return null;
  }
}

export async function apagarProjetoSolis(id: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/projetos/${id}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

export async function enviarArquivoProjeto(id: number, arquivo: File): Promise<ArquivoProjeto | null> {
  try {
    const r = await fetch(`${BASE}/projetos/${id}/arquivos?nome=${encodeURIComponent(arquivo.name)}`, {
      method: 'POST',
      body: arquivo,
    });
    return r.ok ? ((await r.json()) as ArquivoProjeto) : null;
  } catch {
    return null;
  }
}

export async function removerArquivoProjeto(id: number, arquivo: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/projetos/${id}/arquivos/${arquivo}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

export async function lerProjeto(conversa: number): Promise<Projeto | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/projeto`);
    return r.ok ? ((await r.json()) as Projeto) : null;
  } catch {
    return null;
  }
}

export async function guardarProjeto(
  conversa: number,
  pasta: string | null,
  modo: Projeto['modo'],
  /** O projeto (id), ou null pra tirar; sem ele, fica o que era. */
  projeto?: number | null,
): Promise<Projeto | 'pasta-inexistente' | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/projeto`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(projeto === undefined ? { pasta, modo } : { pasta, modo, projeto }),
    });
    if (r.status === 400) return 'pasta-inexistente';
    return r.ok ? ((await r.json()) as Projeto) : null;
  } catch {
    return null;
  }
}

/** A última fala depois da qual o Claude mudou arquivo nesta conversa: dela
 *  pra trás, toda fala da pessoa pode voltar atrás. null: nada pra voltar. */
export async function lerVolta(conversa: number): Promise<number | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/voltar`);
    return r.ok ? ((await r.json()) as { ultima: number | null }).ultima : null;
  } catch {
    return null;
  }
}

/** O que voltou (ou voltaria, simulando): os arquivos e as linhas. */
export type Volta = { arquivos: string[]; mais: number; menos: number; erros: string[] };

/** Voltar atrás: os arquivos que o Claude mudou da fala `desde` em diante
 *  voltam a como estavam antes dela; com `conversa`, a conversa volta junto. */
export async function voltarAtras(
  conversa: number,
  desde: number,
  opcoes: { simular?: boolean; conversa?: boolean } = {},
): Promise<Volta | 'respondendo' | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/voltar`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ desde, simular: !!opcoes.simular, conversa: !!opcoes.conversa }),
    });
    if (r.status === 409) return 'respondendo';
    return r.ok ? ((await r.json()) as Volta) : null;
  } catch {
    return null;
  }
}

/** Um arquivo mudado no repositório: M mudou, A novo, D apagado, R
 *  renomeado, U em conflito, ? fora do git. */
export type ArquivoGit = { caminho: string; status: string; mais: number; menos: number };

/** O git da pasta de projeto da conversa. */
export type Git =
  | { repo: false }
  | {
      repo: true;
      raiz: string;
      ramo: string;
      upstream: string | null;
      frente: number;
      atras: number;
      arquivos: ArquivoGit[];
      gh: boolean;
    };

export async function lerGit(conversa: number): Promise<Git | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/git`);
    return r.ok ? ((await r.json()) as Git) : null;
  } catch {
    return null;
  }
}

export async function lerDiffGit(conversa: number, arquivo: string): Promise<string | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/git/diff?arquivo=${encodeURIComponent(arquivo)}`);
    return r.ok ? ((await r.json()) as { diff: string }).diff : null;
  } catch {
    return null;
  }
}

/** O que o Guardião achou num projeto (backend/solis/guardiao.py). */
export type Guardiao = {
  olhados: number;
  inteiro: boolean;
  graves: number;
  achados: { nivel: 'grave' | 'atencao'; arquivo: string; linha: number | null; commit?: string; o_que: string; por_que: string; como: string }[];
};

/** Commit, push ou PR. Erro do git: `{ erro }` com o que ele disse. O push com algo
 *  grave para e devolve o `guardiao`; `mesmoAssim` é ele tendo lido e enviado. */
export async function acaoGit(
  conversa: number,
  acao: 'commit' | 'push' | 'pr',
  mensagem?: string,
  mesmoAssim = false,
): Promise<
  { ok: true; dados: { hash?: string; mensagem?: string; url?: string } } | { ok: false; erro: string; guardiao?: Guardiao }
> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/git/${acao}${mesmoAssim ? '?mesmo_assim=true' : ''}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: acao === 'commit' ? JSON.stringify({ mensagem }) : undefined,
    });
    const corpo = await r.json();
    return r.ok ? { ok: true, dados: corpo } : { ok: false, erro: corpo.motivo ?? 'não deu', guardiao: corpo.guardiao };
  } catch {
    return { ok: false, erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

/** As bibliotecas que as skills de documento usam (docx, xlsx, pptx, pdf). */
export type EstadoDocumentos = {
  pronto: boolean;
  falta: string[];
  pasta: string;
  node: boolean;
  python: boolean;
  /** O LibreOffice (converter e recalcular, backend/solis/escritorio.py). */
  libreoffice?: EstadoLibreOffice;
};

export type EstadoLibreOffice = {
  pronto: boolean;
  onde: 'solis' | 'sistema' | null;
  versao: string | null;
  preparando: { fase: 'procurando' | 'baixando' | 'extraindo' | 'aquecendo'; feito: number; total: number } | null;
  erro: string | null;
  pode_preparar: boolean;
};

/** Adianta o download do LibreOffice (volta na hora; acompanhar pelo lerDocumentos). */
export async function prepararLibreOffice(): Promise<EstadoLibreOffice | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/documentos/libreoffice`, { method: 'POST' });
    const corpo = await r.json();
    return r.ok ? (corpo as EstadoLibreOffice) : { erro: corpo.motivo ?? 'não deu' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

export async function lerDocumentos(): Promise<EstadoDocumentos | null> {
  try {
    const r = await fetch(`${BASE}/documentos`);
    return r.ok ? ((await r.json()) as EstadoDocumentos) : null;
  } catch {
    return null;
  }
}

/** Baixa e instala as bibliotecas (um ou dois minutos). Erro: o motivo. */
export async function prepararDocumentos(): Promise<EstadoDocumentos | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/documentos/preparar`, { method: 'POST' });
    const corpo = await r.json();
    return r.ok ? (corpo as EstadoDocumentos) : { erro: corpo.motivo ?? 'não deu' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

/** O conteúdo de um artefato (.html ou .svg) pro painel ao lado da conversa. */
export async function lerArtefato(caminho: string): Promise<{ tipo: 'html' | 'svg'; texto: string } | null> {
  try {
    const r = await fetch(`${BASE}/arquivos/conteudo?caminho=${encodeURIComponent(caminho)}`);
    return r.ok ? ((await r.json()) as { tipo: 'html' | 'svg'; texto: string }) : null;
  } catch {
    return null;
  }
}

/** Abre o documento no programa do Windows, ou mostra na pasta. */
export async function abrirArquivo(caminho: string, pasta = false): Promise<boolean> {
  // No celular, o arquivo mora no servidor: ele baixa e o aparelho abre.
  if (abertoPeloServidor) return !!window.open(`${BASE}/arquivos/baixar?caminho=${encodeURIComponent(caminho)}`, '_blank');
  try {
    const r = await fetch(`${BASE}/arquivos/abrir`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ caminho, pasta }),
    });
    return r.ok;
  } catch {
    return false;
  }
}

/** Um conector da conta do claude.ai que o Claude do Solis usa. */
export type Conector = {
  nome: string;
  estado: 'conectado' | 'precisa_entrar' | 'conectando' | 'falhou';
  ferramentas: number;
  so_leem: number;
};

/** null: o servidor não respondeu (ou não conseguiu ler). */
export async function listarConectores(atualizar = false): Promise<Conector[] | null> {
  try {
    const r = await fetch(`${BASE}/conectores${atualizar ? '?atualizar=true' : ''}`);
    return r.ok ? ((await r.json()) as { conectores: Conector[] }).conectores : null;
  } catch {
    return null;
  }
}

/** Um comando que o Claude deixou rodando em segundo plano, ou um ajudante
 *  (subagente) trabalhando: o que ele faz `agora` e as últimas ações. */
export type ComandoFundo = {
  id: string;
  tipo?: 'comando' | 'ajudante';
  comando: string;
  descricao: string;
  segundos: number;
  saida: string;
  agora?: { ferramenta: string; alvo: string } | null;
  passos?: { ferramenta: string; alvo: string; ok: boolean }[];
};

/** O que roda em segundo plano na conversa, e a resposta que o Claude começou
 *  sozinho quando um comando acabou (texto e etapas até agora). */
export type Fundo = {
  comandos: ComandoFundo[];
  resposta: { texto: string; etapas: Etapa[] } | null;
  /** Cartões de um ajudante que pediu aprovação sem resposta em andamento. */
  aprovacoes?: Etapa[];
};

export async function lerFundo(conversa: number): Promise<Fundo | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/fundo`);
    return r.ok ? ((await r.json()) as Fundo) : null;
  } catch {
    return null;
  }
}

export async function pararFundo(conversa: number, tarefa: string): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/fundo/${encodeURIComponent(tarefa)}/parar`, { method: 'POST' });
    return r.ok;
  } catch {
    return false;
  }
}

/** Para a resposta em andamento. O que já chegou fica guardado. */
export async function pararResposta(conversa: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/conversas/${conversa}/parar`, { method: 'POST' })).ok;
  } catch {
    return false;
  }
}

/** O Matheus respondeu o cartão de aprovação. False se o pedido já tinha
 *  acabado (respondido, ou passou o tempo) ou o servidor não respondeu. */
export async function responderAprovacao(id: string, aprovar: boolean, sempre = false): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/aprovacoes/${encodeURIComponent(id)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ aprovar, sempre }),
    });
    return r.ok;
  } catch {
    return false;
  }
}

export async function carregarConversa(): Promise<{ id: number | null; mensagens: Mensagem[]; agente: string | null } | null> {
  try {
    const r = await fetch(`${BASE}/conversas/atual`);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

/** Uma conversa na lista do painel. `atualizada`: a hora da última mensagem. */
export type ResumoConversa = { id: number; titulo: string; atualizada: string };

/** As conversas do painel, da mais recente pra mais antiga. `busca` procura no
 *  título e no texto. Servidor fora: lista vazia — o painel não tem o que
 *  mostrar, e o aviso de servidor desligado já aparece na própria conversa. */
export async function listarConversas(busca = ''): Promise<ResumoConversa[]> {
  try {
    const r = await fetch(`${BASE}/conversas?q=${encodeURIComponent(busca)}`);
    return r.ok ? ((await r.json()) as { conversas: ResumoConversa[] }).conversas : [];
  } catch {
    return [];
  }
}

/** Outro nome pra conversa. null: não deu. */
export async function renomearConversa(id: number, titulo: string): Promise<string | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ titulo }),
    });
    return r.ok ? ((await r.json()) as { titulo: string }).titulo : null;
  } catch {
    return null;
  }
}

/** Apaga a conversa (e os anexos; as memórias ficam). 'respondendo': espere acabar. */
export async function apagarConversa(id: number): Promise<true | 'respondendo' | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${id}`, { method: 'DELETE' });
    if (r.status === 409) return 'respondendo';
    return r.ok ? true : null;
  } catch {
    return null;
  }
}

export async function abrirConversa(id: number): Promise<{ id: number; mensagens: Mensagem[]; agente: string | null } | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${id}`);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

export type Ouvintes = {
  aoReceber: (pedaco: string) => void;
  aoEtapa: (etapa: Etapa) => void;
  aoCriar: (id: number) => void;
};

/** O erro que o servidor manda dentro do stream, já aberto, no lugar da
 *  resposta. Mesmos nomes do JSON de erro das outras rotas. */
function falhaDoStream(e: { erro: string; cerebro?: string; motivo?: string; volta?: number; letras?: number; cabem?: number; no_pc?: boolean }): Falha {
  if (e.erro === 'cerebro_de_lado')
    return { tipo: 'cerebro-de-lado', cerebro: e.cerebro ?? 'cérebro', motivo: e.motivo ?? 'sem motivo', volta: e.volta ?? 60 };
  if (e.erro === 'grande_demais') return { tipo: 'grande-demais', cerebro: e.cerebro ?? 'cérebro', letras: e.letras ?? 0, cabem: e.cabem ?? 0 };
  if (e.erro === 'nenhum_cerebro') return { tipo: 'nenhum-cerebro' };
  if (e.erro === 'cerebro_falhou') return { tipo: 'cerebro-falhou', cerebro: e.cerebro ?? 'cérebro', motivo: e.motivo ?? 'sem motivo' };
  if (e.erro === 'cerebro_indisponivel') return { tipo: 'sem-cerebro', cerebro: e.cerebro ?? 'cérebro' };
  if (e.erro === 'modelo_inexistente') return { tipo: 'sem-modelo' };
  if (e.erro === 'ollama_indisponivel') return { tipo: 'sem-ollama' };
  if (e.erro === 'privado_sem_local') return { tipo: 'privado-sem-local', noPc: !!e.no_pc };
  if (e.erro === 'psia_sem_cerebro') return { tipo: 'psia-sem-cerebro' };
  return { tipo: 'sem-servidor' };
}

/** Manda uma mensagem e entrega a resposta pedaço a pedaço em `aoReceber`, e
 *  cada etapa do que o servidor está fazendo em `aoEtapa`.
 *
 *  Só a mensagem nova vai: o histórico mora no banco, do lado do servidor, e é
 *  ele que o monta — e é ele que decide quem responde (modelo local, Claude ou
 *  Codex); a etapa `primeira_palavra` diz qual foi. `conversa` null cria uma
 *  conversa nova antes, e o id dela volta por `aoCriar`. A resposta termina na
 *  etapa `fim`, mas a promessa só resolve quando o stream fecha, depois das
 *  etapas de fundo (aprendizado, resumo). Devolve null quando deu certo, ou
 *  QUEM falhou. Um corte no meio da resposta não é falha: o texto só termina
 *  onde parou. */
/** `voz`: a mensagem veio pela voz e a resposta vai ser falada — o servidor
 *  pede uma resposta curta e direta (ollama.VOZ). */
/** `desde`: editar uma mensagem ou refazer a resposta — a conversa volta a
 *  antes da mensagem `desde` (da pessoa) e `texto` vai no lugar dela. */
export async function conversar(
  conversa: number | null,
  texto: string,
  ouvintes: Ouvintes,
  voz = false,
  desde?: number,
  anexos: string[] = [],
  /** O botão Pesquisa: pesquisa longa, pelo Claude, com as fontes. */
  pesquisa = false,
  /** O cadeado: a mensagem é privada (só o modelo local, guardada selada). */
  privada = false,
): Promise<Falha | null> {
  const lista = await listarModelos();
  if (lista.estado === 'sem-servidor') return { tipo: 'sem-servidor' };
  // Ollama fora não é mais fim de conversa: o Claude ou o Codex ainda podem
  // responder. Sem modelo local, o servidor simplesmente não tenta o local.
  const modelo = lista.estado === 'ok' ? modeloEmUso(lista.dados) : null;
  if (lista.estado === 'ok' && !modelo) return { tipo: 'sem-modelo' };

  let r: Response;
  try {
    if (conversa === null) {
      const criada = await fetch(`${BASE}/conversas`, { method: 'POST' });
      if (!criada.ok) return { tipo: 'sem-servidor' };
      conversa = ((await criada.json()) as { id: number }).id;
      ouvintes.aoCriar(conversa);
    }
    r = await fetch(`${BASE}/conversas/${conversa}/mensagens`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        modelo: modelo ?? '',
        texto,
        voz,
        anexos,
        ...(desde !== undefined ? { desde } : {}),
        ...(pesquisa ? { pesquisa } : {}),
        ...(privada ? { privada } : {}),
      }),
    });
  } catch {
    return { tipo: 'sem-servidor' };
  }
  // A conversa sumir do banco (o arquivo foi apagado com o app aberto) não é
  // culpa de ninguém: começa outra e manda de novo.
  // Na edição, 404 é a mensagem que não existe mais: começar outra conversa
  // jogaria fora o resto.
  if (r.status === 404 && desde === undefined) return conversar(null, texto, ouvintes, voz);
  if (!r.ok || !r.body) return { tipo: 'sem-servidor' };

  // NDJSON: um evento por linha — {"texto"}, {"etapa"} ou {"erro"}. Uma linha
  // pode chegar partida entre dois pedaços da rede; o resto espera o próximo.
  const leitor = r.body.getReader();
  // `stream: true` porque um acento pode chegar partido entre dois pedaços.
  const decodificador = new TextDecoder();
  let resto = '';
  let falha: Falha | null = null;
  const tratar = (linha: string) => {
    if (!linha.trim()) return;
    const e = JSON.parse(linha) as { texto?: string; etapa?: string; erro?: string };
    if (e.texto !== undefined) ouvintes.aoReceber(e.texto);
    else if (e.erro !== undefined) falha = falhaDoStream(e as { erro: string });
    else if (e.etapa !== undefined) ouvintes.aoEtapa(e as Etapa);
  };
  try {
    for (;;) {
      const { done, value } = await leitor.read();
      if (done) break;
      const linhas = (resto + decodificador.decode(value, { stream: true })).split('\n');
      resto = linhas.pop() ?? '';
      linhas.forEach(tratar);
    }
    tratar(resto);
  } catch {
    /* conexão caiu no meio: fica o que chegou */
  }
  return falha;
}

/** Um arquivo do Conhecimento. `indexados < trechos` = ainda virando vetor
 *  (o "Indexando… 64%" da tela). `paginas` só no PDF; `url` só na página web. */
export type Documento = {
  id: number;
  nome: string;
  tipo: 'pdf' | 'nota' | 'web';
  url: string | null;
  paginas: number | null;
  bytes: number;
  privado: boolean;
  criado: string;
  trechos: number;
  indexados: number;
  /** É um livro .epub: as `paginas` são os capítulos. */
  livro: boolean;
  /** De quem é a fonte ('ed', ou 'a12', o agente 12). Vazio: de todos. */
  donos: string[];
  /** Páginas escaneadas (imagem) do PDF, e quantas o OCR já leu. */
  escaneadas: number;
  lidas: number;
  /** Por que a leitura das escaneadas não anda: o Ollama fora, ou nada neste
   *  computador lê imagem. Só vem na lista (GET), e só enquanto falta página. */
  leitura_parada?: 'ollama' | 'ocr' | null;
};

export async function listarDocumentos(busca = ''): Promise<Resultado<Documento[]>> {
  try {
    const r = await fetch(`${BASE}/conhecimento${busca.trim() ? `?q=${encodeURIComponent(busca)}` : ''}`);
    if (!r.ok) return { estado: 'sem-servidor' };
    return { estado: 'ok', dados: ((await r.json()) as { documentos: Documento[] }).documentos };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

export type ResultadoArquivo =
  | { estado: 'ok'; documento: Documento }
  | { estado: 'nao-leu'; motivo: string }
  | { estado: 'ja-existe' }
  | { estado: 'sem-servidor' };

/** O arquivo vai cru no corpo, como está no disco; o servidor lê e corta. */
export async function adicionarDocumento(arquivo: File, privado = false, dono?: string): Promise<ResultadoArquivo> {
  try {
    const r = await fetch(
      `${BASE}/conhecimento?nome=${encodeURIComponent(arquivo.name)}&privado=${privado}${dono ? `&dono=${dono}` : ''}`,
      { method: 'POST', body: arquivo },
    );
    if (r.ok) return { estado: 'ok', documento: ((await r.json()) as { documento: Documento }).documento };
    const corpo = (await r.json().catch(() => ({}))) as { erro?: string; motivo?: string };
    if (corpo.erro === 'nao_leu') return { estado: 'nao-leu', motivo: corpo.motivo ?? '' };
    if (corpo.erro === 'ja_existe') return { estado: 'ja-existe' };
    return { estado: 'sem-servidor' };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

/** O servidor baixa o endereço e tira o conteúdo principal da página. */
export async function adicionarPagina(url: string, privado = false): Promise<ResultadoArquivo> {
  try {
    const r = await fetch(`${BASE}/conhecimento/pagina`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, privado }),
    });
    if (r.ok) return { estado: 'ok', documento: ((await r.json()) as { documento: Documento }).documento };
    const corpo = (await r.json().catch(() => ({}))) as { erro?: string; motivo?: string };
    if (corpo.erro === 'nao_leu') return { estado: 'nao-leu', motivo: corpo.motivo ?? '' };
    if (corpo.erro === 'ja_existe') return { estado: 'ja-existe' };
    return { estado: 'sem-servidor' };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

export async function marcarDocumentoPrivado(id: number, privado: boolean): Promise<Documento | null> {
  try {
    const r = await fetch(`${BASE}/conhecimento/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ privado }),
    });
    return r.ok ? ((await r.json()) as { documento: Documento }).documento : null;
  } catch {
    return null;
  }
}

/** Quem pode ter a própria base: as personalidades e os agentes (backend/solis/bases.py). */
export type Dono = { id: string; nome: string };

export async function listarDonos(): Promise<Dono[]> {
  try {
    const r = await fetch(`${BASE}/conhecimento/donos`);
    return r.ok ? ((await r.json()) as { donos: Dono[] }).donos : [];
  } catch {
    return [];
  }
}

export async function mudarDonos(id: number, donos: string[]): Promise<Documento | null> {
  try {
    const r = await fetch(`${BASE}/conhecimento/${id}/donos`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ donos }),
    });
    return r.ok ? ((await r.json()) as { documento: Documento }).documento : null;
  } catch {
    return null;
  }
}

export async function apagarDocumento(id: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/conhecimento/${id}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

// — Tarefas ———————————————————————————————————————————————————————————————————————

export type Tarefa = {
  id: number;
  texto: string;
  /** Data local, AAAA-MM-DD. Null: sem prazo. */
  prazo: string | null;
  /** HH:MM, só com prazo. */
  hora: string | null;
  /** A conversa de onde a tarefa saiu, e o título dela. Null: criada pela tela. */
  conversa: number | null;
  origem: string | null;
  privada: boolean;
  criada: string;
  /** Quando foi marcada (UTC). Null enquanto aberta; a feita antes de hoje não vem. */
  feita: string | null;
  /** O plano de que ela é um passo (backend/solis/planos.py). */
  plano?: number | null;
};

export type Plano = {
  id: number;
  titulo: string;
  medida: string;
  prazo: string | null;
  quem: string;
  passos: Tarefa[];
  feitos: number;
  atrasados: number;
  proximo: Tarefa | null;
};

export async function lerPlanos(): Promise<Plano[]> {
  try {
    const r = await fetch(`${BASE}/planos`);
    return r.ok ? ((await r.json()) as { planos: Plano[] }).planos : [];
  } catch {
    return [];
  }
}

/** O Conhecimento em rede (backend/solis/rede.py). */
export type NoRede = {
  id: string;
  tipo: 'tema' | 'memoria' | 'nome' | 'arquivo' | 'conversa' | 'projeto';
  nome: string;
  quando?: string;
  privado?: boolean;
  conversa?: number | null;
};
export type LigacaoRede = { de: string; para: string; tipo: 'tema' | 'origem' | 'projeto' | 'nome' | 'parecida'; forca: number };
export type PropostaRede = { id: string; tipo: 'temas' | 'repetidas' | 'solta'; texto: string; fica?: string; tema?: string };
export type RedeLida = { nos: NoRede[]; ligacoes: LigacaoRede[]; total: number; com_sentido: boolean; propostas: PropostaRede[] };

export async function lerRede(): Promise<RedeLida | null> {
  try {
    const r = await fetch(`${BASE}/rede`);
    return r.ok ? ((await r.json()) as RedeLida) : null;
  } catch {
    return null;
  }
}

/** Aceita ou dispensa uma proposta do bibliotecário. Devolve o motivo, se não deu. */
export async function arrumarRede(id: string, arrumar: boolean): Promise<string | null> {
  try {
    const r = await fetch(`${BASE}/rede/arrumar`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, arrumar }),
    });
    return r.ok ? null : (((await r.json()) as { erro?: string }).erro ?? 'Não consegui mudar.');
  } catch {
    return 'O servidor do Solis está desligado.';
  }
}

export async function fecharPlano(id: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/planos/${id}/fechar`, { method: 'POST' })).ok;
  } catch {
    return false;
  }
}

/** O que a tela manda ao criar ou mudar. */
export type CamposTarefa = { texto?: string; prazo?: string | null; hora?: string | null; feita?: boolean };

export async function listarTarefas(): Promise<Resultado<Tarefa[]>> {
  try {
    const r = await fetch(`${BASE}/tarefas`);
    if (!r.ok) return { estado: 'sem-servidor' };
    return { estado: 'ok', dados: ((await r.json()) as { tarefas: Tarefa[] }).tarefas };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

async function enviarTarefa(url: string, metodo: 'POST' | 'PATCH', campos: CamposTarefa): Promise<Tarefa | null> {
  try {
    const r = await fetch(url, {
      method: metodo,
      headers: { 'Content-Type': 'application/json' },
      // Prazo vazio vai como "", que o servidor entende como "sem prazo".
      body: JSON.stringify({ ...campos, ...('prazo' in campos ? { prazo: campos.prazo ?? '' } : {}) }),
    });
    return r.ok ? ((await r.json()) as { tarefa: Tarefa }).tarefa : null;
  } catch {
    return null;
  }
}

export const criarTarefa = (campos: CamposTarefa & { texto: string }) => enviarTarefa(`${BASE}/tarefas`, 'POST', campos);

export const mudarTarefa = (id: number, campos: CamposTarefa) => enviarTarefa(`${BASE}/tarefas/${id}`, 'PATCH', campos);

export async function apagarTarefa(id: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/tarefas/${id}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

// — Finanças ——————————————————————————————————————————————————————————————————————

export type Lancamento = {
  id: number;
  /** Data local, AAAA-MM-DD. */
  dia: string;
  centavos: number;
  tipo: 'gasto' | 'entrada';
  /** Uma das fixas (MesFinancas.categorias). */
  categoria: string;
  descricao: string;
  /** "pix", "cartão de crédito"… Null: ele não disse. */
  forma: string | null;
  /** A conversa de onde veio, e o título dela. Null: lançado pela tela. */
  conversa: number | null;
  origem: string | null;
  criado: string;
};

export type MesFinancas = {
  /** AAAA-MM. */
  mes: string;
  de: string;
  ate: string;
  /** O dia de hoje no servidor, AAAA-MM-DD. */
  hoje: string;
  lancamentos: Lancamento[];
  /** O mês anterior, pra comparar: no mês de hoje, só até o mesmo dia. */
  anterior: { de: string; ate: string; gastos: number; entradas: number; lancamentos: number };
  categorias: { gasto: string[]; entrada: string[] };
};

/** O que a tela corrige. O valor vai como ele escreve ("12,90"); a categoria diz o tipo. */
export type CamposLancamento = { valor?: string; descricao?: string; categoria?: string; dia?: string };

export async function lerFinancas(mes?: string): Promise<Resultado<MesFinancas>> {
  try {
    const r = await fetch(`${BASE}/financas${mes ? `?mes=${mes}` : ''}`);
    if (!r.ok) return { estado: 'sem-servidor' };
    return { estado: 'ok', dados: (await r.json()) as MesFinancas };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

/** A frase como ele falaria ("gastei 50 no mercado"). 'sem-valor': a frase não
 *  tem um valor que dê pra ler; null: o servidor não respondeu. */
export async function lancar(frase: string): Promise<Lancamento | 'sem-valor' | null> {
  try {
    const r = await fetch(`${BASE}/financas/lancamentos`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ frase }),
    });
    if (r.status === 400) return 'sem-valor';
    return r.ok ? ((await r.json()) as { lancamento: Lancamento }).lancamento : null;
  } catch {
    return null;
  }
}

/** O lançamento como ficou, ou o erro do servidor ('valor_invalido'…); null: sem servidor. */
export async function mudarLancamento(id: number, campos: CamposLancamento): Promise<Lancamento | { erro: string } | null> {
  try {
    const r = await fetch(`${BASE}/financas/lancamentos/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(campos),
    });
    const corpo = (await r.json()) as { lancamento?: Lancamento; erro?: string };
    return corpo.lancamento ?? { erro: corpo.erro ?? 'falhou' };
  } catch {
    return null;
  }
}

export async function apagarLancamento(id: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/financas/lancamentos/${id}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

// — Agenda ————————————————————————————————————————————————————————————————————————

export type Compromisso = {
  id: number;
  titulo: string;
  /** Data local, AAAA-MM-DD. */
  dia: string;
  /** HH:MM de início. Null: o dia todo. */
  hora: string | null;
  /** Minutos. Null: não dito. */
  duracao: number | null;
  onde: string | null;
  conversa: number | null;
  origem: string | null;
  privado: boolean;
  criado: string;
  /** "toda terça e quinta", "dias úteis"; null: uma vez só. O mesmo id vem uma vez por dia em que cai. */
  repete?: string | null;
  /** De uma agenda de fora (Google, Outlook: "agenda Trabalho"); só se lê, e o id é negativo. */
  fonte?: string;
};

export type CamposCompromisso = {
  titulo?: string;
  dia?: string;
  hora?: string | null;
  duracao?: number | null;
  onde?: string | null;
  /** Como se diz (backend/solis/repeticao.py lê); null: não repete. */
  repete?: string | null;
};

/** Num que se repete: o dia em que ele mexeu, e se é só aquele ou dali em diante. */
export type Alcance = { ocorrencia: string; so_este: boolean };

export async function listarAgenda(de: string, ate = de): Promise<Resultado<Compromisso[]>> {
  try {
    const r = await fetch(`${BASE}/agenda?de=${de}&ate=${ate}`);
    if (!r.ok) return { estado: 'sem-servidor' };
    return { estado: 'ok', dados: ((await r.json()) as { compromissos: Compromisso[] }).compromissos };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

async function enviarCompromisso(url: string, metodo: 'POST' | 'PATCH', campos: CamposCompromisso): Promise<Compromisso | null> {
  try {
    const r = await fetch(url, { method: metodo, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(campos) });
    return r.ok ? ((await r.json()) as { compromisso: Compromisso }).compromisso : null;
  } catch {
    return null;
  }
}

export const criarCompromisso = (campos: CamposCompromisso & { titulo: string; dia: string }) =>
  enviarCompromisso(`${BASE}/agenda`, 'POST', campos);

export const mudarCompromisso = (id: number, campos: CamposCompromisso, alcance?: Alcance) =>
  enviarCompromisso(`${BASE}/agenda/${id}`, 'PATCH', { ...campos, ...alcance });

export async function apagarCompromisso(id: number, alcance?: Alcance): Promise<boolean> {
  const so = alcance ? `?ocorrencia=${alcance.ocorrencia}&so_este=${alcance.so_este}` : '';
  try {
    return (await fetch(`${BASE}/agenda/${id}${so}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

// — Voz ———————————————————————————————————————————————————————————————————————————

export type ResultadoVoz =
  | { estado: 'ok'; texto: string; segundos: number; duracao: number }
  | { estado: 'sem-modelo' | 'audio-ruim' | 'sem-servidor' };

/** O áudio gravado (webm/opus) vira texto no servidor, com o Whisper local. */
/** `privado`: o cadeado ligado — a fala é transcrita só no Solis, nunca na nuvem. */
export async function transcreverAudio(audio: Blob, privado = false): Promise<ResultadoVoz> {
  try {
    const r = await fetch(`${BASE}/voz${privado ? '?privado=1' : ''}`, { method: 'POST', body: audio });
    if (r.status === 503) return { estado: 'sem-modelo' };
    if (r.status === 400) return { estado: 'audio-ruim' };
    if (!r.ok) return { estado: 'sem-servidor' };
    const d = (await r.json()) as { texto: string; segundos: number; duracao: number };
    return { estado: 'ok', ...d };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

// — Fala ——————————————————————————————————————————————————————————————————————————

/** A resposta em pedaços pra falar: o primeiro é curto, pra começar logo. */
/** Uma frase fixa do Solis (a narração: "Vou passar pro Claude, um instante."),
 *  gravada uma vez no servidor com a voz escolhida. */
/** A frase fixa na voz de quem está falando na conversa (a personalidade dela). */
export function urlFrase(nome: string, conversa?: number | null): string {
  return `${BASE}/fala/frase/${encodeURIComponent(nome)}${conversa != null ? `?conversa=${conversa}` : ''}`;
}

export async function partesDaFala(texto: string): Promise<string[] | null> {
  try {
    const r = await fetch(`${BASE}/fala/partes`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ texto }),
    });
    return r.ok ? ((await r.json()) as { partes: string[] }).partes : null;
  } catch {
    return null;
  }
}

/** O endereço de onde um <audio> toca o pedaço enquanto ele chega (a Fish
 *  manda aos pedaços; as outras vozes, inteiro). O texto vai no corpo do
 *  POST, nunca na URL. null: servidor fora. */
export async function prepararFala(texto: string, conversa: number | null, quem?: string): Promise<string | null> {
  try {
    const r = await fetch(`${BASE}/fala/fluxo`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      // `quem`: a personalidade que disse (ouvir de novo uma resposta antiga);
      // sem ela, o servidor usa quem está falando na conversa agora.
      body: JSON.stringify({ texto, conversa, quem }),
    });
    return r.ok ? `${BASE}/fala/fluxo/${((await r.json()) as { id: string }).id}` : null;
  } catch {
    return null;
  }
}

export type AjustesFala = { voz: string; modelo: string; vozes: string[]; modelos: string[] };

/** A voz e o modelo do Gemini escolhidos, e as opções. Null: servidor fora. */
export async function lerAjustesFala(): Promise<AjustesFala | null> {
  try {
    const r = await fetch(`${BASE}/fala/ajustes`);
    return r.ok ? ((await r.json()) as AjustesFala) : null;
  } catch {
    return null;
  }
}

export async function ajustarFala(campos: { voz?: string; modelo?: string }): Promise<AjustesFala | null> {
  try {
    const r = await fetch(`${BASE}/fala/ajustes`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(campos),
    });
    return r.ok ? ((await r.json()) as AjustesFala) : null;
  } catch {
    return null;
  }
}

/** Uma amostra de uma voz do Gemini, pra ouvir antes de escolher. 'sem-voz':
 *  o servidor respondeu, mas nenhuma voz da cadeia falou; null: servidor fora. */
export async function amostraDeVoz(voz: string, nome: string | null): Promise<{ audio: Blob; voz: string } | 'sem-voz' | null> {
  try {
    const r = await fetch(`${BASE}/fala`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ texto: `Oi${nome ? `, ${nome}` : ''}! É assim que eu falo as respostas. Gostou?`, voz }),
    });
    if (r.status === 503) return 'sem-voz';
    if (!r.ok) return null;
    return { audio: await r.blob(), voz: r.headers.get('X-Solis-Voz') ?? '' };
  } catch {
    return null;
  }
}

// — Voz da Fish Audio (em teste) ——————————————————————————————————————————————————

export type EstadoFish = { chave: boolean; voz: string | null; nome: string | null; modelo: string };
export type VozFish = {
  id: string;
  nome: string;
  descricao: string;
  etiquetas: string[];
  linguas: string[];
  usos: number;
  curtidas: number;
  amostra: string | null;
};

export async function estadoFish(): Promise<EstadoFish | null> {
  try {
    const r = await fetch(`${BASE}/fala/fish`);
    return r.ok ? ((await r.json()) as EstadoFish) : null;
  } catch {
    return null;
  }
}

/** A chave é conferida na Fish antes de guardar. 'recusada': a Fish não aceitou. */
export async function guardarChaveFish(chave: string): Promise<EstadoFish | 'recusada' | null> {
  try {
    const r = await fetch(`${BASE}/fala/fish/chave`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chave }),
    });
    if (r.status === 400) return 'recusada';
    return r.ok ? ((await r.json()) as EstadoFish) : null;
  } catch {
    return null;
  }
}

export async function esquecerChaveFish(): Promise<EstadoFish | null> {
  try {
    const r = await fetch(`${BASE}/fala/fish/chave`, { method: 'DELETE' });
    return r.ok ? ((await r.json()) as EstadoFish) : null;
  } catch {
    return null;
  }
}

/** Uma página da biblioteca de vozes da Fish. `lingua` vazia = todas. */
export async function listarVozesFish(filtro: {
  busca: string;
  pagina: number;
  ordem: string;
  lingua: string;
  etiqueta: string;
}): Promise<{ vozes: VozFish[]; tem_mais: boolean } | null> {
  try {
    const q = new URLSearchParams({
      q: filtro.busca,
      pagina: String(filtro.pagina),
      ordem: filtro.ordem,
      lingua: filtro.lingua,
      etiqueta: filtro.etiqueta,
    });
    const r = await fetch(`${BASE}/fala/fish/vozes?${q}`);
    return r.ok ? ((await r.json()) as { vozes: VozFish[]; tem_mais: boolean }) : null;
  } catch {
    return null;
  }
}

export async function escolherVozFish(voz: string | null, nome: string | null = null): Promise<EstadoFish | null> {
  try {
    const r = await fetch(`${BASE}/fala/fish/voz`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ voz, nome }),
    });
    return r.ok ? ((await r.json()) as EstadoFish) : null;
  } catch {
    return null;
  }
}

/** A Fish falando uma frase, direto (sem a cadeia), e quanto demorou. */
export async function amostraFish(voz: string | null): Promise<{ audio: Blob; segundos: number } | 'sem-voz' | null> {
  try {
    const r = await fetch(`${BASE}/fala/fish/amostra`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ voz }),
    });
    if (r.status === 503) return 'sem-voz';
    if (!r.ok) return null;
    return { audio: await r.blob(), segundos: Number(r.headers.get('X-Solis-Tempo') ?? 0) };
  } catch {
    return null;
  }
}

// — Palavra de ativação ———————————————————————————————————————————————————————————

/** O endereço do WebSocket da escuta (o mesmo servidor, em ws://). */
/** `rapida`: o Whisper fica na placa enquanto a escuta estiver aberta (Configurações
 *  → Voz → Escuta rápida); senão, sai depois de 10 min parado. */
/** O modo Conversa (backend/solis/conversa_voz.py): a conversa aberta, ou uma nova. */
export const urlConversaVoz = (conversa: number | null) =>
  `${BASE.replace(/^http/, 'ws')}/conversa-voz${conversa !== null ? `?conversa=${conversa}` : ''}`;

export const urlEscuta = (rapida = true) => `${BASE.replace(/^http/, 'ws')}/escuta?segurar=${rapida ? 1 : 0}`;

/** A legenda ao vivo (backend/solis/legenda.py): o som do PC em português, de
 *  qualquer língua. `privado`: o cadeado, nada sai do PC. */
export const urlLegenda = (privado = false, tela = false, mic = false) => {
  const q = [privado && 'privado=1', tela && 'tela=1', mic && 'mic=1'].filter(Boolean).join('&');
  return `${BASE.replace(/^http/, 'ws')}/legenda${q ? `?${q}` : ''}`;
};

export type AtaGuardada = {
  conversa: number;
  titulo: string;
  /** 'Reunião', 'Aula', 'Vídeo' ou 'Legenda'. */
  tipo?: string;
  tarefas: { texto: string; prazo: string | null }[];
};

/** O que foi legendado vira uma conversa do Solis, e as tarefas dele entram na lista. */
export async function guardarAta(senha: string): Promise<AtaGuardada | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/legenda/ata/${encodeURIComponent(senha)}`, { method: 'POST' });
    const corpo = await r.json();
    return r.ok ? (corpo as AtaGuardada) : { erro: corpo?.erro ?? 'não deu pra guardar' };
  } catch {
    return { erro: 'o servidor do Solis não respondeu' };
  }
}

export async function descartarAta(senha: string): Promise<void> {
  try {
    await fetch(`${BASE}/legenda/ata/${encodeURIComponent(senha)}`, { method: 'DELETE' });
  } catch {
    /* some sozinha em 30 min */
  }
}
/** O ditado pelo microfone direto do Windows (backend: main.ditado). */
export const urlDitado = (privado = false) => `${BASE.replace(/^http/, 'ws')}/voz/ditado${privado ? '?privado=1' : ''}`;

/** O teste da escuta (backend/solis/voz_teste.py). */
export type PassoTeste = { i: number; tipo: 'chamada' | 'sem'; mostrar: string; esperado: string; inicio: number; fim: number };
export type RoteiroTeste = { inicio: number; preparo: number; passos: PassoTeste[]; duracao: number };
export type MedidaEscuta = {
  chamadas: number;
  acordou: number;
  entendeu: number;
  falsos: number;
  trechos_sem: number;
  latencia_mediana: number | null;
  latencia_max: number | null;
  passou: boolean;
};

export async function lerRoteiroTeste(): Promise<RoteiroTeste | null> {
  try {
    const r = await fetch(`${BASE}/voz/teste/roteiro`);
    return r.ok ? ((await r.json()) as RoteiroTeste) : null;
  } catch {
    return null;
  }
}

export async function listarTestesEscuta(): Promise<{ testes: { id: string; medidas: Record<string, MedidaEscuta> }[] } | null> {
  try {
    const r = await fetch(`${BASE}/voz/teste`);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

/** A gravação e os tempos de cada frase; o servidor já começa a medir. */
export async function enviarTesteEscuta(wav: Blob, passos: PassoTeste[]): Promise<{ id: string } | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/voz/teste`, {
      method: 'POST',
      headers: { 'Content-Type': 'audio/wav', 'X-Solis-Roteiro': encodeURIComponent(JSON.stringify(passos)) },
      body: wav,
    });
    if (r.ok) return (await r.json()) as { id: string };
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    return { erro: corpo.motivo ? `Não deu pra guardar: ${corpo.motivo}.` : 'Não deu pra guardar a gravação.' };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

/** `motor`: quem ouve a palavra — 'whisper' (hoje), 'porcupine' (se um dia
 *  houver chave) ou null (falta o modelo). */
export type EstadoAtivacao = { chave: boolean; palavra: boolean; idioma: boolean; motor: 'whisper' | 'porcupine' | null };

export async function estadoAtivacao(): Promise<{ estado: 'ok'; ativacao: EstadoAtivacao } | { estado: 'sem-servidor' }> {
  try {
    const r = await fetch(`${BASE}/ativacao`);
    if (!r.ok) return { estado: 'sem-servidor' };
    return { estado: 'ok', ativacao: (await r.json()) as EstadoAtivacao };
  } catch {
    return { estado: 'sem-servidor' };
  }
}

// — Controle do PC (backend/solis/pc.py) ——————————————————————————————————————————

export type EstadoPc = { ligada: boolean; pastas: string[]; disponivel: boolean };
export type AcaoPc = {
  id: number;
  quando: string;
  conversa: number | null;
  ferramenta: string;
  argumentos: Record<string, unknown>;
  resultado: string;
  ok: boolean;
};

async function pedirPc<T>(caminho: string, init?: RequestInit): Promise<{ ok: true; dados: T } | { ok: false; motivo: string | null }> {
  try {
    const r = await fetch(`${BASE}${caminho}`, init);
    if (r.status === 400) return { ok: false, motivo: ((await r.json()) as { motivo: string }).motivo };
    if (!r.ok) return { ok: false, motivo: null };
    return { ok: true, dados: (await r.json()) as T };
  } catch {
    return { ok: false, motivo: null };
  }
}

const JSON_PUT = (corpo: unknown): RequestInit => ({
  method: 'PUT',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(corpo),
});

export const estadoPc = () => pedirPc<EstadoPc>('/pc');
export const guardarPastasPc = (pastas: string[]) => pedirPc<EstadoPc>('/pc/pastas', JSON_PUT({ pastas }));
export const ligarPc = (ligada: boolean) => pedirPc<EstadoPc>('/pc/ligada', JSON_PUT({ ligada }));
export const registroPc = (limite = 8) => pedirPc<AcaoPc[]>(`/pc/registro?limite=${limite}`);

// — Tarefas agendadas (backend/solis/agendadas.py) ——————————————————————————————
export type Frequencia = 'uma_vez' | 'diaria' | 'dias_uteis' | 'semanal' | 'hora_em_hora';

export type Agendada = {
  id: number;
  nome: string;
  pedido: string;
  frequencia: Frequencia;
  /** HH:MM; de hora em hora, só os minutos contam. */
  hora: string;
  /** 0 = segunda … 6 = domingo (só na semanal). */
  dia_semana: number | null;
  /** AAAA-MM-DD (só na de uma vez). */
  data: string | null;
  ativa: boolean;
  /** AAAA-MM-DDTHH:MM, hora local; null quando não vai rodar mais. */
  proxima: string | null;
  ultima: string | null;
  ultima_conversa: number | null;
  /** "Todo dia às 8:00", "Toda segunda às 9:30"… */
  descricao: string;
  /** O agente que faz (Agentes); null: o Solis de sempre. */
  agente: { id: number; nome: string } | null;
  /** O cérebro e o modelo desta tarefa; null: o Solis escolhe. */
  cerebro: string | null;
  modelo: string | null;
  /** A escolha escrita: "Groq (gpt-oss-20b)"; null: automático. */
  escolha: string | null;
  /** Quem fez da última vez ("Claude"): nem sempre é o escolhido. */
  fez: string | null;
  /** De um projeto: cada vez vira uma entrega dele (backend/solis/ordens.py). null: uma conversa. */
  ordem: {
    projeto: { id: number; nome: string };
    pronta_quando: string;
    /** "docs/, *.md"; vazio: o projeto inteiro. */
    so_em: string;
    /** Entra no projeto sem ele rever, se passar em tudo. */
    sozinha: boolean;
    ultima: { id: number; estado: string; motivo: string; fim: '' | 'sozinha' | 'nada' } | null;
  } | null;
};

export type NovaAgendada = Pick<Agendada, 'nome' | 'pedido' | 'frequencia' | 'hora' | 'dia_semana' | 'data'> & {
  /** O id do agente que faz; null: o Solis de sempre; sem o campo, fica o que era. */
  agente?: number | null;
  /** O cérebro e o modelo dele; null: o Solis escolhe; sem o campo, fica o que era. */
  cerebro?: string | null;
  modelo?: string | null;
  /** O projeto de que ela vira entrega; null: uma conversa; sem o campo, fica o que era. */
  projeto?: number | null;
  pronta_quando?: string;
  so_em?: string;
  sozinha?: boolean;
  ativa?: boolean;
};

/** O controle da tela (backend/solis/tela.py): desligado até o Matheus ligar. */
export type Tela = { ligada: boolean; disponivel: boolean };

export async function lerTela(): Promise<Tela | null> {
  try {
    const r = await fetch(`${BASE}/tela`);
    return r.ok ? ((await r.json()) as Tela) : null;
  } catch {
    return null;
  }
}

export async function ligarTela(ligada: boolean): Promise<Tela | null> {
  try {
    const r = await fetch(`${BASE}/tela`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ligada }),
    });
    return r.ok ? ((await r.json()) as Tela) : null;
  } catch {
    return null;
  }
}

/** A lista "proibido" (backend/solis/proibido.py): o que nenhum cérebro faz, nem
 *  com o ok dele. Quatro grupos; os itens são sites, programas, arquivos ou
 *  palavras no título de uma janela. */
export type TipoProibido = 'site' | 'programa' | 'arquivo' | 'janela';
export type ItemProibido = { tipo: TipoProibido; valor: string };
export type GrupoProibido = {
  id: 'senhas' | 'banco' | 'documentos' | 'seus';
  nome: string;
  explica: string;
  /** O que vale além dos itens (digitar num campo de senha...): só liga e desliga. */
  regra: string | null;
  ligado: boolean;
  itens: ItemProibido[];
  /** Os itens são os que vieram com o Solis (nunca mudados). */
  padrao: boolean;
  tem_padrao: boolean;
};

export async function lerProibido(): Promise<GrupoProibido[] | null> {
  try {
    const r = await fetch(`${BASE}/proibido`);
    return r.ok ? ((await r.json()) as { grupos: GrupoProibido[] }).grupos : null;
  } catch {
    return null;
  }
}

/** Muda um grupo: liga ou desliga, troca os itens ou volta ao padrão. Erro:
 *  o motivo em português (um site que não parece endereço...). */
export async function mudarProibido(mudar: {
  categoria: GrupoProibido['id'];
  ligado?: boolean;
  itens?: ItemProibido[];
  restaurar?: boolean;
}): Promise<{ grupos?: GrupoProibido[]; erro?: string }> {
  try {
    const r = await fetch(`${BASE}/proibido`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(mudar),
    });
    const j = await r.json();
    return r.ok ? { grupos: j.grupos } : { erro: j.motivo ?? 'O servidor não aceitou.' };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

/** As agendas de fora (backend/solis/agendas_de_fora.py): o Google Agenda e o
 *  Outlook pelo link secreto iCal. O link fica no cofre; aqui só o nome e o site. */
export type AgendaDeFora = {
  id: string;
  nome: string;
  site: string;
  eventos: number;
  /** Quando leu por último (UTC); null: ainda não leu desde que o servidor abriu. */
  lida: string | null;
  erro: string | null;
};

export async function lerAgendasDeFora(): Promise<AgendaDeFora[] | null> {
  try {
    const r = await fetch(`${BASE}/agendas-de-fora`);
    return r.ok ? ((await r.json()) as { agendas: AgendaDeFora[] }).agendas : null;
  } catch {
    return null;
  }
}

/** Confere o link (o servidor lê a agenda uma vez) e guarda. Erro: o motivo. */
export async function porAgendaDeFora(nome: string, url: string): Promise<{ agendas?: AgendaDeFora[]; erro?: string }> {
  try {
    const r = await fetch(`${BASE}/agendas-de-fora`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nome, url }),
    });
    const j = await r.json();
    return r.ok ? { agendas: j.agendas } : { erro: j.motivo ?? 'O servidor não aceitou.' };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

export async function tirarAgendaDeFora(id: string): Promise<AgendaDeFora[] | null> {
  try {
    const r = await fetch(`${BASE}/agendas-de-fora/${encodeURIComponent(id)}`, { method: 'DELETE' });
    return r.ok ? ((await r.json()) as { agendas: AgendaDeFora[] }).agendas : null;
  } catch {
    return null;
  }
}

/** Os olhos (backend/solis/camera.py e memoria_tela.py): a câmera, que só abre
 *  quando ele pede (ligada até ele desligar), e a memória da tela, o último
 *  minuto só na memória do PC (desligada até ele ligar). */
export type Olhos = {
  camera: { ligada: boolean; aberta: boolean; disponivel: boolean };
  memoria_tela: { ligada: boolean; segundos: number; quadros: number; disponivel: boolean };
};

export async function lerOlhos(): Promise<Olhos | null> {
  try {
    const r = await fetch(`${BASE}/olhos`);
    return r.ok ? ((await r.json()) as Olhos) : null;
  } catch {
    return null;
  }
}

/** Muda e avisa a tela (o sinal da memória da tela no alto da conversa). */
export async function mudarOlhos(mudar: { camera?: boolean; memoria_tela?: boolean }): Promise<Olhos | null> {
  try {
    const r = await fetch(`${BASE}/olhos`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(mudar),
    });
    if (r.ok) window.dispatchEvent(new Event('solis-olhos'));
    return r.ok ? ((await r.json()) as Olhos) : null;
  } catch {
    return null;
  }
}

/** O uso da cota do Claude (backend/solis/uso.py): cada cota com quanto já foi
 *  (0-100) e quando volta. */
export type Cota = { tipo: string; rotulo: string; usado: number; volta: string | null };
export type Uso = { plano: string | null; cotas: Cota[]; quando: string };

export async function lerUso(atualizar = false): Promise<Uso | 'sem-claude' | null> {
  try {
    const r = await fetch(`${BASE}/uso${atualizar ? '?atualizar=true' : ''}`);
    if (r.status === 404) return 'sem-claude';
    return r.ok ? ((await r.json()) as Uso) : null;
  } catch {
    return null;
  }
}

/** As notas laterais e o urgente que espera uma voz (backend/solis/notas.py). */
export type Nota = {
  id: number;
  quem: string;
  nome: string;
  texto: string;
  criada: string;
  /** O botão dela (backend/solis/repetidos.py): manda um pedido pronto numa conversa nova. */
  acao?: string;
  /** O que ele disse, citado. */
  citacao?: string;
};
export type Notas = { notas: Nota[]; falar: { chave: string; quem: string; texto: string } | null; falando: boolean };

export async function lerNotas(): Promise<Notas | null> {
  try {
    const r = await fetch(`${BASE}/notas`);
    return r.ok ? ((await r.json()) as Notas) : null;
  } catch {
    return null;
  }
}

/** Marca uma como vista; sem o id, todas. */
export async function verNotas(id?: number): Promise<void> {
  await fetch(`${BASE}/notas/${id === undefined ? 'vistas' : `${id}/vista`}`, { method: 'POST' }).catch(() => null);
}

export async function pedidoDaNota(id: number): Promise<string | null> {
  const r = await fetch(`${BASE}/notas/${id}/pedido`).catch(() => null);
  return r?.ok ? ((await r.json()) as { texto: string }).texto : null;
}

async function mandarNota<T>(metodo: string, caminho: string, corpo: object): Promise<T | null> {
  try {
    const r = await fetch(`${BASE}/notas/${caminho}`, {
      method: metodo,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(corpo),
    });
    return r.ok ? ((await r.json()) as T) : null;
  } catch {
    return null;
  }
}

/** True se esta tela é a que vai falar (só a primeira que pedir). */
export const pegarFalaUrgente = async (chave: string) =>
  !!(await mandarNota<{ pode: boolean }>('POST', 'falar', { chave }))?.pode;
export const mudarFalarUrgente = async (ligado: boolean) =>
  (await mandarNota<{ falando: boolean }>('PUT', 'ajustes', { ligado }))?.falando ?? null;

/** O consumo (backend/solis/consumo.py). `sem_tokens`: pedidos em que o serviço
 *  não disse os tokens; `usd`: só quando ele disse o custo. */
export type Gasto = {
  nome: string;
  pedidos: number;
  entrada: number;
  saida: number;
  cache: number;
  usd: number | null;
  sem_tokens: number;
};
export type LimiteCerebro = {
  cerebro: string;
  modelo: string;
  quando: string;
  requests_limit?: number;
  requests_remaining?: number;
  requests_reset?: string;
  tokens_limit?: number;
  tokens_remaining?: number;
  tokens_reset?: string;
  /** O teto de tokens por dia, que o serviço só diz quando recusa, e o que o Solis gastou nas últimas 24 horas. */
  dia_limit?: number;
  dia_usado?: number;
};
export type Consumo = {
  dias: number;
  hoje: Gasto[];
  cerebros: Gasto[];
  funcoes: Gasto[];
  agentes: Gasto[];
  por_dia: Gasto[];
  limites: LimiteCerebro[];
  codex: { cotas: Uso['cotas']; quando: string } | null;
};

export async function lerConsumo(dias: number): Promise<Consumo | null> {
  try {
    const r = await fetch(`${BASE}/consumo?dias=${dias}`);
    return r.ok ? ((await r.json()) as Consumo) : null;
  } catch {
    return null;
  }
}

/** A taxa de acerto (backend/solis/qualidade.py): por função, quantas vezes
 *  rodou (`usos`) e deu certo (`certos`), os votos e as últimas falhas; e os
 *  testes de qualidade com meta. */
export type FuncaoQualidade = {
  tipo: 'cerebro' | 'ferramenta' | 'mcp';
  nome: string;
  usos: number;
  certos: number;
  bons: number;
  ruins: number;
  falhas: { quando: string; detalhe: string | null }[];
  ultimo: string | null;
};
export type TesteQualidade = {
  id: string;
  certos: number;
  total: number;
  falsos: number | null;
  passou: boolean;
  quando: string | null;
};
export type Qualidade = { dias: number; meta: number; funcoes: FuncaoQualidade[]; testes: TesteQualidade[] };

export async function lerQualidade(dias = 30): Promise<Qualidade | null> {
  try {
    const r = await fetch(`${BASE}/qualidade?dias=${dias}`);
    return r.ok ? ((await r.json()) as Qualidade) : null;
  } catch {
    return null;
  }
}

/** Os estilos de resposta (backend/solis/estilos.py): `atual` é o escolhido. */
export type Estilo = { id: string; nome: string; instrucoes: string; seu: boolean };
export type Estilos = { atual: string; estilos: Estilo[] };

export async function listarEstilos(): Promise<Estilos | null> {
  try {
    const r = await fetch(`${BASE}/estilos`);
    return r.ok ? ((await r.json()) as Estilos) : null;
  } catch {
    return null;
  }
}

export async function escolherEstilo(id: string): Promise<Estilos | null> {
  try {
    const r = await fetch(`${BASE}/estilos/atual`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    return r.ok ? ((await r.json()) as Estilos) : null;
  } catch {
    return null;
  }
}

/** Cria (sem `id`) ou muda um estilo seu. Erro: o motivo em português. */
export async function salvarEstilo(nome: string, instrucoes: string, id?: string): Promise<Estilo | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/estilos${id ? `/${encodeURIComponent(id)}` : ''}`, {
      method: id ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ nome, instrucoes }),
    });
    if (r.ok) return (await r.json()) as Estilo;
    const motivo = ((await r.json().catch(() => ({}))) as { motivo?: string }).motivo ?? '';
    const frases: Record<string, string> = {
      nome: 'Dê um nome ao estilo (até 40 caracteres).',
      'instruções': 'Diga como escrever (até 2000 caracteres).',
    };
    return { erro: frases[motivo] ?? (motivo ? motivo.charAt(0).toUpperCase() + motivo.slice(1) + '.' : 'Não deu pra salvar.') };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

export async function apagarEstilo(id: string): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/estilos/${encodeURIComponent(id)}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

/** Um servidor MCP (backend/solis/servidores_mcp.py): os seus (`origem` seu),
 *  o da memória do Solis e os internos do Codex. `ferramentas`: a última
 *  conferida (nula se nunca conferido). */
export type FerramentasMcp = { total: number; so_leem: number; erro: string | null; quando: number };
export type ServidorMcp = {
  nome: string;
  tipo: 'comando' | 'endereco';
  comando: string;
  url: string;
  variaveis: string[];
  para: ('claude' | 'codex')[];
  origem: 'seu' | 'solis' | 'codex';
  editavel: boolean;
  desligado_no_codex: boolean;
  /** Entrou pelo login (OAuth) do serviço: o token está no cofre. */
  login: boolean;
  ferramentas: FerramentasMcp | null;
};
export type ServidorMcpInteiro = {
  nome: string;
  tipo: 'comando' | 'endereco';
  comando: string;
  url: string;
  variaveis: string;
  para: ('claude' | 'codex')[];
};

export async function listarServidoresMcp(): Promise<ServidorMcp[] | null> {
  try {
    const r = await fetch(`${BASE}/mcp`);
    return r.ok ? ((await r.json()) as { servidores: ServidorMcp[] }).servidores : null;
  } catch {
    return null;
  }
}

export async function lerServidorMcp(nome: string): Promise<ServidorMcpInteiro | null> {
  try {
    const r = await fetch(`${BASE}/mcp/${encodeURIComponent(nome)}`);
    return r.ok ? ((await r.json()) as ServidorMcpInteiro) : null;
  } catch {
    return null;
  }
}

const MOTIVO_MCP: Record<string, string> = {
  nome: 'O nome precisa ter só letras, números, hífen ou sublinhado.',
  tipo: 'Escolha se é um comando no PC ou um endereço.',
  comando: 'Escreva o comando que sobe o servidor (aspas fechadas).',
  'endereço': 'O endereço precisa começar com https:// (ou http://).',
  'variáveis': 'Uma variável por linha, no formato CHAVE=valor.',
  'pra quem': 'Escolha pra quem o servidor vale.',
};

/** Adiciona (sem `antigo`) ou muda. Erro: o motivo em português. */
export async function salvarServidorMcp(dados: ServidorMcpInteiro, antigo?: string): Promise<ServidorMcp | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/mcp${antigo ? `/${encodeURIComponent(antigo)}` : ''}`, {
      method: antigo ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dados),
    });
    if (r.ok) return (await r.json()) as ServidorMcp;
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    const motivo = corpo.motivo ?? '';
    return { erro: MOTIVO_MCP[motivo] ?? (motivo ? motivo.charAt(0).toUpperCase() + motivo.slice(1) + '.' : 'Não deu pra salvar.') };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

/** Os hooks do Claude (backend/solis/hooks.py): regras automáticas no
 *  ~/.claude/settings.json, que valem no Solis e no Claude Code do terminal. */
export type Hook = {
  id: string;
  evento: string;
  rotulo: string;
  ferramenta: string;
  comando: string;
  tempo: number | null;
  tipo: string;
  editavel: boolean;
};
export type EventoHook = { id: string; rotulo: string; ferramenta: boolean };
export type Hooks = { hooks: Hook[]; eventos: EventoHook[] } | { erro: string };

export async function listarHooks(): Promise<Hooks | null> {
  try {
    const r = await fetch(`${BASE}/hooks`);
    if (r.ok) return (await r.json()) as Hooks;
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    return { erro: corpo.motivo ? corpo.motivo.charAt(0).toUpperCase() + corpo.motivo.slice(1) + '.' : 'Não deu pra ler os hooks.' };
  } catch {
    return null;
  }
}

const MOTIVO_HOOK: Record<string, string> = {
  evento: 'Escolha quando o hook roda.',
  comando: 'Escreva o comando numa linha só.',
  tempo: 'O tempo máximo vai de 1 a 600 segundos.',
};

export async function salvarHook(
  dados: { evento: string; ferramenta: string; comando: string; tempo: number | null },
  antigo?: string,
): Promise<Hook | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/hooks${antigo ? `/${encodeURIComponent(antigo)}` : ''}`, {
      method: antigo ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dados),
    });
    if (r.ok) return (await r.json()) as Hook;
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    const motivo = corpo.motivo ?? '';
    return { erro: MOTIVO_HOOK[motivo] ?? (motivo ? motivo.charAt(0).toUpperCase() + motivo.slice(1) + '.' : 'Não deu pra salvar.') };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

/** O teste de um hook (backend/solis/hooks.py, testar): rodou uma vez, como o
 *  Claude Code rodaria. `codigo` null: passou do tempo. */
export type TesteHook = {
  codigo: number | null;
  saida: string;
  erros: string;
  segundos: number;
  shell: string;
  estourou: boolean;
  efeito: string;
};

export async function testarHook(dados: {
  evento: string;
  ferramenta: string;
  comando: string;
  tempo: number | null;
}): Promise<TesteHook | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/hooks/testar`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dados),
    });
    if (r.ok) return (await r.json()) as TesteHook;
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    const motivo = corpo.motivo ?? '';
    return { erro: MOTIVO_HOOK[motivo] ?? (motivo ? motivo.charAt(0).toUpperCase() + motivo.slice(1) + '.' : 'Não deu pra testar.') };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

export async function removerHook(id: string): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/hooks/${encodeURIComponent(id)}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

export async function removerServidorMcp(nome: string): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/mcp/${encodeURIComponent(nome)}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

/** Começa o login (OAuth) num servidor por endereço: o Solis abre a página de
 *  login no navegador e devolve o endereço dela (pra abrir de novo). */
export async function entrarServidorMcp(nome: string): Promise<{ url: string } | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/mcp/${encodeURIComponent(nome)}/entrar`, { method: 'POST' });
    const d = await r.json();
    return r.ok ? { url: d.url as string } : { erro: (d.motivo as string) || 'não consegui começar o login' };
  } catch {
    return { erro: 'o servidor do Solis não respondeu' };
  }
}

export type SituacaoLoginMcp = { estado: 'nenhum' | 'esperando' | 'pronto' | 'erro'; erro: string | null };

export async function situacaoLoginMcp(nome: string): Promise<SituacaoLoginMcp | null> {
  try {
    const r = await fetch(`${BASE}/mcp/${encodeURIComponent(nome)}/entrar`);
    return r.ok ? ((await r.json()) as SituacaoLoginMcp) : null;
  } catch {
    return null;
  }
}

export async function conferirServidorMcp(nome: string): Promise<FerramentasMcp | null> {
  try {
    const r = await fetch(`${BASE}/mcp/${encodeURIComponent(nome)}/conferir`, { method: 'POST' });
    return r.ok ? ((await r.json()) as FerramentasMcp) : null;
  } catch {
    return null;
  }
}

/** Uma skill (backend/solis/skills.py): as suas (`origem` solis, escritas no
 *  Solis ou à mão) e as da conta do claude.ai (`conta`: as suas de lá;
 *  `anthropic`: as da Anthropic). `ligada` só conta pro Claude. */
export type Skill = {
  nome: string;
  descricao: string;
  para: ('claude' | 'codex')[];
  origem: 'solis' | 'conta' | 'anthropic';
  editavel: boolean;
  ligada: boolean;
};
export type SkillInteira = { nome: string; descricao: string; instrucoes: string; para: ('claude' | 'codex')[] };

export async function listarSkills(): Promise<Skill[] | null> {
  try {
    const r = await fetch(`${BASE}/skills`);
    return r.ok ? ((await r.json()) as { skills: Skill[] }).skills : null;
  } catch {
    return null;
  }
}

export async function lerSkill(nome: string): Promise<SkillInteira | null> {
  try {
    const r = await fetch(`${BASE}/skills/${encodeURIComponent(nome)}`);
    return r.ok ? ((await r.json()) as SkillInteira) : null;
  } catch {
    return null;
  }
}

const MOTIVO_SKILL: Record<string, string> = {
  nome: 'O nome precisa ter letras e números, separados por hífen.',
  'descrição': 'Diga quando usar a skill (até 1024 caracteres).',
  'instruções': 'Escreva as instruções da skill.',
  'pra quem': 'Escolha pra quem a skill serve.',
};

/** Cria (sem `antigo`) ou muda. Erro: o motivo em português. */
export async function salvarSkill(dados: SkillInteira, antigo?: string): Promise<Skill | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/skills${antigo ? `/${encodeURIComponent(antigo)}` : ''}`, {
      method: antigo ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dados),
    });
    if (r.ok) return (await r.json()) as Skill;
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    const motivo = corpo.motivo ?? '';
    return { erro: MOTIVO_SKILL[motivo] ?? (motivo ? motivo.charAt(0).toUpperCase() + motivo.slice(1) + '.' : 'Não deu pra salvar.') };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

export async function apagarSkill(nome: string): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/skills/${encodeURIComponent(nome)}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

export async function ligarSkill(nome: string, ligada: boolean): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/skills/${encodeURIComponent(nome)}/ligada`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ligada }),
    });
    return r.ok;
  } catch {
    return false;
  }
}

/** O navegador do Claude (backend/solis/navegador.py): o Chrome ou o Edge do
 *  PC, numa janela com o perfil do Solis. */
export type Navegador = {
  escolhido: 'chrome' | 'msedge' | null;
  desligado: boolean;
  instalados: { canal: 'chrome' | 'msedge'; nome: string }[];
  pronto: boolean;
  aberto: boolean;
  /** O navegador de sempre dele (pela extensão do Playwright), não a janela do Solis. */
  sempre: boolean;
  /** A extensão está instalada no navegador escolhido. */
  extensao: boolean;
  /** A chave da extensão está guardada (liga sem pedir). Ela mesma nunca volta. */
  chave: boolean;
  extensao_url: string;
};

/** Abre um link de página no navegador padrão do Windows (o app não abre nova janela). */
export async function abrirLink(url: string): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/link/abrir`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    return r.ok;
  } catch {
    return false;
  }
}

/** A chave da extensão do Playwright (vazia apaga). */
export async function guardarChaveNavegador(chave: string): Promise<Navegador | null> {
  try {
    const r = await fetch(`${BASE}/navegador/chave`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chave }),
    });
    return r.ok ? ((await r.json()) as Navegador) : null;
  } catch {
    return null;
  }
}

export async function lerNavegador(): Promise<Navegador | null> {
  try {
    const r = await fetch(`${BASE}/navegador`);
    return r.ok ? ((await r.json()) as Navegador) : null;
  } catch {
    return null;
  }
}

export async function escolherNavegador(navegador: string): Promise<Navegador | null> {
  try {
    const r = await fetch(`${BASE}/navegador`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ navegador }),
    });
    return r.ok ? ((await r.json()) as Navegador) : null;
  } catch {
    return null;
  }
}

/** Abre a janela (pra entrar nas contas). Erro: o motivo em português. */
export async function abrirNavegador(): Promise<Navegador | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/navegador/abrir`, { method: 'POST' });
    if (r.ok) return (await r.json()) as Navegador;
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    return {
      erro:
        corpo.motivo === 'navegador desligado'
          ? 'O navegador está desligado.'
          : corpo.motivo === 'sem a extensão'
            ? 'Falta a extensão do Playwright no seu navegador.'
            : 'O navegador não abriu.',
    };
  } catch {
    return { erro: 'O servidor do Solis não respondeu.' };
  }
}

export async function listarAgendadas(): Promise<Agendada[] | null> {
  try {
    const r = await fetch(`${BASE}/agendadas`);
    return r.ok ? ((await r.json()) as { agendadas: Agendada[] }).agendadas : null;
  } catch {
    return null;
  }
}

/** Cria (sem id) ou muda. Erro: o motivo em português (o servidor diz qual campo). */
export async function salvarAgendada(dados: NovaAgendada, id?: number): Promise<Agendada | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/agendadas${id ? `/${id}` : ''}`, {
      method: id ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dados),
    });
    const corpo = await r.json();
    if (r.ok) return corpo as Agendada;
    if (corpo.erro === 'sem_nome_ou_pedido') return { erro: 'Dê um nome e diga o que o Solis deve fazer.' };
    if (corpo.erro === 'ordem') return { erro: `${corpo.motivo[0].toUpperCase()}${corpo.motivo.slice(1)}.` };
    if (corpo.motivo === 'essa data já passou') return { erro: 'Essa data e hora já passaram.' };
    return { erro: corpo.motivo ? `Confira ${corpo.motivo === 'hora' ? 'a hora' : corpo.motivo === 'data' ? 'a data' : `o ${corpo.motivo}`}.` : 'Não deu pra salvar.' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

export async function apagarAgendada(id: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/agendadas/${id}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

/** Roda agora (não muda a próxima vez). Devolve a conversa onde o Claude vai responder. */
export async function rodarAgendada(id: number): Promise<{ conversa: number | null } | 'ja_aberta' | null> {
  try {
    const r = await fetch(`${BASE}/agendadas/${id}/rodar`, { method: 'POST' });
    return r.ok ? ((await r.json()) as { conversa: number | null }) : r.status === 409 ? 'ja_aberta' : null;
  } catch {
    return null;
  }
}

// — Agentes (backend/solis/agentes.py) ———————————————————————————————————————————

export type EstadoAgente = 'parado' | 'trabalhando' | 'esperando' | 'volta' | 'feito' | 'falhou' | 'parou' | 'interrompida';

/** Uma vez em que o agente trabalhou: uma conversa inteira. */
export type Vez = {
  id: number;
  conversa: number;
  /** A conversa que chamou (o Gerente, ou uma conversa comum); null pela tela ou pelo relógio. */
  de: number | null;
  inicio: string;
  fim: string | null;
  estado: EstadoAgente;
  pedido: string;
  cerebro: string | null;
  /** Parou no meio e volta sozinho (backend/solis/missoes.py): quando, em segundos, e por quê. */
  volta?: number | null;
  motivo?: string | null;
};

/** A quem um agente responde (agentes.EQUIPES). A PSIA não tem equipe: o que ele conta a ela não é passado adiante. */
export const EQUIPES = { solis: 'Solis', eva: 'Eva', ed: 'Ed', assessor: 'Assessor' } as const;
export type Equipe = keyof typeof EQUIPES;

export type CamposAgente = {
  nome: string;
  cargo: string;
  instrucoes: string;
  /** O cérebro que vai primeiro (cerebros.NOMES); null: a ordem de sempre. */
  cerebro: string | null;
  equipe: Equipe;
  /** Só olha e conta o que achou: não muda nada, nem com cartão. */
  so_olha: boolean;
};

export type Agente = CamposAgente & {
  id: number;
  /** O Gerente: o único que chama os outros. */
  chefe: boolean;
  estado: EstadoAgente;
  ultima: Omit<Vez, 'estado'> | null;
  /** As tarefas agendadas que ele faz. */
  horarios: { id: number; nome: string; quando: string; ativa: boolean }[];
  /** O que o usuário já corrigiu nele, e vale sempre. */
  licoes: { id: number; texto: string }[];
  /** Como foi nas entregas que o usuário julgou; null sem nenhuma. */
  boletim: Boletim | null;
  /** As fontes da base dele (Conhecimento). */
  base: { id: number; nome: string }[];
  /** O que ele costuma gastar (a mediana); null com menos de 3 vezes. */
  previsao: { tokens: number; de: number; ate: number; vezes: number } | null;
};

export async function listarAgentes(): Promise<Agente[] | null> {
  try {
    const r = await fetch(`${BASE}/agentes`);
    return r.ok ? ((await r.json()) as { agentes: Agente[] }).agentes : null;
  } catch {
    return null;
  }
}

/** Cria (sem id) ou muda. */
export async function tirarLicaoDoAgente(id: number, licao: number): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/agentes/${id}/licoes/${licao}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

export async function salvarAgente(dados: CamposAgente, id?: number): Promise<Agente | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/agentes${id ? `/${id}` : ''}`, {
      method: id ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dados),
    });
    const corpo = await r.json();
    if (r.ok) return corpo as Agente;
    if (corpo.motivo === 'nome repetido') return { erro: 'Já existe um agente com esse nome.' };
    return { erro: 'Confira o nome e as instruções.' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

/** Null se apagou; senão, por que não. */
export async function apagarAgente(id: number): Promise<string | null> {
  try {
    const r = await fetch(`${BASE}/agentes/${id}`, { method: 'DELETE' });
    return r.ok ? null : r.status === 409 ? 'Ele está trabalhando: pare ou espere acabar.' : 'Não deu pra apagar.';
  } catch {
    return 'Não consegui falar com o servidor do Solis.';
  }
}

export async function vezesDoAgente(id: number): Promise<Vez[] | null> {
  try {
    const r = await fetch(`${BASE}/agentes/${id}/vezes`);
    return r.ok ? ((await r.json()) as { vezes: Vez[] }).vezes : null;
  } catch {
    return null;
  }
}

/** Desiste do trabalho que parou no meio e ia voltar sozinho. */
export async function naoVoltar(conversa: number): Promise<void> {
  await fetch(`${BASE}/agentes/vezes/${conversa}/volta`, { method: 'DELETE' }).catch(() => null);
}

/** Põe o agente pra trabalhar no fundo. Devolve a conversa dele, ou null se não deu. */
export async function pedirAoAgente(id: number, pedido: string): Promise<number | null> {
  try {
    const r = await fetch(`${BASE}/agentes/${id}/chamar`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pedido }),
    });
    return r.ok ? ((await r.json()) as { conversa: number }).conversa : null;
  } catch {
    return null;
  }
}

// — O WhatsApp dele (backend/solis/whatsapp.py) ———————————————————————————————————

export type EstadoWhatsapp = {
  ligado: boolean;
  /** O que pode ir sozinho: { agenda: 'Compromissos e tarefas na hora', ... } */
  quais: Record<string, string>;
  escolhidos?: string[];
  /** Os quatro últimos dígitos. */
  numero?: string;
  /** O número que manda. */
  de?: string;
  /** Na Meta: APPROVED, PENDING, REJECTED... */
  modelo?: string;
  categoria?: string;
  /** O dia em que o número de teste da Meta deve vencer (AAAA-MM-DD); vazio se não é o de teste. */
  vence?: string;
  erro?: string;
  no_mes?: number;
  /** Só na resposta do teste: foi a mensagem pronta da Meta, em inglês. */
  em_ingles?: boolean;
};

/** O resumo do dia (backend/solis/diario.py). `whatsapp`: há por onde mandar. */
export type EstadoDiario = { ligado: boolean; hora: string; whatsapp: boolean; telegram: boolean; mensagens?: number };

/** Uma operadora da ligação: grátis (telegram) ou paga (twilio). `pra`: pra quem ela liga, sem o número inteiro. */
export type OperadoraDeLigacao = { ligado: boolean; pra?: string; de?: string; teste?: boolean };

/** A ligação (backend/solis/ligacao.py). `ficou`, só no teste: atendeu, nao_atendeu, ocupado ou tocou (a operadora não conta). */
export type EstadoLigacao = {
  ligado: boolean;
  operadora: string;
  operadoras: Record<string, OperadoraDeLigacao>;
  quais: Record<string, string>;
  escolhidos: string[];
  de_noite: boolean;
  erro?: string;
  no_mes: number;
  ficou?: string;
};

/** O robô dele no Telegram (backend/solis/telegram.py). Com robô e sem dono, `link` é o que ele abre pra virar o dono. */
export type EstadoTelegram = {
  ligado: boolean;
  robo: string;
  link?: string;
  nome?: string;
  quais: Record<string, string>;
  escolhidos?: string[];
  /** Os cartões de aprovação podem ser respondidos por lá. */
  aprova?: boolean;
  erro?: string;
};

type Metodo = 'GET' | 'POST' | 'PUT' | 'DELETE';
type VoltaDoAviso<T> = { estado: T | null; motivo?: string };

export const whatsapp = (metodo: Metodo, caminho = '', corpo?: unknown) => avisosPor<EstadoWhatsapp>(`whatsapp${caminho}`, metodo, corpo);
export const telegram = (metodo: Metodo, corpo?: unknown) => avisosPor<EstadoTelegram>('telegram', metodo, corpo);
export const diario = (metodo: Metodo, caminho = '', corpo?: unknown) => avisosPor<EstadoDiario>(`diario${caminho}`, metodo, corpo);
export const ligacao = (metodo: Metodo, caminho = '', corpo?: unknown) => avisosPor<EstadoLigacao>(`ligacao${caminho}`, metodo, corpo);

/** `motivo`: por que não deu, em palavras. */
async function avisosPor<T>(caminho: string, metodo: Metodo, corpo?: unknown): Promise<VoltaDoAviso<T>> {
  try {
    const r = await fetch(`${BASE}/avisos/${caminho}`, {
      method: metodo,
      ...(corpo ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) } : {}),
    });
    const d = (await r.json().catch(() => ({}))) as T & { motivo?: string; estado?: T };
    if (r.ok) return { estado: d };
    return { estado: d.estado ?? null, motivo: d.motivo ?? `O servidor respondeu ${r.status}.` };
  } catch {
    return { estado: null, motivo: 'O servidor do Solis não respondeu.' };
  }
}

// — Avisos no celular (backend/solis/push.py) —————————————————————————————————————

/** Um aparelho que recebe os avisos (o navegador que ligou em Configurações). */
export type AparelhoPush = { id: string; aparelho: string; criada: string };
/** `chave`: a pública do servidor, que o navegador usa pra se inscrever. */
export type EstadoPush = { chave: string; aparelhos: AparelhoPush[] };

/** null: servidor desligado. */
export async function lerPush(): Promise<EstadoPush | null> {
  try {
    const r = await fetch(`${BASE}/avisos/push`);
    return r.ok ? ((await r.json()) as EstadoPush) : null;
  } catch {
    return null;
  }
}

/** Guarda a inscrição deste navegador. Devolve o motivo se o servidor recusou. */
export async function inscreverPush(inscricao: PushSubscriptionJSON): Promise<{ ok: true } | { ok: false; motivo: string }> {
  try {
    const r = await fetch(`${BASE}/avisos/push`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(inscricao),
    });
    if (r.ok) return { ok: true };
    const corpo = (await r.json().catch(() => ({}))) as { motivo?: string };
    return { ok: false, motivo: corpo.motivo ?? `o servidor respondeu ${r.status}` };
  } catch {
    return { ok: false, motivo: 'o servidor do Solis não respondeu' };
  }
}

/** `quem`: o id de um aparelho da lista, ou o endpoint deste navegador. */
export async function removerPush(quem: string): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/avisos/push/remover`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quem }),
    });
    return r.ok;
  } catch {
    return false;
  }
}

/** Manda um aviso de teste pra todos. null: servidor desligado. */
export async function testarPush(): Promise<{ entregues: number; aparelhos: number } | null> {
  try {
    const r = await fetch(`${BASE}/avisos/push/testar`, { method: 'POST' });
    return r.ok ? ((await r.json()) as { entregues: number; aparelhos: number }) : null;
  } catch {
    return null;
  }
}

// — Juntar o PC e o servidor (backend/solis/juntar.py) ———————————————————————————

export type ContagemJuntar = { conversas: number; mensagens: number; memorias: number; tarefas: number; compromissos: number; feitas: number };
export type ServidorDoPC = {
  endereco: string;
  tem_senha: boolean;
  ultima: { quando: string; trazidos: ContagemJuntar; levados: ContagemJuntar } | null;
  /** O servidor pode usar este PC (o terminal, os arquivos, ler a tela), e se está ligado nele agora. */
  usa_pc: boolean;
  pc_ligado: boolean;
  pc_erro: string | null;
  /** A placa deste PC que o servidor liga pela rede (acordar.py); null: não achou. */
  acordar?: { placa: string; cabo: boolean; magico: boolean | null } | null;
  /** Onde o Solis mora (backend/solis/casa.py). Na nuvem, o PC é só mais uma porta. */
  casa: 'pc' | 'nuvem';
  nuvem_fora: string | null;
  mudanca: {
    /** O passo de agora, em palavras; null: nada em andamento. */
    etapa: string | null;
    erro: string | null;
    feito: { quando: string; linhas: Record<string, number>; arquivos: number; fora: string[]; tamanho: number; nao_abriram: number } | null;
  };
  copia: { quando: string; dia: string; tamanho: number } | null;
  pasta_das_copias: string;
  /** O despertador (backend/despertador.py), que roda na rede de casa e liga o PC
   *  quando o servidor pede: o endereço e a senha dele (só abre a rota dele). */
  despertador?: { endereco: string; token: string } | null;
};

/** null: o Solis do PC não respondeu. */
export async function lerServidorDoPC(): Promise<ServidorDoPC | null> {
  try {
    const r = await fetch(`${BASE}/servidor`);
    return r.ok ? ((await r.json()) as ServidorDoPC) : null;
  } catch {
    return null;
  }
}

/** `token` vazio mantém a senha guardada (ela nunca volta pra tela). */
export async function guardarServidorDoPC(endereco: string, token: string, usaPc?: boolean): Promise<ServidorDoPC | null> {
  try {
    const r = await fetch(`${BASE}/servidor`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ endereco, token: token || null, ...(usaPc !== undefined ? { usa_pc: usaPc } : {}) }),
    });
    return r.ok ? ((await r.json()) as ServidorDoPC) : null;
  } catch {
    return null;
  }
}

export type AcaoDaCasa = 'mudar' | 'morar-la' | 'voltar' | 'restaurar' | 'copiar';

/** Mudar a casa, voltar, restaurar ou copiar. 'ja_tem': ia trocar um Solis que já está lá, e só com ele confirmando (`deNovo`). */
export async function naCasa(acao: AcaoDaCasa, deNovo = false): Promise<
  { ok: true; estado: ServidorDoPC } | { ok: false; jaTem: boolean; motivo: string }
> {
  try {
    const r = await window.fetch(`${BASE}/servidor/${acao}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ de_novo: deNovo }),
    });
    const corpo = await r.json();
    if (r.ok) return { ok: true, estado: corpo as ServidorDoPC };
    return { ok: false, jaTem: corpo.erro === 'ja_tem', motivo: corpo.motivo ?? `o Solis respondeu ${r.status}` };
  } catch {
    return { ok: false, jaTem: false, motivo: 'O Solis do PC não respondeu.' };
  }
}

/** A mudança acabou (ou a volta): as telas perguntam tudo de novo a quem é a casa agora. */
export const recomecarAsTelas = () => window.dispatchEvent(new Event(VOLTOU));

/** Aberto pelo servidor: a cópia inteira, trancada com a senha dele. */
export const urlCopia = `${BASE}/copia`;

/** Traz do servidor e leva pra ele. O motivo, em palavras, se não deu. */
export async function juntarComServidor(): Promise<
  { ok: true; trazidos: ContagemJuntar; levados: ContagemJuntar } | { ok: false; motivo: string }
> {
  try {
    const r = await fetch(`${BASE}/servidor/juntar`, { method: 'POST' });
    const corpo = await r.json();
    return r.ok ? { ok: true, ...corpo } : { ok: false, motivo: corpo.motivo ?? `o Solis respondeu ${r.status}` };
  } catch {
    return { ok: false, motivo: 'O Solis do PC não respondeu.' };
  }
}

// — O que o Solis aprendeu das correções dele (backend/solis/jeito.py) ———————————
export type Jeito = { id: number; texto: string; por_que: string; quando: string };

export async function lerJeito(): Promise<Jeito[]> {
  try {
    const r = await fetch(`${BASE}/jeito`);
    return r.ok ? ((await r.json()) as { itens: Jeito[] }).itens : [];
  } catch {
    return [];
  }
}

export async function esquecerJeito(id: number): Promise<void> {
  await fetch(`${BASE}/jeito/${id}`, { method: 'DELETE' }).catch(() => null);
}

// — O tom das personalidades (backend/solis/personalidades.py) ————————————————————
export type Personalidade = { id: string; nome: string; nicho: string; tom: string };

export async function lerPersonalidades(): Promise<Personalidade[]> {
  try {
    const r = await fetch(`${BASE}/personalidades`);
    return r.ok ? ((await r.json()) as { personalidades: Personalidade[] }).personalidades : [];
  } catch {
    return [];
  }
}

export async function ajustarTom(id: string, tom: string): Promise<boolean> {
  try {
    const r = await fetch(`${BASE}/personalidades/${id}/tom`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tom }),
    });
    return r.ok;
  } catch {
    return false;
  }
}

// — Quem pode ler o que é privado, e com quem a PSIA pensa (backend/solis/psia.py) ——————
export type QuemLe = { id: string; nome: string; confia: boolean; disponivel: boolean; aviso?: string };

/** Sem `confia`, só lê a lista; com ela, guarda e devolve como ficou. */
export async function quemLe(lista: 'privado' | 'psia', confia?: string[]): Promise<QuemLe[] | null> {
  try {
    const r = await fetch(`${BASE}/${lista}`, confia && {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cerebros: confia }),
    });
    return r.ok ? ((await r.json()) as { cerebros: QuemLe[] }).cerebros : null;
  } catch {
    return null;
  }
}

// — O que a PSIA nota (backend/solis/padroes.py) ————————————————————————————————————
export type Observacao = {
  id: number;
  texto: string;
  /** 'novo': dedução dela, ele ainda não disse nada. */
  estado: 'novo' | 'certo' | 'corrigido';
  /** Saiu da conta de quando ele fala, e não do que ele disse. */
  ritmo: boolean;
  criada: string;
  fontes: { texto: string; quando: string }[];
};
export type Notado = { observacoes: Observacao[]; falas: number };

/** Lê; com `pedido`, muda antes: confirma, corrige, arranca a página, ou manda ela ler agora. */
export async function oQueElaNotou(
  pedido?: { faz: 'ler' } | { faz: 'confirmar' | 'arrancar'; id: number } | { faz: 'corrigir'; id: number; texto: string },
): Promise<Notado | { erro: string }> {
  const id = pedido && 'id' in pedido ? `/${pedido.id}` : '';
  const como: RequestInit | undefined = pedido && {
    method: pedido.faz === 'ler' ? 'POST' : pedido.faz === 'arrancar' ? 'DELETE' : 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: pedido.faz === 'corrigir' ? JSON.stringify({ texto: pedido.texto }) : pedido.faz === 'confirmar' ? '{}' : undefined,
  };
  try {
    const r = await fetch(`${BASE}/psia/notou${id}`, como);
    const corpo = await r.json();
    return r.ok ? (corpo as Notado) : { erro: corpo.motivo ?? 'Não deu certo. Tente de novo.' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

/** A última resposta da conversa num aviso do Windows (backend/solis/avisos.py). */
export async function avisarResposta(conversa: number): Promise<void> {
  await fetch(`${BASE}/avisos/resposta`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ conversa }),
  }).catch(() => null);
}

// — A mesa: o Conselho e a Arena (backend/solis/mesa.py) ————————————————————————————
export type TipoMesa = 'conselho' | 'arena';
export type FalaMesa = { letra: string; texto?: string; erro?: string; veredito?: string; segundos?: number };
export type Cadeira = FalaMesa & {
  /** Na Arena, só depois do voto. */
  nome?: string;
  fora?: string;
  entrada?: number | null;
  saida?: number | null;
  usd?: number | null;
};
export type Mesa = {
  id: number;
  tipo: TipoMesa;
  pedido: string;
  estado: 'rodando' | 'feito' | 'falhou' | 'parou' | 'interrompida';
  criada: string;
  dados: {
    quem: Cadeira[];
    fase?: string;
    motivo?: string;
    rodadas?: FalaMesa[][];
    consenso?: 'consenso' | 'parcial' | 'nenhum' | 'sozinha';
    sintese?: {
      convergem: string[];
      ideias: { de: string; texto: string }[];
      divergencias: string[];
      riscos: string[];
      recomendacao: string;
      decisao_dele: string;
    };
    plano?: { texto: string };
    voto?: string;
  };
};
export type PlacarMesa = { nome: string; jogos: number; vitorias: number; empates: number; taxa: number | null; segundos: number; tokens: number | null };
export type Mesas = { mesas: Mesa[]; lugares: { nome: string; rotulo: string; online: boolean }[]; placar: PlacarMesa[] };

// — As provas do Argos (backend/solis/provas.py) ———————————————————————————————————————
export type ModeloMedido = {
  chave: string; cerebro: string; modelo: string; nome: string; certas: number; n: number; de: number; ate: number; segundos: number;
  /** Dólares por mil tarefas, pelo preço de tabela; null: não achado. */
  por_mil: number | null;
  tokens: number | null;
  parcial?: boolean;
};
export type Veredito = { tipo: 'cedo' | 'melhor' | 'empate'; quem: string | null; por?: 'preço' | 'tempo'; entre?: string[] };
type Conceito = { id: string; nome: string; textos: string[] };
export type ProvasTudo = {
  geral: ModeloMedido[];
  veredito: Veredito;
  tipos: { id: string; nome: string; mede: string; serve: string; modelos: ModeloMedido[]; veredito: Veredito; erros: { nome: string; porque: string }[] }[];
  fila: number;
  minimo: number;
  feitas: { total: number; na_fila: number; falharam: number; quando: string | null } | null;
  espera: string;
  precos: boolean;
  sabe: string[];
  licao: (Conceito & { quantos: number; em: number }) | null;
  ja_visto: Conceito[];
  /** As entregas que ele julgou, por IA (boletim.py). */
  trabalho: (Boletim & { quem: string; nome: string })[];
};
/** `taxa`: a porcentagem aceita de primeira; null com poucas pra concluir. */
export type Boletim = { entregues: number; de_primeira: number; recusadas: number; total: number; taxa: number | null; voltas: number };
export type OQueMedir = {
  cerebros: { cerebro: string; nome: string; modelos: { id: string; rotulo: string }[] }[];
  sugeridos: { cerebro: string; modelo: string }[];
  tipos: { id: string; nome: string; mede: string }[];
  espaco: Record<string, number>;
  por_dia: Record<string, number>;
  maximo: number;
  vezes_max: number;
};

async function dasProvas<T>(rota: string, opcoes?: RequestInit): Promise<T | null> {
  try {
    const r = await fetch(`${BASE}/provas${rota}`, opcoes);
    return r.ok ? ((await r.json()) as T) : null;
  } catch {
    return null;
  }
}
const comCorpo = (corpo: unknown): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });

export const lerProvas = () => dasProvas<ProvasTudo>('');
export const modelosPraMedir = () => dasProvas<OQueMedir>('/modelos');
export const pararProvas = () => dasProvas<{ tirei: number }>('/fila', { method: 'DELETE' });
export const entendiConceito = (conceito: string, sim: boolean) => dasProvas<ProvasTudo>('/entendeu', comCorpo({ conceito, sim }));

export async function medirModelos(modelos: { cerebro: string; modelo: string }[], tipos: string[], vezes: number): Promise<{ provas: number } | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/provas`, comCorpo({ modelos, tipos, vezes }));
    const d = await r.json();
    return r.ok ? d : { erro: d.motivo ?? 'Não deu pra começar.' };
  } catch {
    return { erro: 'Servidor do Solis desligado.' };
  }
}

export async function lerMesas(tipo: TipoMesa): Promise<Mesas | null> {
  try {
    const r = await fetch(`${BASE}/mesas?tipo=${tipo}`);
    return r.ok ? ((await r.json()) as Mesas) : null;
  } catch {
    return null;
  }
}

export async function preverMesa(tipo: TipoMesa, quantas: number, rodadas: number, letras: number): Promise<{ pedidos: number; tokens: number; base: string } | null> {
  try {
    const r = await fetch(`${BASE}/mesas/previsao?tipo=${tipo}&quantas=${quantas}&rodadas=${rodadas}&letras=${letras}`);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

async function naMesa(caminho: string, corpo: unknown): Promise<Mesa | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/mesas${caminho}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(corpo),
    });
    const d = await r.json();
    return r.ok ? (d as Mesa) : { erro: d.motivo ?? 'Não deu.' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

export const abrirMesa = (tipo: TipoMesa, pedido: string, quem: string[], rodadas: number) => naMesa('', { tipo, pedido, quem, rodadas });
export const votarNaMesa = (id: number, voto: string) => naMesa(`/${id}/voto`, { voto });
export const planoDaMesa = (id: number, escolhas: string[], nota: string) => naMesa(`/${id}/plano`, { escolhas, nota });

export async function pararMesa(id: number): Promise<void> {
  await fetch(`${BASE}/mesas/${id}/parar`, { method: 'POST' }).catch(() => null);
}

export async function apagarMesa(id: number): Promise<void> {
  await fetch(`${BASE}/mesas/${id}`, { method: 'DELETE' }).catch(() => null);
}

// — O caderno do projeto (backend/solis/caderno.py) ————————————————————————————————
export type ParteDoProjeto = { quem: string; caminhos: string[]; papel: string };
export type EntradaCaderno = {
  id: number;
  cerebro: string;
  agente: string | null;
  estado: 'feito' | 'parou' | 'caiu';
  pedido: string;
  feito: string;
  por_que: string;
  falta: string;
  arquivos: { caminho: string; mais: number; menos: number }[];
  /** O que ela mudou da parte de outra. */
  fora: { caminho: string; dono: string }[];
  quando: string;
};
export type Caderno = {
  pasta: string | null;
  /** O CLAUDE.md, o AGENTS.md e o que eles puxam (regras.py). */
  regras: { caminho: string; letras: number }[];
  plano: string;
  partes: ParteDoProjeto[];
  entradas: EntradaCaderno[];
  /** Quem pode ter uma parte: os cérebros e os agentes. */
  quem: { nome: string; rotulo: string }[];
};

export async function lerCaderno(conversa: number): Promise<Caderno | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/caderno`);
    return r.ok ? ((await r.json()) as Caderno) : null;
  } catch {
    return null;
  }
}

export async function guardarCaderno(conversa: number, plano: string, partes: ParteDoProjeto[]): Promise<Caderno | null> {
  try {
    const r = await fetch(`${BASE}/conversas/${conversa}/caderno`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ plano, partes }),
    });
    return r.ok ? ((await r.json()) as Caderno) : null;
  } catch {
    return null;
  }
}

export async function apagarDoCaderno(id: number): Promise<void> {
  await fetch(`${BASE}/caderno/${id}`, { method: 'DELETE' }).catch(() => null);
}

// — Ferramentas e selos (backend/solis/selos.py) ————————————————————————————————————
export type FerramentaSolis = {
  id: string;
  nome: string;
  faz: string;
  icone: string;
  /** Onde roda, quanto pesa, quanto custa. */
  selos: string[];
  como: string;
  pronta: boolean;
  falta: string | null;
  /** A aba de Configurações que resolve o que falta. */
  onde: 'cerebros' | 'voz' | 'ferramentas' | null;
};

export async function lerFerramentas(): Promise<FerramentaSolis[] | null> {
  try {
    const r = await fetch(`${BASE}/ferramentas`);
    return r.ok ? ((await r.json()) as { ferramentas: FerramentaSolis[] }).ferramentas : null;
  } catch {
    return null;
  }
}

// — O Raio-X do projeto (backend/solis/raiox.py) ————————————————————————————————————
export type ExplicacaoRaioX = {
  resumo: string;
  caminho: string;
  partes: Record<string, string>;
  comece_por: { arquivo: string; por_que: string }[];
  por: string;
};
export type RaioXProjeto = {
  nome: string;
  arquivos: number;
  inteiro: boolean;
  linhas: number;
  linhas_de_teste: number;
  partes: { pasta: string; linhas: number; lingua: string | null; tipo: string | null; usa: { pasta: string; vezes: number }[] }[];
  pecas: { nome: string; faz: string }[];
  comandos: { comando: string; roda: string }[];
  servicos: string[];
  variaveis: string[];
  explicacao: ExplicacaoRaioX | null;
};

async function doRaioX<T>(caminho: string, method: 'GET' | 'POST'): Promise<T | { erro: string }> {
  try {
    const r = await fetch(`${BASE}${caminho}`, { method });
    const d = await r.json();
    return r.ok ? (d as T) : { erro: d.motivo ?? 'Não deu.' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

export const lerRaioX = (conversa: number) => doRaioX<RaioXProjeto>(`/conversas/${conversa}/raiox`, 'GET');
export const explicarRaioX = (conversa: number) => doRaioX<ExplicacaoRaioX>(`/conversas/${conversa}/raiox/explicar`, 'POST');

// — O treino (backend/solis/treino.py) ——————————————————————————————————————————————
export type SerieFeita = { reps: number; kg: number | null };
export type ExercicioDaFicha = {
  nome: string;
  series: number | null;
  /** "8-12", "10/8/6". */
  reps: string | null;
  kg: number | null;
  descanso: number | null;
  obs: string;
  /** Como foi da última vez. */
  ultimo?: { dia: string; series: SerieFeita[] } | null;
};
export type Ficha = { id: number; nome: string; foco: string; exercicios: ExercicioDaFicha[] };
export type TreinoFeito = { id: number; dia: string; ficha: string; obs: string; exercicios: { nome: string; series: SerieFeita[]; obs: string }[] };
export type Comida = { id: number; dia: string; o_que: string; kcal: number | null; proteina: number | null; estimado: boolean };
export type MetasTreino = { peso: number | null; treinos: number | null; kcal: number | null; proteina: number | null };
export type PainelTreino = {
  hoje: string;
  metas: MetasTreino;
  pesos: { id: number; dia: string; kg: number; media: number }[];
  /** Kg por semana; null: poucas pesagens pra dizer. */
  ritmo: number | null;
  semanas: { de: string; treinos: number }[];
  treinos: TreinoFeito[];
  fichas: Ficha[];
  cargas: { nome: string; pontos: { dia: string; kg: number; reps: number }[] }[];
  comida: { hoje: Comida[]; total: { kcal: number; proteina: number; sem_numero: number }; media: { kcal: number; proteina: number; dias: number } | null };
};

async function doTreino(caminho: string, method: string, corpo?: unknown): Promise<PainelTreino | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/treino${caminho}`, {
      method,
      ...(corpo !== undefined && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }),
    });
    const d = await r.json();
    return r.ok ? (d as PainelTreino) : { erro: d.motivo ?? 'Não deu pra salvar.' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

export const lerTreino = () => doTreino('', 'GET');
export const anotarPeso = (kg: string, dia: string) => doTreino('/peso', 'POST', { kg, dia });
export const anotarTreino = (t: { ficha: string; dia: string; exercicios: { nome: string; series: { reps: string; kg: string }[]; obs?: string }[] }) =>
  doTreino('/treinos', 'POST', t);
export const guardarFicha = (f: { nome: string; foco: string; exercicios: string }) => doTreino('/fichas', 'POST', f);
export const guardarMetasTreino = (m: Partial<Record<keyof MetasTreino, string>>) => doTreino('/metas', 'PUT', m);
export const anotarComida = (c: { o_que: string; kcal?: string; proteina?: string }) => doTreino('/comida', 'POST', c);
export const apagarDoTreino = (id: number) => doTreino(`/${id}`, 'DELETE');

// — Automações (backend/solis/automacoes.py) ————————————————————————————————————————
export type Automacao = {
  id: number;
  nome: string;
  ativa: boolean;
  /** "Quando aparecer um arquivo novo "*.pdf" em …" */
  quando: string;
  passos: string[];
  usa_ia: boolean;
  rodando: boolean;
  proxima: string | null;
  /** A página que não abriu na última olhada. */
  erro: string | null;
  vezes: { id: number; o_que: string; resultado: string; ok: boolean; conversa: number | null; quando: string }[];
};

async function dasAutomacoes(caminho = '', init?: RequestInit): Promise<Automacao[] | { erro: string }> {
  try {
    const r = await fetch(`${BASE}/automacoes${caminho}`, init);
    const d = await r.json();
    return r.ok ? (d as { automacoes: Automacao[] }).automacoes : { erro: d.motivo ?? 'Não deu.' };
  } catch {
    return { erro: 'Não consegui falar com o servidor do Solis.' };
  }
}

export const lerAutomacoes = () => dasAutomacoes();
export const ligarAutomacao = (id: number, ativa: boolean) =>
  dasAutomacoes(`/${id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ativa }) });
export const apagarAutomacao = (id: number) => dasAutomacoes(`/${id}`, { method: 'DELETE' });

// — A linha do tempo dos agentes (backend/solis/linha.py) ——————————————————————————————
export type LinhaDoTempo = {
  conversa: number;
  /** A fala que pediu: é dela que o voltar desfaz em diante. */
  mensagem: number;
  quando: string;
  /** "Solis", o nome do agente, ou "Automação …". */
  quem: string;
  agente: number | null;
  cerebro: string | null;
  pedido: string;
  arquivos: { tipo: 'criou' | 'mudou' | 'moveu' | 'copiou' | 'apagou'; caminho: string; para: string | null }[];
  comandos: string[];
  /** Há arquivo pra voltar. */
  volta: boolean;
  /** Quem mexeu nos mesmos arquivos depois, em outra conversa. */
  depois: string[];
};

export async function lerLinhaDoTempo(): Promise<LinhaDoTempo[] | null> {
  try {
    const r = await fetch(`${BASE}/linha-do-tempo`);
    return r.ok ? ((await r.json()) as { linhas: LinhaDoTempo[] }).linhas : null;
  } catch {
    return null;
  }
}

// — As peças: funções que o Solis criou pra si (backend/solis/oficina.py) ————————————————
export type Peca = { nome: string; descricao: string; dados: Record<string, string>; mexe: string[]; quando: string };

export async function lerPecas(): Promise<Peca[]> {
  try {
    const r = await fetch(`${BASE}/pecas`);
    return r.ok ? ((await r.json()) as { pecas: Peca[] }).pecas : [];
  } catch {
    return [];
  }
}

export async function tirarPeca(nome: string): Promise<boolean> {
  try {
    return (await fetch(`${BASE}/pecas/${encodeURIComponent(nome)}`, { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}
