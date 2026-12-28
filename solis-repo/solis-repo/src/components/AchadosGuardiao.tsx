import type { Guardiao } from '../servidor';

/** O que o Guardião achou antes de publicar (backend/solis/guardiao.py): os graves
 *  primeiro, cada um com o arquivo, o porquê e como resolver. No cartão de aprovação
 *  de um comando que publica e no Push do painel do git. */
export function AchadosGuardiao({ g }: { g: Guardiao }) {
  const pequeno = { fontSize: 'var(--et-chip-texto)', lineHeight: 1.5 } as const;
  const lista = g.achados.slice(0, 12);
  return (
    <div role="group" aria-label="O Guardião" style={{ marginTop: 8 }}>
      <div className={g.graves ? 'text-[var(--erro)]' : 'text-text-secondary'} style={pequeno}>
        {g.achados.length === 0
          ? `Guardião: ${g.olhados} arquivos lidos, nenhuma chave exposta nem tabela aberta${g.inteiro ? '' : ' (o projeto é grande, não li tudo)'}.`
          : g.graves
            ? `Guardião: ${g.graves === 1 ? '1 problema grave' : `${g.graves} problemas graves`} pra resolver antes de publicar.`
            : `Guardião: ${g.achados.length === 1 ? '1 ponto' : `${g.achados.length} pontos`} de atenção.`}
      </div>
      <ul>
        {lista.map((a, i) => (
          <li key={i} style={{ ...pequeno, marginTop: 6, overflowWrap: 'anywhere' }}>
            <span className={a.nivel === 'grave' ? 'text-[var(--erro)]' : 'text-text-primary'}>{a.o_que}.</span>{' '}
            <span className="font-mono text-text-secondary">
              {a.arquivo}
              {a.linha ? `:${a.linha}` : ''}
              {a.commit ? ` (commit ${a.commit})` : ''}
            </span>
            <div className="text-text-secondary">
              {a.por_que} {a.como}
            </div>
          </li>
        ))}
      </ul>
      {g.achados.length > lista.length && (
        <div className="text-text-secondary" style={{ ...pequeno, marginTop: 6 }}>E mais {g.achados.length - lista.length}.</div>
      )}
    </div>
  );
}
