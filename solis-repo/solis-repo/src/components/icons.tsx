/** Ícones da interface.
 *
 *  Grid 24×24, traço 2, cap e join redondos — a especificação de `icon` em
 *  docs/solis-tokens.json. Cada glifo foi desenhado contra a ampliação do
 *  correspondente em referencias/telas/tema-dark.png (Regra 1: nada de
 *  memória), e a comparação lado a lado está em
 *  design/icones-validacao.png.
 *
 *  `configuracoes` não é desenhado à mão: a roseta de 8 lóbulos é calculada
 *  (raios 9,5/7,6 interpolados por Catmull-Rom) porque acertar 16 pontos de
 *  controle no olho não dá o mesmo resultado. Ver design/gerar-engrenagem.py.
 *
 *  A cor NUNCA é fixada aqui — `stroke="currentColor"` faz o ícone herdar a
 *  cor do contexto, que é o que permite o mesmo componente servir os 3 temas
 *  e o estado ativo (acento) sem variante. */

import type { SVGProps } from 'react';

const CAMINHOS = {
  // Redesenhado contra o mapa de pixels da referência a 19px: corpo de 19x16
  // (não 19x13 como estava), rabo de 3px de base descendo 4 abaixo do corpo e
  // deslocado 2px à esquerda do centro. IoU contra a referência, no app: 0,27 -> 0,64.
  'conversa':
    'M4 1H20A2.4 2.4 0 0 1 22.4 3.4V16.8A2.4 2.4 0 0 1 20 19.2H10.7L8.2 23 7.8 19.2H4A2.4 2.4 0 0 1 1.6 16.8V3.4A2.4 2.4 0 0 1 4 1Z M6.6 8.4H16.2 M9 11.6H12.6',
  'memoria':
    'M12 11.2a3.6 3.6 0 1 0 0-7.2 3.6 3.6 0 0 0 0 7.2z M4.8 20.4a7.2 7.2 0 0 1 14.4 0z',
  'modelos':
    'M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z M3.3 7 12 12l8.7-5 M12 22V12',
  'ferramentas':
    'M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z',
  'tarefas':
    'M6 3h12a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z M7.8 12.2l2.9 2.9 5.5-5.9',
  'agenda':
    'M4.5 5.6h15a1.5 1.5 0 0 1 1.5 1.5v12.4a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 19.5V7.1a1.5 1.5 0 0 1 1.5-1.5z M8.2 2.7v5 M15.8 2.7v5 M3 10.6h18',
  // Desenho próprio (02/12/2026), PROVISÓRIO: a carteira das Finanças, no traço 2
  // da grade 24 das outras (o corpo de 18 x 16 do 'tarefas', a aba do cartão à direita).
  'financas':
    'M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1 M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4',
  // Desenho próprio (28/12/2026), PROVISÓRIO: o halter do Treino, no traço 2 da grade 24.
  'treino':
    'M8.2 12h7.6 M6.6 6.4a1.6 1.6 0 0 1 1.6 1.6v8a1.6 1.6 0 0 1-3.2 0V8a1.6 1.6 0 0 1 1.6-1.6z M17.4 6.4A1.6 1.6 0 0 1 19 8v8a1.6 1.6 0 0 1-3.2 0V8a1.6 1.6 0 0 1 1.6-1.6z M2.2 10v4 M21.8 10v4',
  // Desenho próprio (28/12/2026), PROVISÓRIO: duas pessoas, a equipe, no traço 2
  // da grade 24 das outras.
  'agentes':
    'M9 11.2a3.7 3.7 0 1 0 0-7.4 3.7 3.7 0 0 0 0 7.4z M2.5 20.2v-1.4a4.6 4.6 0 0 1 4.6-4.6h3.8a4.6 4.6 0 0 1 4.6 4.6v1.4 M16 4.1a3.7 3.7 0 0 1 0 6.8 M18.2 14.5a4.6 4.6 0 0 1 3.3 4.4v1.3',
  // Desenho próprio (01/01/2027), PROVISÓRIO: a pasta dos Projetos, no traço 2 da grade 24.
  'projetos':
    'M4.4 4.2h4.5a1.4 1.4 0 0 1 1.1.5l1.7 2.1h7.9A1.4 1.4 0 0 1 21 8.2v10.4a1.4 1.4 0 0 1-1.4 1.4H4.4A1.4 1.4 0 0 1 3 18.6V5.6a1.4 1.4 0 0 1 1.4-1.4z M3 11h18',
  'conhecimento':
    'M11.3 6.6a3.4 3.4 0 0 0-3.4-2.4H4.4a1.4 1.4 0 0 0-1.4 1.4v12.1a1.4 1.4 0 0 0 1.4 1.4h6.9z M12.7 6.6a3.4 3.4 0 0 1 3.4-2.4h3.5A1.4 1.4 0 0 1 21 5.6v12.1a1.4 1.4 0 0 1-1.4 1.4h-6.9z',
  'configuracoes':
    'M12.00 2.50C10.49 2.50 10.84 4.26 9.09 4.98C7.35 5.70 6.35 4.21 5.28 5.28C4.21 6.35 5.70 7.35 4.98 9.09C4.26 10.84 2.50 10.49 2.50 12.00C2.50 13.51 4.26 13.16 4.98 14.91C5.70 16.65 4.21 17.65 5.28 18.72C6.35 19.79 7.35 18.30 9.09 19.02C10.84 19.74 10.49 21.50 12.00 21.50C13.51 21.50 13.16 19.74 14.91 19.02C16.65 18.30 17.65 19.79 18.72 18.72C19.79 17.65 18.30 16.65 19.02 14.91C19.74 13.16 21.50 13.51 21.50 12.00C21.50 10.49 19.74 10.84 19.02 9.09C18.30 7.35 19.79 6.35 18.72 5.28C17.65 4.21 16.65 5.70 14.91 4.98C13.16 4.26 13.51 2.50 12.00 2.50Z M12 14.8a2.8 2.8 0 1 0 0-5.6 2.8 2.8 0 0 0 0 5.6z',
  'nova-tarefa':
    'M6 3h12a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z M7.8 12.2l2.9 2.9 5.5-5.9',
  'buscar':
    'M10.8 18.6a7.8 7.8 0 1 0 0-15.6 7.8 7.8 0 0 0 0 15.6z M21 21l-4.7-4.7',
  'resumir':
    'M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5 M8.6 13h6.8 M8.6 16.6h4.6',
  'analisar':
    'M3.5 18.5 9 13l3.5 3.5L21 8 M16 8h5v5',
  'microfone':
    'M12 15.2a3.2 3.2 0 0 0 3.2-3.2V6.2a3.2 3.2 0 0 0-6.4 0V12a3.2 3.2 0 0 0 3.2 3.2z M19 11.4V12a7 7 0 0 1-14 0v-.6 M12 19v3',
  'enviar':
    'M21.5 2.5 11 13 M21.5 2.5 14.8 21.5l-3.8-8.5-8.5-3.8z',
  // Desenho próprio (o modo Conversa, 17/11/2026), com o Claude como base: as
  // ondas de som do botão de voz dele, no grid 24 e no traço 2 dos outros.
  'ondas':
    'M4 10v4 M8 7v10 M12 4v16 M16 7v10 M20 10v4',
  // O voto na resposta (17/11/2026), com o Claude como base: o polegar dele,
  // no traço 2 e no grid 24 (o desenho do Lucide, ISC).
  'polegar':
    'M7 10v12 M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z',
  'polegar-baixo':
    'M17 14V2 M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z',
  // Adicionados na rodada que fechou as telas restantes. Mesmo grid 24x24 e
  // mesmo traço 2 dos anteriores, desenhados contra a ampliação de cada glifo
  // nas referências 13- a 18-.
  // Desenho próprio (o Solis falando): o quadrado do parar, no traço 2 do grid.
  'parar':
    'M8.4 6h7.2A2.4 2.4 0 0 1 18 8.4v7.2a2.4 2.4 0 0 1-2.4 2.4H8.4A2.4 2.4 0 0 1 6 15.6V8.4A2.4 2.4 0 0 1 8.4 6z',
  // Desenho próprio (copiar e refazer a resposta, 11/11/2026), no traço 2 e
  // no grid dos outros: as duas folhas do copiar, a seta que volta do refazer.
  'copiar':
    'M10 8h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H10a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2z M4 16a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2',
  'refazer':
    'M3 12a9 9 0 1 0 2.64-6.36L3 8.3 M3 3v5.3h5.3',
  // Desenho próprio (voltar atrás, 12/11/2026), no traço 2 e no grid: a seta
  // que volta e faz a curva — o desfazer de sempre.
  'desfazer':
    'M9 14 4 9l5-5 M4 9h10.5a5.5 5.5 0 0 1 0 11H11',
  // Desenho próprio (o git na barra do projeto, 12/11/2026), no traço 2 e no
  // grid: o ramo — a linha principal e o galho que sai dela.
  'ramo':
    'M6 3v12 M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M18 9a9 9 0 0 1-9 9',
  'fala':
    'M11 5 6.5 8.8H3.4A1.4 1.4 0 0 0 2 10.2v3.6a1.4 1.4 0 0 0 1.4 1.4h3.1L11 19z M15.5 9.2a4 4 0 0 1 0 5.6 M18.4 6.3a8 8 0 0 1 0 11.4',
  'visao':
    'M3.4 4.5h17.2a1.4 1.4 0 0 1 1.4 1.4v9.8a1.4 1.4 0 0 1-1.4 1.4H3.4A1.4 1.4 0 0 1 2 15.7V5.9a1.4 1.4 0 0 1 1.4-1.4z M8.5 21h7 M12 17.1V21',
  'web':
    'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M2.5 9h19 M2.5 15h19 M12 2a15 15 0 0 1 0 20 M12 2a15 15 0 0 0 0 20',
  'arquivos':
    'M3 6.4a1.6 1.6 0 0 1 1.6-1.6h4.3l2.2 2.6h8.3A1.6 1.6 0 0 1 21 9v9.4a1.6 1.6 0 0 1-1.6 1.6H4.6A1.6 1.6 0 0 1 3 18.4z',
  'terminal':
    'M3.6 4h16.8A1.6 1.6 0 0 1 22 5.6v12.8a1.6 1.6 0 0 1-1.6 1.6H3.6A1.6 1.6 0 0 1 2 18.4V5.6A1.6 1.6 0 0 1 3.6 4z M6.4 9.2l3 2.8-3 2.8 M12.4 15.4h5.2',
  'documento':
    'M6 2.6h7.2L19 8.4v13a1.4 1.4 0 0 1-1.4 1.4H6a1.4 1.4 0 0 1-1.4-1.4V4a1.4 1.4 0 0 1 1.4-1.4z M13.2 2.6v5.8H19',
  'nota':
    'M5 3.4h14A1.6 1.6 0 0 1 20.6 5v14A1.6 1.6 0 0 1 19 20.6H5A1.6 1.6 0 0 1 3.4 19V5A1.6 1.6 0 0 1 5 3.4z M7.4 9h9.2 M7.4 12.6h9.2 M7.4 16.2h5.4',
  'mais':
    'M5.6 13.4a1.4 1.4 0 1 0 0-2.8 1.4 1.4 0 0 0 0 2.8z M12 13.4a1.4 1.4 0 1 0 0-2.8 1.4 1.4 0 0 0 0 2.8z M18.4 13.4a1.4 1.4 0 1 0 0-2.8 1.4 1.4 0 0 0 0 2.8z',
  'anterior':
    'M19 12H5 M11.4 5.4 4.8 12l6.6 6.6',
  'proximo':
    'M5 12h14 M12.6 5.4 19.2 12l-6.6 6.6',
  'sino':
    'M18.4 9.6a6.4 6.4 0 1 0-12.8 0c0 5.6-2.2 7.2-2.2 7.2h17.2s-2.2-1.6-2.2-7.2z M13.8 20.4a2 2 0 0 1-3.6 0',
  'perfil':
    'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M12 12.4a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z M5.8 19.4a6.6 6.6 0 0 1 12.4 0',
  'chevron':
    'M6 9l6 6 6-6',
  // Check das etapas, contra o mapa de pixels de 20-conversa-etapas.png: tinta
  // de 22x15px, braço curto descendo de (382,624) ao vértice (388,630) e o
  // longo subindo até (402,617). O traço vai quase de borda a borda do grid.
  'feito':
    'M2 12.7l6.2 6.4L22.9 4.7',
  // Lápis do "Nova conversa", contra o mapa de pixels de 19-conversa-lista.png:
  // tinta de 25x25px, corpo na diagonal com a ponta embaixo à esquerda
  // (343,95), a tampa arredondada em cima à direita e o anel da ponteira
  // cruzando o corpo logo abaixo dela.
  // PROVISÓRIOS, sem referência: os dois da lista de conversas no padrão do
  // Claude (layout.recentes). O + da "Nova conversa" e o painel lateral que,
  // no modo barra de ícones, abre a lista.
  'adicionar':
    'M12 6v12 M6 12h12',
  // Lápis, contra o mapa de pixels de 19-conversa-lista.png: tinta de 25x25px,
  // corpo na diagonal com a ponta embaixo à esquerda, a tampa arredondada em
  // cima à direita e o anel da ponteira cruzando o corpo. Hoje: o Corrigir da
  // Memória.
  'lapis':
    'M2.4 16.3L15.9 2.5A3.6 3.6 0 0 1 22.3 5.6L9.1 18.2 7.2 21.6 1.5 22.8Z M14.7 4l5.1 4.6',
  // Desenho próprio (Memória: esquecer e marcar o que é privado), no traço e
  // no grid dos outros.
  'lixeira':
    'M4 7h16 M10 11v6 M14 11v6 M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12 M9 7V4.5A1.5 1.5 0 0 1 10.5 3h3A1.5 1.5 0 0 1 15 4.5V7',
  'cadeado':
    'M6.5 10.5h11a1.5 1.5 0 0 1 1.5 1.5v7.5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 19.5V12a1.5 1.5 0 0 1 1.5-1.5z M8 10.5V7.5a4 4 0 0 1 8 0v3',
  // Desenho próprio (01/01/2027): o celular do cartão do Telegram, no traço e no grid dos outros.
  'celular':
    'M8 2.5h8a1.5 1.5 0 0 1 1.5 1.5v16a1.5 1.5 0 0 1-1.5 1.5H8A1.5 1.5 0 0 1 6.5 20V4A1.5 1.5 0 0 1 8 2.5z M10.8 18.2h2.4',
  // O da ligação: o desenho do Lucide (ISC), como os de cima.
  'telefone':
    'M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z',
  'painel':
    'M4.5 3.5h15a1.5 1.5 0 0 1 1.5 1.5v14a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 19V5a1.5 1.5 0 0 1 1.5-1.5z M9.5 3.5v17',
  // A legenda ao vivo (02/12/2026): o "CC" das legendas, no traço e no grid dos
  // outros — a moldura do 'painel' e dois arcos de raio 2,4.
  'legenda':
    'M4.5 5h15A1.5 1.5 0 0 1 21 6.5v11a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5v-11A1.5 1.5 0 0 1 4.5 5z M11 10.2A2.4 2.4 0 1 0 11 13.8 M17 10.2A2.4 2.4 0 1 0 17 13.8',
  // A pena do estilo de resposta (o "feather" do Lucide, o traço dos outros).
  'estilo':
    'M20.24 12.24a6 6 0 0 0-8.49-8.49L5 10.5V19h8.5z M16 8 2 22 M17.5 15H9',
} as const;

export type NomeIcone = keyof typeof CAMINHOS;

type Props = Omit<SVGProps<SVGSVGElement>, 'name'> & {
  nome: NomeIcone;
  /** Número em px ou qualquer comprimento CSS — quem chama passa a custom
   *  property do contexto (ex.: 'var(--sidebar-icon)') pra que o tamanho venha
   *  do token e não de um default escondido aqui dentro. */
  tamanho?: number | string;
  /** Traço em px de tela, constante em qualquer tamanho. Sem isto o traço 2
   *  escala com a caixa — certo a 18–24px, grosso demais num ícone de 92px. */
  tracoFixo?: string;
};

export function Icone({ nome, tamanho = 'var(--icon-xs)', tracoFixo, style, ...resto }: Props) {
  // O tamanho vai por `style`, nunca pelos atributos width/height: atributo de
  // SVG é XML e não aceita var() — passar a custom property por ali faz o
  // navegador descartar o valor e o ícone estoura pra 100% do contêiner.
  return (
    <svg
      style={{ width: tamanho, height: tamanho, ...style }}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...resto}
    >
      {/* vector-effect não é herdado: tem que estar no path, não no svg. */}
      <path
        d={CAMINHOS[nome]}
        vectorEffect={tracoFixo ? 'non-scaling-stroke' : undefined}
        style={tracoFixo ? { strokeWidth: tracoFixo } : undefined}
      />
    </svg>
  );
}
