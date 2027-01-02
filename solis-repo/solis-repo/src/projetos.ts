import { BASE, type Guardiao } from './servidor';

/** Os projetos, as entregas e o GitHub (backend/solis/rotas_projetos.py). Todo erro volta em palavras, pra mostrar como veio. */
export type Contas = { andando: number; rever: number; paradas: number; propostas: number; prontas: number };
export type ProjetoResumo = { id: number; nome: string; instrucoes: string; pasta: string | null; objetivo: string; entregas: Contas; atualizado: string };
export type EstadoEntrega = 'proposta' | 'fila' | 'fazendo' | 'esperando' | 'revisao' | 'parada' | 'pronta' | 'descartada';
export type Conferida = {
  pronta: boolean;
  falta: string[];
  resumo: string;
  /** Quem conferiu, e se foi a mesma IA que fez. */
  por: string | null;
  mesma: boolean;
  /** O comando do projeto passou? null: não há comando. */
  passou: boolean | null;
  ja_falhava?: boolean;
  /** Quem fez afirma que testou, e não rodou nem abriu nada. */
  so_disse?: boolean;
  mudou: number;
  saida?: string;
};
export type Entrega = {
  id: number;
  projeto: number;
  titulo: string;
  pedido: string;
  pronta_quando: string;
  estado: EstadoEntrega;
  motivo: string;
  volta: number | null;
  cerebro: string | null;
  modelo: string | null;
  so_ele: boolean;
  corrida: string | null;
  conversa: number | null;
  feita_por: string | null;
  conferida: Conferida | null;
  commit_final: string | null;
  tentativas: number;
  criada: string;
  atualizada: string;
  depende: number[];
  agente: { id: number; nome: string } | null;
  fase: string;
  espera_por: { id: number; titulo: string; estado: EstadoEntrega }[];
  /** A rotina de que ela nasceu, e se fechou sem ele: entrou sozinha, ou não havia nada pra mudar. */
  ordem: { agendada: number; nome: string; fim: '' | 'sozinha' | 'nada' } | null;
};
export type ArquivoEntrega = { caminho: string; status: string; mais: number; menos: number; binario: boolean };
/** Uma do mesmo projeto que já tratou do mesmo assunto, e o fim que teve (historico.py). */
export type Parecida = { id: number; titulo: string; estado: EstadoEntrega; houve: string };
/** O que ela gastou, com quem conferiu, e quanto tempo quem fez trabalhou. */
export type Esforco = { tokens: number; pedidos: number; segundos: number };
/** `fotos`: o print da página antes e depois dela (retrato.py), quando há página. */
export type EntregaInteira = Entrega & { arquivos: ArquivoEntrega[]; previa: string | null; fotos: ('antes' | 'depois')[]; parecidas: Parecida[]; esforco: Esforco | null };
export type Combinado = { objetivo: string; preparar: string; conferir: string };
export type Codigo = {
  pasta: string | null;
  aqui: boolean;
  servidor: boolean;
  git: boolean;
  /** 'dono/nome' no GitHub. */
  repo: string | null;
  /** A pasta que ele tem no PC, quando o Solis mora na nuvem. */
  do_pc: string | null;
  /** O usuário do GitHub ligado no Solis. */
  github: string | null;
  guardado?: boolean;
  ramo?: string;
  sem_guardar?: number;
  a_frente?: number;
  atras?: number;
  origin?: boolean;
  ultimo?: { titulo: string; quando: string } | null;
  sugere?: { preparar: string; conferir: string };
  combinado: Combinado;
  /** O que ele corrigiu nas revisões e vale sempre neste projeto. */
  licoes: { id: number; texto: string; quando: string }[];
  previa: string | null;
};
export type Item = {
  tipo: 'cartao' | 'revisao' | 'parada' | 'proposta' | 'arena';
  id: number | string;
  projeto?: number;
  conversa?: number | null;
  titulo: string;
  quem: string | null;
  detalhe?: string;
  pronta?: boolean;
  quando?: string;
  desde?: number;
};
export type GitHub = {
  quem: string | null;
  copia: { repo: string; quando?: string; dia?: string; tamanho?: number; erro?: string } | null;
  pede_senha: boolean;
};
export type NaoDeu = { motivo: string; guardiao?: Guardiao };
type R<T> = Promise<T | NaoDeu>;
export const naoDeu = (x: unknown): x is NaoDeu => typeof x === 'object' && x !== null && 'motivo' in x && !('estado' in x);

async function pedir<T>(metodo: string, caminho: string, corpo?: unknown): R<T> {
  try {
    const r = await fetch(`${BASE}${caminho}`, {
      method: metodo,
      ...(corpo === undefined ? {} : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }),
    });
    const d = await r.json().catch(() => null);
    return r.ok ? (d as T) : { motivo: d?.motivo ?? 'Não deu certo.', guardiao: d?.guardiao };
  } catch {
    return { motivo: 'Não consegui falar com o servidor do Solis.' };
  }
}

export type Pasta = { pastas: { nome: string; quantos: number }[]; arquivos: { nome: string; caminho: string; tamanho: number }[] };

/** Um começo pronto (modelos_projeto.py): as entregas que ele propõe, na ordem. */
export type ModeloDeProjeto = { id: string; nome: string; dica: string; entregas: string[] };

export const projetos = {
  resumo: () => pedir<{ projetos: ProjetoResumo[] }>('GET', '/projetos/resumo'),
  doZero: (nome: string, objetivo: string, modelo: string) => pedir<{ id: number }>('POST', '/projetos/do-zero', { nome, objetivo, modelo }),
  modelos: () => pedir<{ modelos: ModeloDeProjeto[] }>('GET', '/projetos/modelos'),
  doGitHub: (repo: string, projeto?: number) => pedir<{ id: number }>('POST', '/projetos/do-github', { repo, projeto }),
  codigo: (id: number) => pedir<Codigo>('GET', `/projetos/${id}/codigo`),
  combinar: (id: number, c: Combinado) => pedir<Combinado>('PUT', `/projetos/${id}/combinado`, c),
  ligarGit: (id: number) => pedir<{ codigo: Codigo }>('POST', `/projetos/${id}/ligar-git`),
  mandar: (id: number, mesmo_assim: boolean) => pedir<{ codigo: Codigo }>('POST', `/projetos/${id}/mandar`, { mesmo_assim }),
  trazer: (id: number) => pedir<{ codigo: Codigo; trouxe: number }>('POST', `/projetos/${id}/trazer`),
  porNoGitHub: (id: number, mesmo_assim: boolean) => pedir<{ codigo: Codigo; repo: string }>('POST', `/projetos/${id}/no-github`, { mesmo_assim }),
  planejar: (id: number, pedido: string) => pedir<{ entregas: Entrega[] }>('POST', `/projetos/${id}/planejar`, { pedido }),
  tirarLicao: (id: number, licao: number) => pedir<{ ok: boolean }>('DELETE', `/projetos/${id}/licoes/${licao}`),
  pasta: (id: number, pasta: string, busca: string) => pedir<Pasta>('GET', `/projetos/${id}/pasta?${new URLSearchParams({ pasta, busca })}`),
  arquivo: (id: number, caminho: string) => pedir<{ texto: string | null; tamanho: number; cortado: boolean }>('GET', `/projetos/${id}/pasta/arquivo?${new URLSearchParams({ caminho })}`),
  conversas: (id: number) => pedir<{ conversas: { id: number; titulo: string; atualizada: string }[] }>('GET', `/projetos/${id}/conversas`),
  conversar: (id: number) => pedir<{ id: number }>('POST', `/projetos/${id}/conversas`),
};

export type NovaEntrega = {
  projeto: number;
  pedido: string;
  pronta_quando?: string;
  agente?: number | null;
  cerebro?: string | null;
  so_ele?: boolean;
  corrida?: string[];
  ja?: boolean;
};

/** O que ele comenta na revisão: numa linha do código, ou num elemento apontado na página. */
export type Comentario = { arquivo: string; linha: number | null; elemento?: string; texto: string };

export const entregas = {
  lista: (projeto: number) => pedir<{ entregas: Entrega[]; ao_mesmo_tempo: number }>('GET', `/entregas?projeto=${projeto}`),
  ver: (id: number) => pedir<EntregaInteira>('GET', `/entregas/${id}`),
  diff: (id: number, arquivo: string) => pedir<{ diff: string }>('GET', `/entregas/${id}/diff?arquivo=${encodeURIComponent(arquivo)}`),
  criar: (e: NovaEntrega) => pedir<{ entregas: Entrega[] }>('POST', '/entregas', e),
  mudar: (id: number, campos: Partial<Pick<Entrega, 'titulo' | 'pedido' | 'pronta_quando' | 'cerebro' | 'so_ele'>>) => pedir<Entrega>('PUT', `/entregas/${id}`, campos),
  descartar: (id: number, motivo: string) => pedir<Entrega>('POST', `/entregas/${id}/descartar`, { motivo }),
  perguntar: (id: number, pergunta: string) => pedir<{ resposta: string; por: string }>('POST', `/entregas/${id}/pergunta`, { pergunta }),
  fazer: (id: number, acao: 'comecar' | 'parar' | 'aceitar' | 'desfazer') => pedir<Entrega>('POST', `/entregas/${id}/${acao}`),
  devolver: (id: number, texto: string, comentarios: Comentario[]) => pedir<Entrega>('POST', `/entregas/${id}/devolver`, { texto, comentarios }),
  recado: (id: number, texto: string) => pedir<Entrega>('POST', `/entregas/${id}/recado`, { texto }),
};

export const precisaDeVoce = () => pedir<{ itens: Item[]; agora: number }>('GET', '/precisa-de-voce');

export const github = {
  ver: () => pedir<GitHub>('GET', '/github'),
  ligar: (token: string) => pedir<GitHub>('PUT', '/github', { token }),
  desligar: () => pedir<GitHub>('DELETE', '/github'),
  repositorios: () => pedir<{ repositorios: { nome: string; privado: boolean; descricao: string; escreve: boolean }[] }>('GET', '/github/repositorios'),
  ligarCopia: (repo: string, senha: string) => pedir<GitHub>('PUT', '/github/copia', { repo, senha }),
  copiarAgora: () => pedir<GitHub>('POST', '/github/copia'),
  desligarCopia: () => pedir<GitHub>('DELETE', '/github/copia'),
  buscarCopia: (repo: string, senha: string) => pedir<{ dia: string; tamanho: number }>('POST', '/github/copia/buscar', { repo, senha }),
};

/** O endereço da prévia na tela: o mesmo servidor, com a assinatura dele. */
export const fotoDaEntrega = (id: number, qual: string, versao: string) => `${BASE}/entregas/${id}/foto/${qual}?v=${encodeURIComponent(versao)}`;
export const enderecoDaPrevia = (caminho: string) => `${BASE}${caminho}`;

/** Quem está de fora escutando se o servidor vive (backend/solis/batimento.py). `vale`: só no servidor. */
export type Batimento = { vale: boolean; ligado: boolean; bateu: string | null; erro: string | null };
export const batimento = {
  ver: () => pedir<Batimento>('GET', '/batimento'),
  ligar: (endereco: string) => pedir<Batimento>('PUT', '/batimento', { endereco }),
  desligar: () => pedir<Batimento>('DELETE', '/batimento'),
};

/** Os servidores MCP que não vieram na mudança de máquina, e por quê. */
export const mcpQueFicaram = () => pedir<{ ficaram: { nome: string; porque: string }[] }>('GET', '/mcp');
export const esquecerMcpQueFicaram = () => pedir<{ ok: boolean }>('DELETE', '/mcp/ficaram');
