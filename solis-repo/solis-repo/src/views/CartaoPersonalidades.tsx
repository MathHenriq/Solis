import { useEffect, useState } from 'react';
import { ajustarTom, lerPersonalidades, type Personalidade } from '../servidor';

/** Configurações → Cérebros: o tom de cada personalidade (backend/solis/personalidades.py).
 *  O que ele escreve entra por cima do jeito dela, que continua inteiro. Salva ao sair do
 *  campo ou no Enter. Desenho próprio, nas linhas dos outros cartões. */

const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;

function Tom({ p }: { p: Personalidade }) {
  const [tom, definir] = useState(p.tom);
  const [guardado, definirGuardado] = useState(p.tom);
  const [estado, definirEstado] = useState<'salvo' | 'falhou' | null>(null);
  const salvar = async () => {
    if (tom.trim() === guardado) return;
    const ok = await ajustarTom(p.id, tom.trim());
    if (ok) definirGuardado(tom.trim());
    definirEstado(ok ? 'salvo' : 'falhou');
  };
  return (
    <div className="border-t border-divider" style={linha}>
      <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>
        {p.nome} <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>{p.nicho}</span>
      </div>
      <input
        value={tom}
        maxLength={200}
        onChange={(e) => {
          definir(e.target.value);
          definirEstado(null);
        }}
        onBlur={() => void salvar()}
        onKeyDown={(e) => e.key === 'Enter' && void salvar()}
        placeholder="O tom de sempre. Ex.: menos formal, com mais humor"
        aria-label={`O tom: ${p.nome}`}
        className="block w-full bg-transparent outline-none text-text-primary placeholder:text-text-placeholder border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
        style={{ height: 'var(--mac-botao-h)', borderRadius: 'var(--mac-campo-raio)', padding: '0 var(--mac-campo-px)', fontSize: 'var(--mac-botao-texto)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' }}
      />
      {estado && (
        <p role="status" className={estado === 'falhou' ? 'text-[var(--erro)]' : 'text-text-secondary'} style={dica}>
          {estado === 'falhou' ? 'Não consegui salvar. O servidor do Solis está ligado?' : 'Salvo. Vale na próxima resposta.'}
        </p>
      )}
    </div>
  );
}

export function CartaoPersonalidades() {
  const [lista, definir] = useState<Personalidade[]>([]);
  useEffect(() => void lerPersonalidades().then(definir), []);
  if (!lista.length) return null;
  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>O tom das personalidades</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        Cada uma continua sendo quem é; aqui você ajusta o jeito de falar. Também dá pra pedir na conversa: "Ed, seja
        menos grosseiro".
      </p>
      {lista.map((p) => <Tom key={p.id} p={p} />)}
    </section>
  );
}
