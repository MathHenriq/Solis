import { useEffect, useState } from 'react';
import { NOMES_CEREBRO, lerConsumo, type Boletim, type Consumo, type Gasto, type LimiteCerebro } from '../servidor';
import { quando } from './CartaoAgendadas';

/** Configurações → Consumo: o que cada cérebro, função e agente gastou, e o que
 *  cada serviço disse que resta (backend/solis/consumo.py). Os números são os que
 *  o próprio serviço contou: o que ele não disse aparece como "não disse", nunca
 *  como zero. Desenho próprio: as linhas e a barra do cartão Uso. */

const FUNCOES: Record<string, string> = {
  conversa: 'Conversa escrita',
  voz: 'Conversa por voz',
  agente: 'Agentes',
  agendada: 'Tarefas agendadas',
  automacao: 'Automações',
  aprendizado: 'Aprender com o que você diz',
  resumo: 'Títulos e resumos',
  transcricao: 'Transcrever a sua voz',
  legenda: 'Legenda e tradução',
  olhos: 'Câmera e tela',
  ata: 'Atas de reunião',
  novidades: 'Novidades do Atlas',
  conselho: 'Conselho',
  arena: 'Arena',
  provas: 'Provas do Argos',
  raiox: 'Raio-X de projeto',
  entrega: 'Entregas dos projetos',
  treino: 'Estimar refeições',
  fundo: 'Outras coisas no fundo',
};

const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;

export function tokens(n: number): string {
  if (n < 1000) return `${n} tokens`;
  if (n < 1_000_000) return `${(n / 1000).toLocaleString('pt-BR', { maximumFractionDigits: n < 10_000 ? 1 : 0 })} mil tokens`;
  return `${(n / 1_000_000).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} mi tokens`;
}

/** "3 de 4 entregas aceitas de primeira (75%) · 1 recusada", ou que ainda é cedo. */
export function boletim(b: Boletim): string {
  return [
    `${b.de_primeira} de ${b.total} ${b.total === 1 ? 'entrega aceita' : 'entregas aceitas'} de primeira${b.taxa === null ? ', poucas pra concluir' : ` (${b.taxa}%)`}`,
    b.recusadas > 0 && `${b.recusadas} ${b.recusadas === 1 ? 'recusada' : 'recusadas'}`,
  ].filter(Boolean).join(' · ');
}

const total = (g: Gasto) => g.entrada + g.saida;
const pedidos = (n: number) => `${n.toLocaleString('pt-BR')} ${n === 1 ? 'pedido' : 'pedidos'}`;

function Barra({ parte }: { parte: number }) {
  return (
    <div
      aria-hidden className="w-full overflow-hidden"
      style={{ height: 'var(--uso-barra-h)', borderRadius: 999, background: 'var(--divider)', marginTop: 'var(--uso-barra-top)' }}
    >
      <div style={{ height: '100%', width: `${Math.max(parte > 0 ? 1 : 0, Math.min(100, parte))}%`, borderRadius: 999, background: 'var(--accent)' }} />
    </div>
  );
}

function Linhas({ titulo, itens, nome }: { titulo: string; itens: Gasto[]; nome: (n: string) => string }) {
  if (!itens.length) return null;
  const maior = Math.max(1, ...itens.map(total));
  return (
    <>
      <h3 className="text-text-secondary" style={{ ...dica, marginTop: 'calc(2 * var(--cer-linha-pad))' }}>{titulo}</h3>
      {itens.map((g) => (
        <div key={g.nome} className="border-t border-divider" style={linha}>
          <div className="flex items-baseline justify-between" style={{ gap: 'var(--cer-controles-gap)' }}>
            <span className="text-text-primary min-w-0" style={{ fontSize: 'var(--cfg-rotulo)' }}>{nome(g.nome)}</span>
            <span className="text-text-secondary shrink-0" style={{ fontSize: 'var(--cfg-dica)' }}>
              {total(g) ? tokens(total(g)) : 'tokens não informados'}
            </span>
          </div>
          <Barra parte={(100 * total(g)) / maior} />
          <div className="text-text-secondary" style={dica}>
            {pedidos(g.pedidos)}
            {total(g) > 0 && ` · ${tokens(g.entrada)} lidos, ${tokens(g.saida)} escritos`}
            {g.sem_tokens > 0 && total(g) > 0 && ` · em ${g.sem_tokens} o serviço não disse os tokens`}
            {g.usd !== null && g.usd > 0 &&
              ` · US$ ${g.usd.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
          </div>
        </div>
      ))}
    </>
  );
}

/** "restavam 78 de 100 pedidos (volta em 4h33m)" — a janela (dia ou minuto) é do serviço. */
function Resta({ l }: { l: LimiteCerebro }) {
  const partes = (['requests', 'tokens'] as const)
    .filter((t) => l[`${t}_limit`])
    .map((t) => {
      const resta = l[`${t}_remaining`];
      const volta = l[`${t}_reset`];
      const de = `${l[`${t}_limit`]!.toLocaleString('pt-BR')} ${t === 'requests' ? 'pedidos' : 'tokens'}`;
      return `${resta == null ? `limite de ${de}` : `restavam ${resta.toLocaleString('pt-BR')} de ${de}`}${volta ? ` (volta em ${volta})` : ''}`;
    });
  if (l.dia_limit)
    partes.push(`${(l.dia_usado ?? 0).toLocaleString('pt-BR')} de ${l.dia_limit.toLocaleString('pt-BR')} tokens em 24 horas`);
  return (
    <div className="border-t border-divider" style={linha}>
      <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>
        {NOMES_CEREBRO[l.cerebro] ?? l.cerebro} <span className="text-text-secondary">{l.modelo}</span>
      </span>
      <div className="text-text-secondary" style={dica}>{partes.join(' · ')} · visto {quando(l.quando)}</div>
    </div>
  );
}

export function CartaoConsumo() {
  const [dias, definirDias] = useState(7);
  const [c, definir] = useState<Consumo | null | undefined>(undefined);
  useEffect(() => {
    let vivo = true;
    void lerConsumo(dias).then((r) => vivo && definir(r));
    return () => {
      vivo = false;
    };
  }, [dias]);
  const temClaude = c?.cerebros.some((g) => g.nome === 'claude' && g.usd);
  return (
    <section className="cfg-cartao">
      <div className="flex items-start justify-between" style={{ gap: 'var(--cer-controles-gap)' }}>
        <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Consumo</h2>
        <div className="flex shrink-0" style={{ gap: 12 }} role="group" aria-label="Período">
          {[[1, 'Hoje'], [7, '7 dias'], [30, '30 dias']].map(([n, r]) => (
            <button
              key={n} type="button" aria-pressed={dias === n} onClick={() => definirDias(n as number)}
              className={dias === n ? 'text-text-primary' : 'text-text-secondary hover:text-text-primary'}
              style={{ fontSize: 'var(--cfg-dica)' }}
            >
              {r}
            </button>
          ))}
        </div>
      </div>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        Quanto cada cérebro leu e escreveu, e em quê, contado pelo próprio serviço.
        {temClaude && ' O valor do Claude é quanto custaria pela API: na sua assinatura ele não é cobrado.'}
      </p>
      {c === null && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Não consegui ler o consumo: o servidor do Solis não respondeu.</p>}
      {c && !c.cerebros.length && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Nada gasto neste período.</p>}
      {c && (
        <>
          <Linhas titulo="Por cérebro" itens={c.cerebros} nome={(n) => NOMES_CEREBRO[n] ?? n} />
          <Linhas titulo="Por função" itens={c.funcoes} nome={(n) => FUNCOES[n] ?? n} />
          <Linhas titulo="Por agente" itens={c.agentes} nome={(n) => n} />
          {(c.limites.length > 0 || c.codex) && (
            <h3 className="text-text-secondary" style={{ ...dica, marginTop: 'calc(2 * var(--cer-linha-pad))' }}>O que resta, no último pedido</h3>
          )}
          {c.codex?.cotas.map((q) => (
            <div key={q.tipo} className="border-t border-divider" style={linha}>
              <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>Codex <span className="text-text-secondary">{q.rotulo}</span></span>
              <div className="text-text-secondary" style={dica}>{q.usado}% usado{q.volta ? ` · volta ${quando(q.volta)}` : ''}</div>
            </div>
          ))}
          {c.limites.map((l) => <Resta key={`${l.cerebro}/${l.modelo}`} l={l} />)}
        </>
      )}
    </section>
  );
}
