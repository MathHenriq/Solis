import { useEffect, useState, type CSSProperties } from 'react';
import { listarCerebros, modelosDoCerebro, type Cerebro, type ModelosDoCerebro, type PrecoDoModelo } from '../servidor';

/** Quem pensa numa tarefa: o cérebro e, dentro dele, o modelo (31/12/2026, pedido do
 *  Matheus: numa tarefa simples ele escolhe um simples). Sem escolha, o Solis decide.
 *
 *  PROVISÓRIO — desenho próprio, na moldura do visual novo: os mesmos campos da tarefa
 *  agendada (--mac-*, --agd-freq-l), e embaixo uma linha que diz o que a escolha muda. */

const dolar = (v: number) =>
  `US$ ${v.toLocaleString('pt-BR', { minimumFractionDigits: v < 10 ? 2 : 0, maximumFractionDigits: v < 0.1 ? 3 : 2 })}`;
/** Um pedido de 10 mil tokens lidos e mil escritos: a conta que dá a noção do preço por milhão. */
const exemplo = (p: PrecoDoModelo) => (p.entrada * 10_000 + p.saida * 1_000) / 1_000_000;
const pago = (p?: PrecoDoModelo) => Boolean(p && (p.entrada || p.saida));

export function EscolhaCerebro({
  cerebro,
  modelo,
  aoMudar,
  comAgente,
  campo,
  caixa,
}: {
  cerebro: string | null;
  modelo: string | null;
  aoMudar: (cerebro: string | null, modelo: string | null) => void;
  /** Quem faz é um agente: sem escolha aqui, vale o cérebro dele. */
  comAgente: boolean;
  campo: string;
  caixa: CSSProperties;
}) {
  const [cerebros, definirCerebros] = useState<Cerebro[]>([]);
  // O que veio de cada cérebro; undefined: ainda perguntando.
  const [modelos, definirModelos] = useState<Record<string, ModelosDoCerebro>>({});
  useEffect(() => {
    void listarCerebros().then((l) => l && definirCerebros(l));
  }, []);
  useEffect(() => {
    if (!cerebro || modelos[cerebro]) return;
    let vale = true;
    void modelosDoCerebro(cerebro).then((m) => vale && definirModelos((x) => ({ ...x, [cerebro]: m ?? { padrao: null, modelos: [] } })));
    return () => {
      vale = false;
    };
  }, [cerebro, modelos]);

  const dele = cerebro ? modelos[cerebro] : undefined;
  const lista = dele?.modelos ?? [];
  // O guardado que o serviço não tem mais continua à vista: escolher outro é dele.
  const sumiu = modelo && dele && !lista.some((m) => m.id === modelo);
  const gratis = lista.filter((m) => !pago(m.preco));
  const pagos = lista.filter((m) => pago(m.preco));
  const preco = lista.find((m) => m.id === modelo)?.preco;
  const padrao = dele?.padrao ? (lista.find((m) => m.id === dele.padrao)?.rotulo ?? dele.padrao) : null;
  const daConta = cerebro === 'claude' || cerebro === 'codex';

  const nota = !cerebro
    ? comAgente
      ? 'Vale o cérebro do agente; se ele não tiver um, a sua ordem de cérebros.'
      : 'O Claude primeiro; se ele não responder, a sua ordem de cérebros.'
    : pago(preco)
      ? `Pago, do seu crédito na OpenRouter: ${dolar(preco!.entrada)} por milhão de tokens lidos e ${dolar(preco!.saida)} por milhão escritos. ` +
        `Um pedido de 10 mil lidos e mil escritos sai por ${dolar(exemplo(preco!))}.`
      : daConta
        ? 'Usa a cota da sua assinatura. Se não responder, os outros fazem.'
        : 'Não gasta a cota do Claude nem a do Codex. Se não responder, os outros fazem, e esses dois ficam por último.';

  const select = `solis-data text-text-secondary bg-canvas ${campo}`;
  const largo = { ...caixa, width: 'var(--agd-cerebro-l)', maxWidth: '100%' };
  return (
    <>
      <select value={cerebro ?? ''} onChange={(e) => aoMudar(e.target.value || null, null)} aria-label="Cérebro" className={select} style={largo}>
        <option value="">Cérebro: automático</option>
        {cerebros
          .filter((c) => c.instalado || c.nome === cerebro)
          .map((c) => (
            <option key={c.nome} value={c.nome}>
              {c.rotulo + (c.instalado ? '' : ' (desligado)')}
            </option>
          ))}
        {cerebro && !cerebros.some((c) => c.nome === cerebro) && <option value={cerebro}>{cerebro}</option>}
      </select>
      {cerebro && dele && !lista.length && cerebro !== 'local' ? (
        // O serviço não contou os modelos (o Codex pode não contar): dá pra escrever o nome.
        <input
          value={modelo ?? ''}
          onChange={(e) => aoMudar(cerebro, e.target.value.trim() || null)}
          placeholder="Modelo: o de sempre"
          aria-label="Modelo"
          className={`text-text-secondary placeholder:text-text-placeholder ${campo}`}
          style={largo}
        />
      ) : cerebro ? (
        <select value={modelo ?? ''} onChange={(e) => aoMudar(cerebro, e.target.value || null)} aria-label="Modelo" className={select} style={largo}>
          <option value="">{dele ? `Modelo: o de sempre${padrao ? ` (${padrao})` : ''}` : 'Vendo os modelos…'}</option>
          {(sumiu || !dele) && modelo && <option value={modelo}>{sumiu ? `${modelo} (não achei mais)` : modelo}</option>}
          {pagos.length ? (
            <>
              <optgroup label="Grátis">
                {gratis.map((m) => <option key={m.id} value={m.id}>{m.rotulo}</option>)}
              </optgroup>
              <optgroup label="Pagos, os mais novos">
                {pagos.map((m) => (
                  <option key={m.id} value={m.id}>{`${m.rotulo} · ${dolar(m.preco!.entrada)} / ${dolar(m.preco!.saida)}`}</option>
                ))}
              </optgroup>
            </>
          ) : (
            lista.map((m) => <option key={m.id} value={m.id}>{m.rotulo}</option>)
          )}
        </select>
      ) : null}
      <p className="text-text-secondary w-full" style={{ fontSize: 'var(--cfg-dica)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' }}>
        {nota}
      </p>
    </>
  );
}
