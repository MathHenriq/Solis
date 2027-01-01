import type { EstadoDiario } from '../servidor';
import { Interruptor } from './Controles';

/** O resumo do dia (backend/solis/diario.py), nos cartões do WhatsApp e do Telegram: é por um deles que ele chega. */
export function LinhaDoResumo({ doDia, ocupado, aoMudar }: { doDia: EstadoDiario; ocupado: boolean; aoMudar: (corpo: { ligado?: boolean; hora?: string }) => void }) {
  return (
    <div className="flex items-center justify-between flex-wrap" style={{ gap: 'var(--cer-controles-gap)' }}>
      <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>
        Resumo do dia
        <span className="block text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}>
          Uma mensagem do Solis e uma de cada agente que trabalhou
        </span>
      </span>
      <span className="flex items-center" style={{ gap: 'var(--mac-botao-gap)' }}>
        {doDia.ligado && (
          <input
            type="time"
            defaultValue={doDia.hora}
            key={doDia.hora}
            onBlur={(e) => e.target.value && e.target.value !== doDia.hora && aoMudar({ hora: e.target.value })}
            aria-label="A hora do resumo"
            className="solis-data text-text-secondary bg-transparent outline-none border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
            style={{ borderRadius: 'var(--mac-campo-raio)', padding: 'var(--mac-campo-py) var(--mac-campo-px)', width: 'var(--tf-hora-l)' }}
          />
        )}
        <Interruptor ligado={doDia.ligado} rotulo="Resumo do dia" aoTrocar={ocupado ? undefined : (v) => aoMudar({ ligado: v })} />
      </span>
    </div>
  );
}
