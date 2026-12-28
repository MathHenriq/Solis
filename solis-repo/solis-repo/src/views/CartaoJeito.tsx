import { useEffect, useState } from 'react';
import { esquecerJeito, lerJeito, type Jeito } from '../servidor';

/** Configurações → Cérebros: o que o Solis aprendeu das correções dele
 *  (backend/solis/jeito.py). Vale pra qualquer cérebro. Desenho próprio, nas
 *  linhas do cartão dos Estilos. */

const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;

export function CartaoJeito() {
  const [itens, definir] = useState<Jeito[]>([]);
  const ler = () => void lerJeito().then(definir);
  useEffect(ler, []);
  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>O seu jeito</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        O que o Solis aprendeu quando você corrigiu uma resposta. "Da próxima vez…" e "sempre…" valem na hora; um "mais
        curto" vira preferência quando você pede em duas conversas.
      </p>
      {!itens.length && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Nada aprendido ainda.</p>}
      {itens.map((i) => (
        <div key={i.id} className="border-t border-divider" style={linha}>
          <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)', maxWidth: 'var(--cer-texto-max)' }}>{i.texto}</div>
          <div className="flex items-center text-text-secondary" style={{ ...dica, gap: 'var(--agd-acoes-gap)' }}>
            <span>{i.por_que}</span>
            <button
              type="button"
              aria-label={`Esquecer: ${i.texto}`}
              className="hover:text-text-primary hover:underline"
              onClick={() => void esquecerJeito(i.id).then(ler)}
            >
              Esquecer
            </button>
          </div>
        </div>
      ))}
    </section>
  );
}
