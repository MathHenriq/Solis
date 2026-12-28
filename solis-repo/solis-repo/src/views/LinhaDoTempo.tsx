import { useCallback, useEffect, useState } from 'react';
import { EstadoVazio } from '../components/Tela';
import { LinhaColuna } from '../components/TelaNova';
import { VoltarAtras } from '../components/VoltarAtras';
import { nomeDoArquivo, quem as nomeDaIa } from '../etapas';
import { COMO_LIGAR, lerLinhaDoTempo, type LinhaDoTempo as Linha } from '../servidor';
import { Acao, quando } from './CartaoAgendadas';

/** Agentes → O que mudou: cada pedido que mexeu no computador nos últimos 14 dias, de
 *  quem foi, e o voltar de cada um (backend/solis/linha.py). O voltar é o mesmo da
 *  conversa, que mostra o que volta antes de voltar.
 *
 *  PROVISÓRIO — desenho próprio (28/12/2026), nas linhas da tela Agentes. */

const MIUDO = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 } as const;
const MOSTRA = 4;
const FEZ: Record<Linha['arquivos'][number]['tipo'], string> = {
  criou: 'Criou', mudou: 'Mudou', moveu: 'Moveu', copiou: 'Copiou', apagou: 'Apagou',
};
const pasta = (caminho: string) => caminho.split(/[\\/]/).slice(-2, -1)[0] ?? '';

export function LinhaDoTempo({ aoAbrirConversa }: { aoAbrirConversa: (id: number) => void }) {
  const [linhas, definirLinhas] = useState<Linha[] | null | undefined>(undefined);
  const [de, definirDe] = useState<string | null>(null);
  const [voltando, definirVoltando] = useState<number | null>(null);
  const [inteira, definirInteira] = useState<number | null>(null);
  const ler = useCallback(() => void lerLinhaDoTempo().then(definirLinhas), []);
  useEffect(() => {
    // Com o voltar aberto, a lista espera: a linha que voltou some dela, e com ela a confirmação.
    if (voltando !== null) return;
    ler();
    const t = window.setInterval(ler, 10_000);
    return () => window.clearInterval(t);
  }, [ler, voltando]);

  if (linhas === undefined) return null;
  if (linhas === null) return <EstadoVazio icone="agentes" titulo="Servidor desligado" corpo={COMO_LIGAR} />;
  if (!linhas.length) return <EstadoVazio icone="agentes" titulo="Nada mudou ainda" corpo="Quando o Solis ou um agente mexer num arquivo, aparece aqui, e dá pra voltar atrás." />;
  const todos = [...new Set(linhas.map((l) => l.quem))];
  return (
    <>
      {todos.length > 1 && (
        <div role="group" aria-label="De quem" className="flex flex-wrap" style={{ gap: 'var(--agd-acoes-gap)', paddingBottom: 'var(--mem-item-pad-y)' }}>
          {[null, ...todos].map((q) => (
            <button
              key={q ?? ''} type="button" aria-pressed={de === q} onClick={() => definirDe(q)}
              className={de === q ? 'text-accent' : 'text-text-secondary hover:text-text-primary'} style={MIUDO}
            >
              {q ?? 'Todos'}
            </button>
          ))}
        </div>
      )}
      {linhas.filter((l) => !de || l.quem === de).map((l) => {
        const itens = [
          ...l.arquivos.map((a) => ({
            chave: a.tipo + a.caminho, titulo: a.para ? `${a.caminho} → ${a.para}` : a.caminho,
            texto: `${FEZ[a.tipo]} ${nomeDoArquivo(a.caminho)}${a.para ? ` pra ${pasta(a.para)}/${nomeDoArquivo(a.para)}` : ''}`,
          })),
          ...l.comandos.map((c) => ({ chave: c, titulo: c, texto: c })),
        ];
        const vendo = inteira === l.mensagem ? itens : itens.slice(0, MOSTRA);
        return (
          <LinhaColuna key={l.mensagem} fixa>
            <div className="text-text-secondary" style={MIUDO}>
              <span className="text-text-primary">{l.quem}</span>
              {l.cerebro && ` · ${nomeDaIa(l.cerebro)}`}
              {` · ${quando(l.quando)}`}
            </div>
            {itens.length === 0 && <div className="text-text-primary" style={MIUDO}>Mudou arquivos do projeto</div>}
            {vendo.map((i) => (
              <div key={i.chave} title={i.titulo} className="truncate text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)' }}>
                {i.texto}
              </div>
            ))}
            {l.pedido && <div className="truncate text-text-secondary" style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}>{`Pedido: ${l.pedido}`}</div>}
            {voltando === l.mensagem ? (
              <>
                {l.depois.length > 0 && (
                  <p className="text-[var(--erro)]" style={MIUDO}>
                    {`${l.depois.join(' e ')} mexeu nos mesmos arquivos depois, em outra conversa. Voltar aqui desfaz isso também.`}
                  </p>
                )}
                <VoltarAtras
                  conversa={l.conversa} desde={l.mensagem} aoVoltar={() => undefined}
                  aoFechar={() => definirVoltando(null)}
                />
              </>
            ) : (
              <div className="flex flex-wrap" style={{ gap: 'var(--agd-acoes-gap)', marginTop: 'var(--mem-origem-top)' }}>
                {l.volta && <Acao onClick={() => definirVoltando(l.mensagem)}>Voltar atrás</Acao>}
                <Acao onClick={() => aoAbrirConversa(l.conversa)}>Abrir a conversa</Acao>
                {itens.length > MOSTRA && (
                  <Acao onClick={() => definirInteira(inteira === l.mensagem ? null : l.mensagem)}>
                    {inteira === l.mensagem ? 'Mostrar menos' : `Mais ${itens.length - MOSTRA}`}
                  </Acao>
                )}
              </div>
            )}
          </LinhaColuna>
        );
      })}
    </>
  );
}
