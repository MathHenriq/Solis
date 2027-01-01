import { rotuloPrazo } from './datas';
import { NOMES_CEREBRO, type Etapa } from './servidor';

/** Das etapas cruas do servidor (backend/solis/etapas.py) pras frases da tela.
 *
 *  O servidor conta tudo — o processo do CLI subindo, a primeira linha, a
 *  primeira palavra. A tela agrupa em poucas frases que dizem o que importa:
 *  o que foi buscado, quem foi escolhido, quanto ele levou pra pensar, e se
 *  alguém falhou no caminho. Referência: referencias/telas/20-conversa-etapas.png. */

export type Passo = {
  /** `falhou`: o cérebro não respondeu e o Solis passou pro próximo. */
  estado: 'feita' | 'atual' | 'futura' | 'falhou';
  texto: string;
  /** O texto inteiro (o caminho completo), quando a linha mostra só o nome. */
  titulo?: string;
  /** Um comando no terminal: o fim da saída dele, que a linha abre. */
  saida?: string;
};

/** "C:\...\anexos\2026-11-11\27922b54-placa.png" vira "placa.png": na
 *  linha da etapa, o nome do arquivo (como no Claude); o caminho vai no title. */
export function nomeDoArquivo(caminho: string): string {
  const nome = caminho.split(/[\\/]/).pop() || caminho;
  return /[\\/]anexos[\\/]/.test(caminho) ? nome.replace(/^[0-9a-f]{8}-/, '') : nome;
}

export const quem = (c?: string) =>
  c === 'local' ? 'o modelo local' : NOMES_CEREBRO[c ?? ''] ? `o ${NOMES_CEREBRO[c ?? '']}` : 'o modelo';
export const maiuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** A primeira palavra que vale: a depois da última volta com as ferramentas
 *  (`com_corpo`, backend/solis/roteador.py). A de antes era a marca de que o
 *  cérebro precisava delas, não a resposta. */
function primeiraPalavra<T extends { etapa?: string }>(lista: T[]): T | undefined {
  let inicio = -1;
  lista.forEach((x, i) => {
    if (x.etapa === 'com_corpo') inicio = i;
  });
  return lista.slice(inicio + 1).find((x) => x.etapa === 'primeira_palavra');
}

const plural = (n: number, um: string, varios: string, nenhum: string) =>
  n === 0 ? nenhum : `${n} ${n === 1 ? um : varios}`;

/** "4,2 s": com uma casa, vírgula decimal. */
/** A página lida era maior que o limite do minuto (apis._encurtar). */
const LI_PARTE = 'Usei só uma parte do que li: o resto não coube no limite grátis';
const SEM_O_COMECO = 'A conversa está comprida: o começo dela não coube no limite grátis';

export const segundos = (s: number) => `${s.toFixed(1).replace('.', ',')} s`;

/** Etapa com a hora em que chegou no front. Só existe nas respostas ao vivo:
 *  é o que deixa o relógio da etapa atual andar entre um evento e outro. */
export type EtapaRecebida = Etapa & { recebida?: number };

/** O que o Solis fez quando respondeu em código, sem modelo (rapidas.py). */
const RAPIDA: Record<string, string> = {
  hora: 'Vi a hora no relógio',
  data: 'Vi a data no calendário',
  agenda: 'Li a sua agenda',
  tarefas: 'Li as suas tarefas',
  lembrete: 'Anotei o lembrete',
  lancamento: 'Anotei o lançamento',
  gastos: 'Somei os lançamentos',
};

/** Uma ferramenta usada, em uma frase: as do PC no modelo local (pc.py) e as
 *  do Claude pelo Agent SDK (agente.py), inclusive as do próprio Solis. */
export function textoFerramenta(f: Pick<Etapa, 'ferramenta' | 'alvo' | 'fundo'>): string {
  const alvo = f.alvo ?? '';
  const ehArquivo = ['ler_arquivo', 'Read', 'Write', 'Edit', 'MultiEdit', 'NotebookEdit'].includes(f.ferramenta ?? '');
  const em = alvo ? ` ${ehArquivo ? nomeDoArquivo(alvo) : alvo}` : '';
  switch (f.ferramenta) {
    case 'ler_arquivo':
    case 'Read':
      return `Li${em}`;
    case 'buscar_arquivos':
    case 'Grep':
      return `Procurei "${alvo}" nos seus arquivos`;
    case 'Glob':
      return `Procurei arquivos${em}`;
    case 'listar_pasta':
    case 'LS':
      return alvo ? `Olhei a pasta${em}` : 'Olhei as pastas autorizadas';
    case 'Write':
      // No modo de planejar, o Claude Code guarda o plano num arquivo dele
      // (~/.claude/plans/<nome sorteado>.md): o nome do arquivo não diz nada.
      return /[\\/]\.claude[\\/]plans[\\/]/.test(alvo) ? 'Escrevi o plano' : `Escrevi${em}`;
    case 'Edit':
    case 'MultiEdit':
    case 'NotebookEdit':
      return `Editei${em}`;
    case 'Bash':
    case 'PowerShell':
      return f.fundo ? `Deixei rodando em segundo plano: ${alvo}` : `Rodei no terminal: ${alvo}`;
    case 'WebSearch':
      return `Pesquisei "${alvo}" na web`;
    case 'WebFetch':
      return `Li a página${em}`;
    case 'ExitPlanMode':
      return 'Mostrei o plano';
    case 'Skill':
      // "anthropic-skills:docx" é a docx da conta do claude.ai: o nome, sem o prefixo.
      return alvo ? `Segui a skill ${alvo.split(':').pop()}` : 'Segui uma skill';
    case 'Task':
    case 'Agent':
      return alvo ? `Pedi a um ajudante: ${alvo}` : 'Pedi a um ajudante';
    case 'mcp__solis__hora':
      return RAPIDA.hora;
    case 'mcp__solis__criar_lembrete':
      return `Anotei o lembrete${alvo ? `: ${alvo}` : ''}`;
    case 'mcp__solis__marcar_compromisso':
      return `Pus na agenda${alvo ? `: ${alvo}` : ''}`;
    case 'mcp__solis__desmarcar_compromisso':
      return `Tirei da agenda${alvo ? `: ${alvo}` : ''}`;
    case 'mcp__solis__mandar_no_whatsapp':
      return 'Mandei no seu WhatsApp';
    case 'mcp__solis__me_ligar':
      return 'Liguei pra você';
    case 'mcp__solis__resumo_do_dia':
      return 'Juntei o que foi feito no dia';
    case 'mcp__solis__agendar_tarefa':
      // O nome e o horário ficam no cartão de aprovação, logo acima.
      return 'Agendei a tarefa';
    case 'mcp__solis__chamar_agente':
      return `Chamei ${alvo || 'um agente'}`;
    case 'mcp__solis__criar_agente':
      return `Guardei o agente${em}`;
    case 'mcp__navegador__browser_navigate':
      return `Abri a página ${siteDe(alvo)}`;
    case 'mcp__navegador__browser_navigate_back':
      return 'Voltei uma página';
    case 'mcp__navegador__browser_snapshot':
      return `Li a página${alvo ? ` ${alvo}` : ''}`;
    case 'mcp__navegador__browser_find':
      return `Procurei "${alvo}" na página`;
    case 'mcp__navegador__browser_take_screenshot':
      return `Olhei a página${alvo ? ` ${alvo}` : ''}`;
    case 'mcp__navegador__browser_tabs':
      return alvo.startsWith('http') ? `Abri uma aba: ${siteDe(alvo)}` : 'Olhei as abas';
    case 'mcp__navegador__browser_wait_for':
      return 'Esperei a página carregar';
    case 'mcp__navegador__browser_hover':
      return 'Passei o mouse na página';
    case 'mcp__navegador__browser_console_messages':
      return 'Li o console da página';
    case 'mcp__navegador__browser_network_requests':
    case 'mcp__navegador__browser_network_request':
      return 'Olhei o que a página carregou';
    case 'mcp__solis__tela_ver':
    case 'mcp__solis__olhar_tela':
      return 'Olhei a tela';
    case 'mcp__solis__olhar_camera':
      return 'Olhei pela câmera';
    case 'mcp__solis__mover_arquivos':
      return alvo ? `Movi ${alvo}` : 'Movi arquivos';
    case 'mcp__solis__copiar_arquivos':
      return alvo ? `Copiei ${alvo}` : 'Copiei arquivos';
    case 'mcp__solis__apagar_arquivos':
      return alvo ? `Mandei pra Lixeira: ${alvo}` : 'Mandei arquivos pra Lixeira';
    case 'mcp__solis__tela_clicar':
      return 'Cliquei na tela';
    case 'mcp__solis__tela_digitar':
      return alvo ? `Digitei "${alvo.length > 60 ? `${alvo.slice(0, 60)}…` : alvo}"` : 'Digitei um texto';
    case 'mcp__solis__tela_tecla':
      return `Apertei ${alvo}`;
    case 'mcp__solis__tela_rolar':
      return `Rolei a tela pra ${alvo || 'baixo'}`;
    case 'mcp__solis__tela_mover':
      return 'Levei o mouse';
    case 'mcp__solis__montar_plano':
      return 'Guardei o plano';
    case 'mcp__solis__ver_planos':
      return 'Olhei os seus planos';
    case 'mcp__solis__ver_ligacoes':
      return alvo ? `Vi o que se liga a ${alvo}` : 'Olhei a rede do que eu sei';
    case 'mcp__solis__consultar_fontes':
      return alvo ? `Procurei "${alvo}" nas fontes` : 'Olhei as fontes';
    case 'mcp__solis__ver_provas':
      return 'Olhei o que o Argos mediu';
    case 'mcp__solis__medir_modelos':
      return 'Pus as provas na fila';
    case 'mcp__solis__guardar_fonte':
      return 'Guardei a fonte';
    case 'mcp__solis__ver_trabalhos':
      return 'Olhei o que está rodando';
    case 'mcp__solis__escrever_skill':
      return 'Guardei a skill';
    case 'mcp__solis__ajustar_tom':
      return 'Ajustei o tom';
    case 'mcp__solis__ver_agenda':
      return RAPIDA.agenda;
    case 'mcp__solis__ver_tarefas':
      return RAPIDA.tarefas;
    case 'mcp__solis__buscar_memoria':
      return `Busquei "${alvo}" na memória`;
    case 'mcp__solis__ata_da_reuniao':
      return alvo ? `Li a ata da reunião: ${alvo}` : 'Vi a reunião e li a ata';
    case 'mcp__solis__ligar_pc':
      return alvo ? `Liguei o ${alvo} pela rede` : 'Liguei o PC pela rede';
    case 'mcp__solis__converter_documento':
      return alvo ? `Converti ${nomeDoArquivo(alvo)}` : 'Converti o documento';
    case 'mcp__solis__recalcular_planilha':
      return alvo ? `Recalculei ${nomeDoArquivo(alvo)}` : 'Recalculei a planilha';
    case 'mcp__solis__preparar_libreoffice':
      return 'Baixei o LibreOffice';
    default: {
      const c = conectorDe(f.ferramenta);
      if (c) return `Usei o ${c.nome}: ${c.acao}`;
      // Agir na página: o servidor já manda a frase ("Cliquei em botão Enviar").
      if (f.ferramenta?.startsWith('mcp__navegador__')) return alvo || 'Usei o navegador';
      return `Usei ${(f.ferramenta ?? '').replace(/^mcp__\w+?__/, '').replace(/_/g, ' ')}`;
    }
  }
}

/** O que um ajudante está fazendo agora, em uma frase no presente — a mesma
 *  ferramenta que textoFerramenta conta no passado ("Li x" → "Lendo x"). */
export function textoAgora(f: Pick<Etapa, 'ferramenta' | 'alvo'>): string {
  const alvo = f.alvo ?? '';
  const arquivo = alvo ? ` ${nomeDoArquivo(alvo)}` : '';
  switch (f.ferramenta) {
    case 'Read':
      return `Lendo${arquivo}`;
    case 'Write':
      return `Escrevendo${arquivo}`;
    case 'Edit':
    case 'MultiEdit':
    case 'NotebookEdit':
      return `Editando${arquivo}`;
    case 'Bash':
    case 'PowerShell':
      return `Rodando no terminal: ${alvo}`;
    case 'Grep':
      return `Procurando "${alvo}"`;
    case 'Glob':
    case 'LS':
      return 'Olhando os arquivos';
    case 'WebSearch':
      return `Pesquisando "${alvo}" na web`;
    case 'WebFetch':
      return 'Lendo uma página';
    case 'mcp__solis__olhar_camera':
      return 'Olhando pela câmera';
    case 'mcp__solis__olhar_tela':
      return 'Olhando a tela';
    case 'mcp__solis__ata_da_reuniao':
      return 'Lendo a ata da reunião';
    case 'mcp__solis__ligar_pc':
      return alvo ? `Ligando o ${alvo} pela rede` : 'Ligando o PC pela rede';
    case 'mcp__solis__mover_arquivos':
      return 'Movendo arquivos';
    case 'mcp__solis__copiar_arquivos':
      return 'Copiando arquivos';
    case 'mcp__solis__apagar_arquivos':
      return 'Mandando arquivos pra Lixeira';
    case 'mcp__solis__converter_documento':
      return alvo ? `Convertendo ${nomeDoArquivo(alvo)}` : 'Convertendo o documento';
    case 'mcp__solis__recalcular_planilha':
      return alvo ? `Recalculando ${nomeDoArquivo(alvo)}` : 'Recalculando a planilha';
    case 'mcp__solis__preparar_libreoffice':
      return 'Baixando o LibreOffice (uma vez só, uns 3 minutos)';
    default:
      return f.ferramenta?.startsWith('mcp__navegador__') ? 'Usando o navegador' : 'Trabalhando';
  }
}

/** Os comandos rodando agora, com o fim da saída até aqui: a etapa `saida`
 *  cujo resultado (a `ferramenta` com o mesmo id) ainda não chegou. */
export function comandosRodando(etapas: Etapa[]): Etapa[] {
  const acabaram = new Set(etapas.filter((e) => e.etapa === 'ferramenta' && e.id).map((e) => e.id));
  return etapas.filter((e) => e.etapa === 'saida' && !acabaram.has(e.id));
}

/** "g1.globo.com" de https://www.g1.globo.com/economia — o que a linha da
 *  etapa mostra (o endereço inteiro vai no title). */
export function siteDe(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '') || url;
  } catch {
    return url;
  }
}

/** Um conector da conta do claude.ai: as ferramentas chegam como
 *  mcp__claude_ai_<Conector>__<ação> (backend agente.conector_de). */
export function conectorDe(ferramenta?: string): { nome: string; acao: string } | null {
  const m = /^mcp__claude_ai_(.+?)__(.+)$/.exec(ferramenta ?? '');
  if (m) return { nome: m[1].replace(/_/g, ' '), acao: m[2] };
  // Um servidor MCP que o Matheus pôs (Configurações → Servidores MCP) conta
  // como conector; os do próprio Solis (solis, navegador) têm frases próprias.
  const s = /^mcp__(.+?)__(.+)$/.exec(ferramenta ?? '');
  return s && s[1] !== 'solis' && s[1] !== 'navegador' ? { nome: s[1], acao: s[2] } : null;
}

/** As fontes de uma resposta: as páginas lidas (pelo Claude ou um ajudante) e
 *  o que a busca achou e não foi lido. O título vem da busca, quando houver. */
export type Fonte = { url: string; titulo: string };
export function fontesDe(etapas: Etapa[]): { lidas: Fonte[]; achadas: Fonte[] } {
  const titulos = new Map<string, string>();
  for (const e of etapas) for (const l of e.links ?? []) if (l.titulo) titulos.set(l.url, l.titulo);
  const lidas: Fonte[] = [];
  const vistas = new Set<string>();
  const ler = (url?: string) => {
    if (!url || !/^https?:\/\//.test(url) || vistas.has(url)) return;
    vistas.add(url);
    lidas.push({ url, titulo: titulos.get(url) ?? '' });
  };
  for (const e of etapas) {
    if (e.etapa === 'ferramenta' && e.ferramenta === 'WebFetch' && e.ok !== false) ler(e.alvo);
    if (e.etapa === 'fonte') ler(e.url);
    // O relatório que veio sozinho: as fontes da rodada inteira.
    for (const f of e.etapa === 'fontes' ? (e.fontes ?? []) : []) {
      if (f.titulo) titulos.set(f.url, f.titulo);
      if (f.lida) ler(f.url);
    }
  }
  const achadas: Fonte[] = [];
  const naRodada = etapas.flatMap((e) => (e.etapa === 'fontes' ? (e.fontes ?? []).filter((f) => !f.lida) : []));
  for (const f of naRodada)
    if (!vistas.has(f.url)) {
      vistas.add(f.url);
      achadas.push({ url: f.url, titulo: f.titulo });
    }
  for (const e of etapas)
    for (const l of e.links ?? [])
      if (!vistas.has(l.url)) {
        vistas.add(l.url);
        achadas.push({ url: l.url, titulo: l.titulo });
      }
  return { lidas, achadas };
}

/** Os pedidos de aprovação que ainda esperam o Matheus. */
/** O plano B dito na resposta, sem abrir as etapas: quem ficou de fora antes de
 *  quem respondeu, e por quê. O que passa a vez de propósito não é queda. */
export function planoB(etapas: Etapa[]): string | null {
  if (!etapas.some((e) => e.etapa === 'fim' && e.cerebro)) return null;
  const quedas = etapas.filter((e) => e.etapa === 'queda' && e.motivo !== 'precisa de ferramenta');
  if (!quedas.length) return null;
  return quedas.map((e) => `${maiuscula(quem(e.cerebro))} não respondeu (${e.motivo ?? 'sem motivo'})`).join('; ');
}

export function aprovacoesPendentes(etapas: Etapa[]): Etapa[] {
  const respondidas = new Set(etapas.filter((e) => e.etapa === 'aprovacao_resposta').map((e) => e.id));
  return etapas.filter((e) => e.etapa === 'aprovacao' && !respondidas.has(e.id));
}

export function passos(etapas: EtapaRecebida[], vivo: boolean, agora = Date.now()): Passo[] {
  const saida: Passo[] = [];
  const rapida = etapas.find((e) => e.etapa === 'rapida');
  if (rapida) return [{ estado: 'feita', texto: RAPIDA[rapida.tipo ?? ''] ?? 'Respondi na hora' }];
  const memoria = etapas.find((e) => e.etapa === 'memoria');
  // A resposta que o Claude começou sozinho (um comando em segundo plano
  // acabou): não houve busca nem escolha — começa no aviso.
  const sozinha = etapas.some((e) => e.etapa === 'sozinha');
  if (sozinha) saida.push({ estado: 'feita', texto: 'Um comando em segundo plano terminou' });
  else if (!memoria) {
    if (vivo) {
      saida.push({ estado: 'atual', texto: 'Buscando na memória…' });
      saida.push({ estado: 'futura', texto: 'Escolher quem responde' });
      saida.push({ estado: 'futura', texto: 'Escrever a resposta' });
    }
    return saida;
  }
  if (memoria) saida.push({
    estado: 'feita',
    // Os arquivos só aparecem quando algum entrou: "nenhum trecho dos seus
    // arquivos" em toda resposta seria ruído pra quem nem tem arquivo.
    texto:
      'Busquei na memória: ' +
      plural(memoria.memorias ?? 0, 'memória', 'memórias', 'nenhuma memória') +
      (memoria.arquivos ? ', ' : ' e ') +
      plural(memoria.trechos ?? 0, 'trecho de conversa antiga', 'trechos de conversas antigas', 'nenhum trecho de conversa antiga') +
      (memoria.arquivos
        ? ' e ' + plural(memoria.arquivos, 'trecho dos seus arquivos', 'trechos dos seus arquivos', '')
        : ''),
  });

  // Cada tentativa começa num `cerebro` e acaba na primeira palavra ou numa queda.
  etapas.forEach((e, i) => {
    if (e.etapa !== 'cerebro') return;
    const fim = etapas.findIndex((x, j) => j > i && x.etapa === 'cerebro');
    const tentativa = etapas.slice(i + 1, fim === -1 ? undefined : fim);
    const nome = quem(e.cerebro);
    if (!sozinha && etapas.some((x) => x.etapa === 'pesquisa'))
      saida.push({ estado: 'feita', texto: 'Modo pesquisa: várias fontes, com citações' });
    if (!sozinha) saida.push({ estado: 'feita', texto: `Escolhi ${nome}` });

    // O que ele fez antes de responder, um passo por uso, na ordem: as
    // ferramentas e o que o Matheus respondeu nos cartões de aprovação.
    const pedidos = new Map(tentativa.filter((x) => x.etapa === 'aprovacao').map((x) => [x.id, x]));
    let esperando = false;
    // Recusado, o Claude recebe a ferramenta como erro: o "não deu" depois do
    // "Você recusou" diria a mesma coisa duas vezes.
    let recusou = false;
    for (const f of tentativa) {
      if (f.etapa === 'camera' && f.ligada && vivo && cameraAberta(tentativa)) {
        saida.push({ estado: 'atual', texto: 'Olhando pela câmera…' });
      } else if (f.etapa === 'proibido') {
        // A lista "proibido" barrou antes do cartão: a ferramenta que volta com
        // erro logo depois é a mesma coisa (pula, como no recusado).
        saida.push({ estado: 'falhou', texto: `Proibido pela sua lista: ${f.grupo ?? 'Os seus'} (${f.o_que ?? ''})` });
        recusou = true;
      } else if (f.etapa === 'ferramenta') {
        if (recusou && f.ok === false) {
          recusou = false;
          continue;
        }
        const texto = textoFerramenta(f);
        const titulo = f.alvo || undefined;
        // Em segundo plano, a "saída" é só o aviso de que começou.
        const doTerminal = f.saida?.trim() && !f.fundo ? f.saida : undefined;
        saida.push(
          f.ok === false
            ? { estado: 'falhou', texto: `${texto}: não deu`, titulo, saida: doTerminal }
            : { estado: 'feita', texto, titulo, saida: doTerminal },
        );
      } else if (f.etapa === 'encurtado') {
        const texto = f.conversa ? SEM_O_COMECO : LI_PARTE;
        if (!saida.some((p) => p.texto === texto)) saida.push({ estado: 'feita', texto });
      } else if (f.etapa === 'correcao') {
        saida.push({ estado: 'falhou', texto: 'Eu disse que guardei, mas não tinha guardado: corrigi' });
      } else if (f.etapa === 'aprovacao_resposta') {
        const resumo = pedidos.get(f.id)?.resumo ?? 'o pedido';
        recusou = !f.aprovado;
        saida.push(
          f.aprovado
            ? { estado: 'feita', texto: `Você aprovou: ${resumo}` }
            : { estado: 'falhou', texto: `Você recusou: ${resumo}` },
        );
      }
    }
    if (vivo && aprovacoesPendentes(tentativa).length) {
      saida.push({ estado: 'atual', texto: 'Esperando a sua aprovação…' });
      esperando = true;
    }

    const queda = tentativa.find((x) => x.etapa === 'queda');
    const palavra = primeiraPalavra(tentativa);
    if (queda) {
      saida.push({ estado: 'falhou', texto: `${maiuscula(nome)} não respondeu: ${queda.motivo ?? 'sem motivo'}` });
    } else if (palavra) {
      saida.push({ estado: 'feita', texto: `${maiuscula(nome)} pensou por ${segundos(palavra.t - e.t)}` });
    } else if (vivo && tentativa[tentativa.length - 1]?.etapa === 'esperando') {
      saida.push({ estado: 'atual', texto: `Limite por minuto: ${nome} volta em ${Math.ceil(tentativa[tentativa.length - 1]?.segundos ?? 0)} s` });
    } else if (vivo && !esperando) {
      const passou = e.recebida ? Math.max(0, Math.floor((agora - e.recebida) / 1000)) : 0;
      // Claude e Codex sobem um processo antes de pensar; até a primeira linha
      // dele, o que demora é o CLI, não o modelo — e a tela diz isso.
      const abrindo = tentativa.some((x) => x.etapa === 'processo') && !tentativa.some((x) => x.etapa === 'primeira_linha');
      saida.push({
        estado: 'atual',
        texto: abrindo ? `Abrindo ${nome}… ${passou} s` : `${maiuscula(nome)} está pensando… ${passou} s`,
      });
    }
  });

  const fim = etapas.find((e) => e.etapa === 'fim');
  if (fim?.parada) saida.push({ estado: 'falhou', texto: 'Você parou a resposta' });
  else if (fim) saida.push({ estado: 'feita', texto: fim.cortada ? 'Escrevi a resposta, cortada no meio' : 'Escrevi a resposta' });
  // Esperando o cartão, nada está sendo escrito: o passo atual é a aprovação.
  else if (vivo && aprovacoesPendentes(etapas).length) return saida;
  else if (vivo && primeiraPalavra(etapas))
    saida.push({ estado: 'atual', texto: 'Escrevendo a resposta…' });
  else if (vivo) saida.push({ estado: 'futura', texto: 'Escrever a resposta' });
  return saida;
}

/** A câmera está aberta agora: a última etapa `camera` diz ligada
 *  (backend/solis/olhos.py marca ao abrir e ao fechar, mesmo na falha). */
export function cameraAberta(etapas: Etapa[]): boolean {
  for (let i = etapas.length - 1; i >= 0; i--) if (etapas[i].etapa === 'camera') return !!etapas[i].ligada;
  return false;
}

/** Tempo da resposta inteira, do pedido ao fim do texto. */
export function duracao(etapas: Etapa[]): number {
  const fim = etapas.find((e) => e.etapa === 'fim');
  return fim ? fim.t : Math.max(0, ...etapas.map((e) => e.t));
}

/** O que aconteceu depois da resposta e merece aparecer embaixo dela. */
export function depois(etapas: Etapa[]): string[] {
  const avisos: string[] = [];
  for (const texto of etapas.find((e) => e.etapa === 'aprendizado')?.textos ?? []) {
    // "Quer uma GPU com 16 GB ou mais." vira "quer uma GPU com 16 GB ou mais",
    // como na referência — sem quebrar sigla ("GPU nova" fica em caixa alta).
    const corpo = texto.trim().replace(/\.$/, '');
    const minuscula = /^[A-ZÀ-Ú][a-zà-ú]/.test(corpo) ? corpo.charAt(0).toLowerCase() + corpo.slice(1) : corpo;
    avisos.push(`Memória guardada: ${minuscula}`);
  }
  for (const texto of etapas.find((e) => e.etapa === 'jeito')?.textos ?? []) {
    avisos.push(`Vou responder assim: ${texto.charAt(0).toLowerCase()}${texto.slice(1).replace(/\.$/, '')}`);
  }
  // O caderno do projeto (caderno.py): o que ela mudou da parte de outra IA.
  for (const f of etapas.find((e) => e.etapa === 'caderno')?.fora ?? []) avisos.push(`Mudou fora da parte dela: ${f.caminho}, que é de ${f.dono}`);
  // O chip da tarefa segue o desenho do de memória (referência 18); aprovado
  // pelo Matheus em 09/11/2026. "Tarefa anotada: pagar a conta de luz · dia 15".
  for (const t of etapas.find((e) => e.etapa === 'aprendizado')?.tarefas ?? []) {
    const corpo = t.texto.trim().replace(/\.$/, '');
    const minuscula = /^[A-ZÀ-Ú][a-zà-ú]/.test(corpo) ? corpo.charAt(0).toLowerCase() + corpo.slice(1) : corpo;
    avisos.push(`Tarefa anotada: ${minuscula}${t.prazo ? ` · ${rotuloPrazo(t.prazo, t.hora)}` : ''}`);
  }
  // O do compromisso, no mesmo desenho; aprovado em 09/11/2026. "Na agenda: consulta com o
  // dentista · quinta, 15h".
  for (const c of etapas.find((e) => e.etapa === 'aprendizado')?.compromissos ?? []) {
    const corpo = c.titulo.trim().replace(/\.$/, '');
    const minuscula = /^[A-ZÀ-Ú][a-zà-ú]/.test(corpo) ? corpo.charAt(0).toLowerCase() + corpo.slice(1) : corpo;
    // "Na agenda: treino · toda terça, a partir de amanhã, 19h".
    avisos.push(`Na agenda: ${minuscula} · ${c.repete ? `${c.repete}, a partir de ` : ''}${rotuloPrazo(c.dia, c.hora)}`);
  }
  // PROVISÓRIO: a referência só mostra o chip de memória. O de resumo segue o
  // mesmo desenho e precisa do aval do Matheus.
  if (etapas.find((e) => e.etapa === 'resumo')?.resumiu) avisos.push('Conversa resumida: o começo virou resumo');
  return avisos;
}
