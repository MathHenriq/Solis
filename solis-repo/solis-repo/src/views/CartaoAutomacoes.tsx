import { useEffect, useState } from 'react';
import { Interruptor } from '../components/Controles';
import { apagarAutomacao, lerAutomacoes, ligarAutomacao, type Automacao } from '../servidor';
import { Acao, quando } from './CartaoAgendadas';

/** Configurações → Tarefas agendadas, embaixo: as automações (backend/solis/automacoes.py).
 *
 *  Aqui se vê, liga, desliga e apaga. Montar é pela conversa ("todo PDF que cair em
 *  Downloads vai pra pasta Contas"): o cartão de aprovação mostra os passos, e mudar é
 *  pedir de novo. Um construtor de caixinhas seria o n8n, que é o que ele não quer.
 *
 *  PROVISÓRIO — desenho próprio (28/12/2026), nas linhas do cartão das agendadas. */

const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;

export function CartaoAutomacoes({ aoAbrirConversa }: { aoAbrirConversa?: (id: number) => void }) {
  const [lista, definirLista] = useState<Automacao[] | null>(null);
  const [erro, definirErro] = useState<string | null>(null);
  const [apagando, definirApagando] = useState<number | null>(null);
  const mostrar = (r: Automacao[] | { erro: string }) => {
    definirErro('erro' in r ? r.erro : null);
    if (!('erro' in r)) definirLista(r);
  };
  useEffect(() => {
    void lerAutomacoes().then(mostrar);
    const t = window.setInterval(() => void lerAutomacoes().then((r) => !('erro' in r) && definirLista(r)), 15_000);
    return () => window.clearInterval(t);
  }, []);

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Automações</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        Quando acontecer algo, o Solis faz os passos sozinho. Peça na conversa: "todo PDF que cair em Downloads vai pra pasta Contas",
        "me avisa 30 minutos antes do dentista", "quando essa página tiver a palavra Comprar, me avisa".
      </p>
      {erro && <p role="alert" className="text-[var(--erro)]" style={dica}>{erro}</p>}
      {lista?.length === 0 && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Nenhuma ainda.</p>}
      {lista?.map((a) => {
        const ultima = a.vezes[0];
        return (
          <div key={a.id} className="flex items-center justify-between border-t border-divider" style={{ ...linha, gap: 'var(--cer-controles-gap)' }}>
            <div className="min-w-0">
              <div className="text-text-primary truncate" style={{ fontSize: 'var(--cfg-rotulo)', maxWidth: 'var(--cer-texto-max)' }}>{a.nome}</div>
              <div className="text-text-secondary" style={{ ...dica, overflowWrap: 'anywhere' }}>
                {a.quando}
                {a.ativa && a.proxima && ` · próxima ${quando(a.proxima)}`}
                {a.passos.map((p, i) => <div key={i}>{i + 1}. {p}</div>)}
              </div>
              {a.erro && <div className="text-text-secondary" style={dica}>Na última olhada, a página não abriu.</div>}
              {(a.rodando || ultima) && (
                <div className={ultima && !ultima.ok && !a.rodando ? 'text-[var(--erro)]' : 'text-text-secondary'} style={{ ...dica, overflowWrap: 'anywhere' }}>
                  {a.rodando ? 'Rodando agora…' : `Última, ${quando(ultima.quando)}: ${ultima.o_que}. ${ultima.resultado}`}
                </div>
              )}
              <div className="flex items-center flex-wrap" style={{ gap: 'var(--agd-acoes-gap)', marginTop: 'var(--cfg-dica-top)' }}>
                <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>{a.usa_ia ? 'Usa IA' : 'De graça'}</span>
                {ultima?.conversa && <Acao onClick={() => aoAbrirConversa?.(ultima.conversa as number)}>Ver a conversa</Acao>}
                {apagando === a.id ? (
                  <>
                    <Acao perigo onClick={() => void apagarAutomacao(a.id).then(mostrar)}>Apagar mesmo</Acao>
                    <Acao onClick={() => definirApagando(null)}>Cancelar</Acao>
                  </>
                ) : (
                  <Acao onClick={() => definirApagando(a.id)}>Apagar</Acao>
                )}
              </div>
            </div>
            <Interruptor ligado={a.ativa} rotulo={`Ligar ${a.nome}`} aoTrocar={(v) => void ligarAutomacao(a.id, v).then(mostrar)} />
          </div>
        );
      })}
    </section>
  );
}
