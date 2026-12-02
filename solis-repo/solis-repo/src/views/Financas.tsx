import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';
import { Botao } from '../components/Controles';
import { Icone } from '../components/icons';
import { EstadoVazio } from '../components/Tela';
import { BotaoBorda, GrupoColuna, SecaoColuna, TelaColuna } from '../components/TelaNova';
import { diaPorExtenso, mesPorExtenso, nomeDoMes, somarDias, somarMeses } from '../datas';
import {
  apagarLancamento,
  lancar,
  lerFinancas,
  mudarLancamento,
  type CamposLancamento,
  type Lancamento,
  type MesFinancas,
  type Resultado,
} from '../servidor';

/** Finanças — o mês do Assessor (02/12/2026).
 *
 *  Os lançamentos chegam pela voz e pela conversa ("gastei 50 no mercado", 20 de
 *  20 certos na medição de 22/11); aqui ele vê o mês, lança pela mesma frase,
 *  corrige o que saiu errado (a categoria, o valor, o dia) e apaga.
 *
 *  PROVISÓRIO — desenho próprio, na moldura do visual novo (layout.financas), sem
 *  prints pra aprovação (decisão do Matheus, 29/11):
 *  - os três totais são números, não gráfico (poucos números de destaque são uma
 *    fileira de números); embaixo, o mês anterior no mesmo período;
 *  - as categorias em barras horizontais da maior pra menor, um matiz só (o
 *    --accent); escolher uma acende só ela e filtra a lista;
 *  - a lista por dia, do mais novo pro mais velho, no padrão das Tarefas
 *    (editar e apagar no hover, apagar com Desfazer). */

const DESFAZER_MS = 6000;

const REAIS = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

/** "R$ 1.234,50"; com `sinal`, "+R$ 2.000,00". Negativo com o − tipográfico. */
function reais(centavos: number, sinal = false): string {
  const v = REAIS.format(Math.abs(centavos) / 100);
  if (centavos < 0) return `−${v}`;
  return sinal && centavos > 0 ? `+${v}` : v;
}

/** 1290 → "12,90": o valor no campo da edição, como ele escreveria. */
const emTexto = (centavos: number) => (centavos / 100).toFixed(2).replace('.', ',');

const maiuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** As barras das categorias que não estão escolhidas, quando uma está: um cinza
 *  entre o texto secundário e o fundo. PROVISÓRIO: o --vn-inativo (70% do texto)
 *  pesa demais pra quem fica de contexto. */
const BARRA_APAGADA = 'color-mix(in srgb, var(--text-secondary) 45%, var(--canvas))';

const CAMPO =
  'bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';

const CAIXA: CSSProperties = {
  height: 'var(--mac-botao-h)',
  borderRadius: 'var(--mac-campo-raio)',
  padding: '0 var(--mac-campo-px)',
  fontSize: 'var(--mac-botao-texto)',
};

/** O campo principal da edição, com o texto na mesma coluna do texto das linhas. */
const CAMPO_GRANDE: CSSProperties = {
  maxWidth: 'var(--mem-texto-max)',
  fontSize: 'var(--mem-item-texto)',
  lineHeight: 'var(--mem-item-lh)',
  borderRadius: 'var(--mac-campo-raio)',
  padding: 'var(--mac-campo-py) var(--mac-campo-px)',
  marginLeft: 'calc(var(--mac-campo-px) * -1 - 1px)',
  marginTop: 'calc(var(--mac-campo-py) * -1 - 1px)',
};

const ERROS: Record<string, string> = {
  valor_invalido: 'Não entendi o valor: escreva como 50, 12,90 ou 2 mil.',
  descricao_vazia: 'Escreva o que foi.',
  dia_invalido: 'Essa data não existe.',
  categoria_invalida: 'Escolha uma categoria da lista.',
};
const SEM_SERVIDOR = 'Não consegui salvar. O servidor do Solis está ligado?';

function somar(ls: Lancamento[]) {
  let gastos = 0;
  let entradas = 0;
  const porCategoria = new Map<string, number>();
  for (const l of ls) {
    if (l.tipo === 'entrada') entradas += l.centavos;
    else {
      gastos += l.centavos;
      porCategoria.set(l.categoria, (porCategoria.get(l.categoria) ?? 0) + l.centavos);
    }
  }
  const categorias = [...porCategoria].sort((a, b) => b[1] - a[1]);
  return { gastos, entradas, saldo: entradas - gastos, categorias };
}

/** O mês anterior no mesmo período: no mês de hoje, até o mesmo dia (o servidor
 *  já cortou); num mês passado, inteiro. Null se lá não houve lançamento. */
function comparacao(d: MesFinancas, gastos: number): string | null {
  const a = d.anterior;
  if (!a.lancamentos) return null;
  const dif = gastos - a.gastos;
  const quanto = dif === 0 ? 'o mesmo' : `${reais(Math.abs(dif))} a ${dif > 0 ? 'mais' : 'menos'}`;
  const corrente = d.hoje >= d.de && d.hoje <= d.ate;
  return corrente
    ? `Em ${nomeDoMes(a.de)}, até o dia ${Number(a.ate.slice(8))}, os gastos eram ${reais(a.gastos)}: agora, ${quanto}.`
    : `Em ${nomeDoMes(a.de)}, os gastos foram ${reais(a.gastos)}: neste mês, ${quanto}.`;
}

function rotuloDia(dia: string, hoje: string): string {
  if (dia === hoje) return 'Hoje';
  if (dia === somarDias(hoje, -1)) return 'Ontem';
  return diaPorExtenso(dia);
}

function Total({ rotulo, valor }: { rotulo: string; valor: string }) {
  return (
    <div className="min-w-0">
      <p className="text-text-secondary" style={{ fontSize: 'var(--fin-total-rotulo)' }}>
        {rotulo}
      </p>
      {/* Número grande sozinho: algarismos proporcionais (o tabular espaça demais). */}
      <p
        className="text-text-primary font-semibold whitespace-nowrap"
        style={{ fontSize: 'var(--fin-total-valor)', lineHeight: 1.15, marginTop: 'var(--fin-total-gap)' }}
      >
        {valor}
      </p>
    </div>
  );
}

/** Uma categoria: o nome, a barra (da mesma base, pela maior) e o valor com a
 *  fatia dos gastos. A linha inteira é o botão que filtra a lista. */
function LinhaCategoria({
  nome,
  valor,
  maior,
  total,
  escolhida,
  outraEscolhida,
  aoEscolher,
}: {
  nome: string;
  valor: number;
  maior: number;
  total: number;
  escolhida: boolean;
  outraEscolhida: boolean;
  aoEscolher: () => void;
}) {
  const fatia = (valor / total) * 100;
  const fatiaTexto = fatia > 0 && fatia < 0.5 ? '<1%' : `${Math.round(fatia)}%`;
  return (
    <li>
      <button
        type="button"
        onClick={aoEscolher}
        aria-pressed={escolhida}
        aria-label={`${maiuscula(nome)}: ${reais(valor)}, ${fatiaTexto} dos gastos`}
        title={escolhida ? 'Mostrar todos os lançamentos' : `Ver só ${nome}`}
        className="flex items-center text-left outline-none hover:bg-[var(--mem-hover)] focus-visible:bg-[var(--mem-hover)]"
        style={{
          height: 'var(--fin-cat-h)',
          width: 'calc(100% + var(--vn-tela-sangria) * 2)',
          marginInline: 'calc(var(--vn-tela-sangria) * -1)',
          paddingInline: 'var(--vn-tela-sangria)',
          borderRadius: 'var(--vn-tela-linha-raio)',
          gap: 16,
        }}
      >
        <span
          className="shrink-0 truncate text-text-primary w-28 sm:w-[var(--fin-cat-nome-l)]"
          style={{ fontSize: 'var(--mem-data)' }}
        >
          {maiuscula(nome)}
        </span>
        <span className="flex-1 min-w-0" aria-hidden>
          {/* Reta na base, a ponta dos dados arredondada; no mínimo 2px pra não sumir. */}
          <span
            className="block"
            style={{
              height: 'var(--fin-barra-h)',
              width: `max(2px, ${(valor / maior) * 100}%)`,
              background: outraEscolhida ? BARRA_APAGADA : 'var(--accent)',
              borderRadius: '0 var(--fin-barra-raio) var(--fin-barra-raio) 0',
            }}
          />
        </span>
        <span
          className="shrink-0 text-right text-text-primary whitespace-nowrap"
          style={{ width: 'var(--fin-cat-valor-l)', fontSize: 'var(--mem-data)', fontVariantNumeric: 'tabular-nums' }}
        >
          {reais(valor)}
        </span>
        <span
          className="shrink-0 text-right text-text-secondary hidden sm:block"
          style={{ width: 'var(--fin-cat-fatia-l)', fontSize: 'var(--mem-origem)', fontVariantNumeric: 'tabular-nums' }}
        >
          {fatiaTexto}
        </span>
      </button>
    </li>
  );
}

/** O lançamento novo: a frase como ele falaria. O servidor lê com o mesmo leitor
 *  da voz (financas.interpretar, sem IA). Enter lança, Esc desiste. */
function Novo({ aoLancar, aoCancelar }: { aoLancar: (l: Lancamento) => void; aoCancelar: () => void }) {
  const [frase, definirFrase] = useState('');
  const [salvando, definirSalvando] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);
  const campo = useRef<HTMLInputElement>(null);
  useEffect(() => campo.current?.focus(), []);

  const salvar = async () => {
    if (!frase.trim() || salvando) return;
    definirSalvando(true);
    const r = await lancar(frase.trim());
    definirSalvando(false);
    if (r === 'sem-valor') definirErro('Não achei o valor. Escreva com ele: "gastei 50 no mercado".');
    else if (r === null) definirErro(SEM_SERVIDOR);
    else aoLancar(r);
  };
  const teclas = (e: KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      salvar();
    } else if (e.key === 'Escape') aoCancelar();
  };

  return (
    <div className="vn-linha vn-linha-fixa">
      <div className="vn-linha-corpo">
        <input
          ref={campo}
          value={frase}
          onChange={(e) => {
            definirFrase(e.target.value);
            definirErro(null);
          }}
          onKeyDown={teclas}
          placeholder='Como você falaria: "gastei 50 no mercado no pix"'
          aria-label="Novo lançamento"
          className={`block w-full placeholder:text-text-placeholder ${CAMPO}`}
          style={CAMPO_GRANDE}
        />
        <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
          <Botao tipo="destaque" onClick={salvar} disabled={salvando || !frase.trim()}>
            {salvando ? 'Lançando…' : 'Lançar'}
          </Botao>
          <Botao onClick={aoCancelar}>Cancelar</Botao>
          {erro && (
            <span className="text-[var(--erro)]" style={{ fontSize: 'var(--mem-origem)' }}>
              {erro}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

/** A correção de um lançamento: o que foi, o valor, a categoria (que diz se é
 *  gasto ou entrada) e o dia. Só o que mudou vai pro servidor. */
function Editor({
  l,
  categorias,
  aoSalvar,
  aoCancelar,
}: {
  l: Lancamento;
  categorias: MesFinancas['categorias'];
  aoSalvar: (campos: CamposLancamento) => Promise<string | null>;
  aoCancelar: () => void;
}) {
  const [descricao, definirDescricao] = useState(l.descricao);
  const [valor, definirValor] = useState(emTexto(l.centavos));
  const [categoria, definirCategoria] = useState(l.categoria);
  const [dia, definirDia] = useState(l.dia);
  const [salvando, definirSalvando] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);
  const campo = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const el = campo.current;
    if (el) {
      el.focus();
      el.setSelectionRange(el.value.length, el.value.length);
    }
  }, []);

  const salvar = async () => {
    if (salvando) return;
    const campos: CamposLancamento = {};
    if (descricao.trim() !== l.descricao) campos.descricao = descricao;
    if (valor.trim() !== emTexto(l.centavos)) campos.valor = valor;
    if (categoria !== l.categoria) campos.categoria = categoria;
    if (dia !== l.dia) campos.dia = dia;
    if (!Object.keys(campos).length) return aoCancelar();
    definirSalvando(true);
    const falha = await aoSalvar(campos);
    definirSalvando(false);
    definirErro(falha);
  };
  const teclas = (e: KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      salvar();
    } else if (e.key === 'Escape') aoCancelar();
  };

  return (
    <div className="flex-1 min-w-0">
      <input
        ref={campo}
        value={descricao}
        onChange={(e) => definirDescricao(e.target.value)}
        onKeyDown={teclas}
        placeholder="O que foi?"
        aria-label="Descrição"
        className={`block w-full placeholder:text-text-placeholder ${CAMPO}`}
        style={CAMPO_GRANDE}
      />
      <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        <input
          value={valor}
          onChange={(e) => definirValor(e.target.value)}
          onKeyDown={teclas}
          inputMode="decimal"
          placeholder="0,00"
          aria-label="Valor em reais"
          className={`placeholder:text-text-placeholder ${CAMPO}`}
          style={{ ...CAIXA, width: 'var(--fin-valor-l)', fontVariantNumeric: 'tabular-nums' }}
        />
        <select
          value={categoria}
          onChange={(e) => definirCategoria(e.target.value)}
          aria-label="Categoria"
          className={`solis-data text-text-secondary bg-canvas ${CAMPO}`}
          style={{ ...CAIXA, width: 'var(--fin-categoria-l)' }}
        >
          <optgroup label="Gastos">
            {categorias.gasto.map((c) => (
              <option key={c} value={c}>
                {maiuscula(c)}
              </option>
            ))}
          </optgroup>
          <optgroup label="Entradas">
            {categorias.entrada.map((c) => (
              <option key={c} value={c}>
                {maiuscula(c)}
              </option>
            ))}
          </optgroup>
        </select>
        <input
          type="date"
          value={dia}
          onChange={(e) => definirDia(e.target.value)}
          onKeyDown={teclas}
          aria-label="Dia"
          className={`solis-data text-text-secondary ${CAMPO}`}
          style={{ ...CAIXA, width: 'var(--tf-data-l)' }}
        />
        <Botao tipo="destaque" onClick={salvar} disabled={salvando}>
          {salvando ? 'Salvando…' : 'Salvar'}
        </Botao>
        <Botao onClick={aoCancelar}>Cancelar</Botao>
        {erro && (
          <span className="text-[var(--erro)]" style={{ fontSize: 'var(--mem-origem)' }}>
            {erro}
          </span>
        )}
      </div>
    </div>
  );
}

function ItemLancamento({
  l,
  categorias,
  editando,
  aoEditar,
  aoSalvar,
  aoApagar,
  aoCancelar,
}: {
  l: Lancamento;
  categorias: MesFinancas['categorias'];
  editando: boolean;
  aoEditar: () => void;
  aoSalvar: (campos: CamposLancamento) => Promise<string | null>;
  aoApagar: () => void;
  aoCancelar: () => void;
}) {
  const nome = maiuscula(l.descricao || l.categoria);
  // A categoria só quando diz algo a mais ("Salário" de salário não repete).
  const detalhe = [
    nome.toLowerCase() !== l.categoria.toLowerCase() && maiuscula(l.categoria),
    l.forma,
    l.origem && `de: ${l.origem}`,
  ]
    .filter(Boolean)
    .join(' · ');
  // A divisória em cima, como nas Tarefas: a lista é por dia, e o rótulo do dia
  // fica logo acima da primeira.
  return (
    <li className={`vn-linha vn-linha-topo group ${editando ? 'vn-linha-fixa' : ''}`}>
      <div className="vn-linha-corpo flex items-start gap-lg">
        {editando ? (
          <Editor l={l} categorias={categorias} aoSalvar={aoSalvar} aoCancelar={aoCancelar} />
        ) : (
          <div className="flex-1 min-w-0" style={{ maxWidth: 'var(--mem-texto-max)' }}>
            <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>
              {nome}
            </p>
            {detalhe && (
              <p className="text-text-secondary" style={{ fontSize: 'var(--mem-origem)', marginTop: 'var(--mem-origem-top)' }}>
                {detalhe}
              </p>
            )}
          </div>
        )}
        {!editando && (
          <div
            className="ml-auto shrink-0 relative"
            style={{ lineHeight: 'calc(var(--mem-item-texto) * var(--mem-item-lh))' }}
          >
            {/* As ações flutuam à esquerda do valor, só no hover ou no foco, sem
                apertar o texto (como nas Tarefas). */}
            <span
              className="absolute flex opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity"
              style={{
                right: '100%',
                top: '50%',
                transform: 'translateY(-50%)',
                marginRight: 'var(--mac-data-gap)',
                borderRadius: 'var(--mac-botao-raio)',
                background: 'linear-gradient(var(--mem-hover), var(--mem-hover)), var(--canvas)',
              }}
            >
              {(
                [
                  ['lapis', 'Corrigir', aoEditar],
                  ['lixeira', 'Apagar', aoApagar],
                ] as const
              ).map(([icone, rotulo, acao]) => (
                <button
                  key={rotulo}
                  type="button"
                  onClick={acao}
                  title={rotulo}
                  aria-label={`${rotulo}: ${nome}, ${reais(l.centavos)}`}
                  className="flex items-center justify-center text-text-secondary hover:text-text-primary hover:bg-[var(--mem-hover-forte)]"
                  style={{ width: 'var(--mac-alvo)', height: 'var(--mac-alvo)', borderRadius: 'var(--mac-botao-raio)' }}
                >
                  <Icone nome={icone} tamanho="var(--mac-icone)" />
                </button>
              ))}
            </span>
            <span
              className="whitespace-nowrap text-text-primary"
              style={{ fontSize: 'var(--mem-data)', fontVariantNumeric: 'tabular-nums' }}
            >
              {reais(l.tipo === 'gasto' ? -l.centavos : l.centavos, true)}
            </span>
          </div>
        )}
      </div>
    </li>
  );
}

export function Financas() {
  /** O mês na tela (AAAA-MM); null: o de hoje, que o servidor diz qual é. */
  const [mes, definirMes] = useState<string | null>(null);
  const [resultado, definirResultado] = useState<Resultado<MesFinancas> | null>(null);
  const [carregando, definirCarregando] = useState(true);
  const [editando, definirEditando] = useState<number | 'novo' | null>(null);
  const [filtro, definirFiltro] = useState<string | null>(null);
  const [apagado, definirApagado] = useState<Lancamento | null>(null);
  const pendente = useRef<{ id: number; espera: number } | null>(null);

  useEffect(() => {
    let vivo = true;
    definirCarregando(true);
    lerFinancas(mes ?? undefined).then((r) => {
      if (!vivo) return;
      definirResultado(r);
      definirCarregando(false);
    });
    return () => {
      vivo = false;
    };
  }, [mes]);

  const trocar = (f: (ls: Lancamento[]) => Lancamento[]) =>
    definirResultado((r) => (r?.estado === 'ok' ? { ...r, dados: { ...r.dados, lancamentos: f(r.dados.lancamentos) } } : r));

  // Apagar some da tela na hora (e os totais já descontam), mas só vai pro
  // servidor quando o Desfazer sai (ou outro é apagado, ou a tela fecha).
  const confirmarApagar = () => {
    if (!pendente.current) return;
    clearTimeout(pendente.current.espera);
    const id = pendente.current.id;
    pendente.current = null;
    apagarLancamento(id);
    trocar((ls) => ls.filter((x) => x.id !== id));
  };
  useEffect(() => () => confirmarApagar(), []);

  const apagar = (l: Lancamento) => {
    confirmarApagar();
    definirEditando(null);
    definirApagado(l);
    pendente.current = {
      id: l.id,
      espera: window.setTimeout(() => {
        confirmarApagar();
        definirApagado(null);
      }, DESFAZER_MS),
    };
  };
  const desfazer = () => {
    if (pendente.current) clearTimeout(pendente.current.espera);
    pendente.current = null;
    definirApagado(null);
  };

  const irPara = (novo: string) => {
    definirEditando(null);
    definirFiltro(null);
    definirMes(novo);
  };

  const dados = resultado?.estado === 'ok' ? resultado.dados : null;
  const mesDeHoje = dados?.hoje.slice(0, 7) ?? null;

  const lancado = (l: Lancamento) => {
    definirEditando(null);
    definirFiltro(null);
    // Lançado pra outro mês ("paguei a luz dia 28/11"): a tela vai até ele.
    if (dados && l.dia.slice(0, 7) !== dados.mes) definirMes(l.dia.slice(0, 7));
    else trocar((ls) => [...ls, l]);
  };

  const salvar = async (l: Lancamento, campos: CamposLancamento): Promise<string | null> => {
    const r = await mudarLancamento(l.id, campos);
    if (r === null) return SEM_SERVIDOR;
    if ('erro' in r) return ERROS[r.erro] ?? SEM_SERVIDOR;
    definirEditando(null);
    // Mudou de mês: sai desta tela (o total do mês muda junto).
    trocar((ls) => (dados && r.dia.slice(0, 7) !== dados.mes ? ls.filter((x) => x.id !== l.id) : ls.map((x) => (x.id === l.id ? r : x))));
    return null;
  };

  const lancamentos = (dados?.lancamentos ?? []).filter((l) => l.id !== apagado?.id);
  const { gastos, entradas, saldo, categorias } = somar(lancamentos);
  const maior = categorias[0]?.[1] ?? 0;
  // Filtro de uma categoria que sumiu (o último gasto dela foi apagado): some junto.
  const filtroValido = filtro && categorias.some(([c]) => c === filtro) ? filtro : null;
  const visiveis = lancamentos.filter((l) => !filtroValido || (l.tipo === 'gasto' && l.categoria === filtroValido));
  // Por dia, do mais novo pro mais velho; no mesmo dia, o último lançado primeiro.
  const dias = [...new Set(visiveis.map((l) => l.dia))].sort().reverse();
  const doDia = (dia: string) => visiveis.filter((l) => l.dia === dia).sort((a, b) => b.id - a.id);

  const subtitulo = !dados
    ? ''
    : `${maiuscula(mesPorExtenso(dados.mes))} · ${
        lancamentos.length === 0
          ? 'nenhum lançamento'
          : `${lancamentos.length} ${lancamentos.length === 1 ? 'lançamento' : 'lançamentos'}`
      }`;
  const vazio = !!dados && lancamentos.length === 0 && editando !== 'novo';
  const linhaComparacao = dados ? comparacao(dados, gastos) : null;

  return (
    <TelaColuna
      titulo="Finanças"
      subtitulo={subtitulo}
      acao={
        <div className="flex items-center shrink-0" style={{ gap: 'var(--mac-botao-gap)' }}>
          {dados && (
            <BotaoBorda onClick={() => definirEditando('novo')} rotulo="Novo lançamento">
              <Icone nome="adicionar" tamanho={18} className="text-accent" tracoFixo="2" />
              {/* No celular a fileira não cabe: fica só o +. */}
              <span className="hidden md:inline">Novo lançamento</span>
            </BotaoBorda>
          )}
          {dados && (
            <>
              <BotaoBorda quadrado onClick={() => irPara(somarMeses(dados.mes, -1))} rotulo="Mês anterior">
                <Icone nome="anterior" tamanho={18} />
              </BotaoBorda>
              {/* Depois do mês de hoje não há o que ver: a seta fica, apagada. */}
              <BotaoBorda
                quadrado
                desligado={!!mesDeHoje && dados.mes >= mesDeHoje}
                onClick={() => irPara(somarMeses(dados.mes, 1))}
                rotulo="Próximo mês"
              >
                <Icone nome="proximo" tamanho={18} />
              </BotaoBorda>
              <BotaoBorda desligado={dados.mes === mesDeHoje} onClick={() => mesDeHoje && irPara(mesDeHoje)}>
                Este mês
              </BotaoBorda>
            </>
          )}
        </div>
      }
      sobre={
        apagado && (
          <div
            role="status"
            className="solis-aviso absolute left-1/2 -translate-x-1/2 flex items-center text-text-primary"
            style={{
              height: 'var(--mac-aviso-h)',
              padding: '0 var(--mac-aviso-px)',
              borderRadius: 'var(--mac-aviso-raio)',
              gap: 'var(--mac-aviso-px)',
              fontSize: 'var(--mac-botao-texto)',
              background: 'var(--vn-caixa-fundo)',
              border: '1px solid var(--vn-caixa-borda)',
              boxShadow: 'var(--vn-caixa-sombra)',
            }}
          >
            Lançamento apagado
            <button type="button" onClick={desfazer} className="text-accent" style={{ fontSize: 'var(--mac-botao-texto)' }}>
              Desfazer
            </button>
          </div>
        )
      }
      estado={
        resultado?.estado === 'sem-servidor' ? (
          <EstadoVazio
            icone="financas"
            titulo="Servidor do Solis desligado"
            corpo={'Sem ele, as finanças não aparecem.\nIniciar com npm run backend.'}
          />
        ) : vazio && !carregando && dados ? (
          <EstadoVazio
            icone="financas"
            titulo={`Nenhum lançamento em ${nomeDoMes(dados.de)}`}
            corpo={'Diga ao Solis o que gastou — "gastei 50 no mercado" —\nou use Novo lançamento.'}
          />
        ) : undefined
      }
    >
      {dados && (
        // Trocando de mês, o mês de antes fica na tela, apagado, até o novo chegar:
        // sem piscar o vazio nem pular o layout.
        <div style={{ opacity: carregando ? 0.5 : 1, transition: 'opacity 150ms' }}>
          {editando === 'novo' && <Novo aoLancar={lancado} aoCancelar={() => definirEditando(null)} />}

          {lancamentos.length > 0 && (
            <>
              <div
                className="grid"
                style={{
                  gridTemplateColumns: 'repeat(auto-fit, minmax(var(--fin-total-min), 1fr))',
                  columnGap: 'var(--space-lg, 24px)',
                  rowGap: 16,
                  marginTop: editando === 'novo' ? 'var(--fin-bloco-gap)' : 0,
                }}
              >
                <Total rotulo="Gastos" valor={reais(gastos)} />
                <Total rotulo="Entradas" valor={reais(entradas)} />
                <Total rotulo="Saldo" valor={reais(saldo)} />
              </div>
              {linhaComparacao && (
                <p className="text-text-secondary" style={{ fontSize: 'var(--mem-origem)', marginTop: 12 }}>
                  {linhaComparacao}
                </p>
              )}

              {categorias.length > 0 && (
                <section style={{ marginTop: 'calc(var(--fin-bloco-gap) - var(--vn-tela-secao-top))' }}>
                  <SecaoColuna>Por categoria</SecaoColuna>
                  <ul style={{ marginTop: 8 }}>
                    {categorias.map(([nome, valor]) => (
                      <LinhaCategoria
                        key={nome}
                        nome={nome}
                        valor={valor}
                        maior={maior}
                        total={gastos}
                        escolhida={filtroValido === nome}
                        outraEscolhida={!!filtroValido && filtroValido !== nome}
                        aoEscolher={() => definirFiltro(filtroValido === nome ? null : nome)}
                      />
                    ))}
                  </ul>
                </section>
              )}

              <section style={{ marginTop: 'calc(var(--fin-bloco-gap) - var(--vn-tela-secao-top))' }}>
                <div className="flex items-baseline justify-between" style={{ gap: 16 }}>
                  <SecaoColuna>{filtroValido ? maiuscula(filtroValido) : 'Lançamentos'}</SecaoColuna>
                  {filtroValido && (
                    <button
                      type="button"
                      onClick={() => definirFiltro(null)}
                      className="text-accent shrink-0"
                      style={{ fontSize: 'var(--mem-origem)' }}
                    >
                      Mostrar todos
                    </button>
                  )}
                </div>
                {dias.map((dia, i) => (
                  <section key={dia}>
                    <GrupoColuna primeiro={i === 0}>{rotuloDia(dia, dados.hoje)}</GrupoColuna>
                    <ul>
                      {doDia(dia).map((l) => (
                        <ItemLancamento
                          key={l.id}
                          l={l}
                          categorias={dados.categorias}
                          editando={editando === l.id}
                          aoEditar={() => definirEditando(l.id)}
                          aoSalvar={(c) => salvar(l, c)}
                          aoApagar={() => apagar(l)}
                          aoCancelar={() => definirEditando(null)}
                        />
                      ))}
                    </ul>
                  </section>
                ))}
              </section>
            </>
          )}
        </div>
      )}
    </TelaColuna>
  );
}
