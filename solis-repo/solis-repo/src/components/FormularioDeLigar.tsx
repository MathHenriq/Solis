import { useState } from 'react';
import { Botao } from './Controles';

/** [id, o nome na tela, o tipo do campo] */
export type Campo = readonly [id: string, nome: string, tipo: 'text' | 'password' | 'tel'];

/** Os campos de ligar um serviço de fora (o WhatsApp, a ligação): o nome fica à vista depois de preenchido, e só dá pra
 *  ligar com tudo escrito. Quem confere é o servidor. */
export function FormularioDeLigar({
  campos,
  ocupado,
  conferindo,
  acao = 'Ligar',
  aoLigar,
  aoCancelar,
}: {
  campos: readonly Campo[];
  ocupado: boolean;
  /** O botão enquanto o servidor confere: "Conferindo na Meta…" */
  conferindo: string;
  /** O nome do botão. Na ligação, "Ligar" pareceria telefonar. */
  acao?: string;
  aoLigar: (valores: Record<string, string>) => void;
  aoCancelar: () => void;
}) {
  const [valores, definir] = useState<Record<string, string>>({});
  return (
    <form
      style={{ display: 'grid', gap: 12, marginTop: 'var(--cer-linha-pad)', maxWidth: 'var(--cer-texto-max)' }}
      onSubmit={(e) => {
        e.preventDefault();
        aoLigar(valores);
      }}
    >
      {campos.map(([id, nome, tipo]) => (
        <label key={id} className="block text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>
          {nome}
          <input
            type={tipo}
            value={valores[id] ?? ''}
            onChange={(e) => definir({ ...valores, [id]: e.target.value })}
            autoComplete="off"
            spellCheck={false}
            className="block w-full bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
            style={{ marginTop: 4, borderRadius: 'var(--mac-campo-raio)', padding: 'var(--mac-campo-py) var(--mac-campo-px)' }}
          />
        </label>
      ))}
      <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
        <Botao tipo="destaque" type="submit" disabled={ocupado || campos.some(([id]) => !valores[id]?.trim())}>
          {ocupado ? conferindo : acao}
        </Botao>
        <Botao onClick={aoCancelar}>Cancelar</Botao>
      </div>
    </form>
  );
}
