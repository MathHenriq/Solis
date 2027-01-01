import { useEffect, useState, type CSSProperties } from 'react';
import { Botao } from '../components/Controles';
import { Icone } from '../components/icons';
import { GrupoColuna, LinhaColuna } from '../components/TelaNova';
import { quando } from '../datas';
import { oQueElaNotou, type Notado, type Observacao } from '../servidor';

/** O que a PSIA notou (backend/solis/padroes.py), no topo da Memória.
 *
 *  Cada linha é uma dedução dela, com as falas de onde saiu. Ele confirma, corrige
 *  com as palavras dele ou arranca a página: arrancou, ela esquece. É íntimo, então
 *  nada aqui vira aviso. O mesmo caderno vai abrir na mesa da casa do lago.
 *
 *  PROVISÓRIO — desenho próprio, com as medidas da própria Memória (29/11/2026: sem
 *  prints pra aprovação). */

const MIUDO: CSSProperties = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 };
const ESTADO: Record<Observacao['estado'], string> = {
  novo: 'é dedução dela, você ainda não respondeu',
  certo: 'você confirmou',
  corrigido: 'com as suas palavras',
};

function Pagina({ o, aoMudar }: { o: Observacao; aoMudar: (pedido: Parameters<typeof oQueElaNotou>[0]) => Promise<void> }) {
  const [fazendo, definirFazendo] = useState<'corrigir' | 'arrancar' | null>(null);
  const [rascunho, definirRascunho] = useState(o.texto);
  const [aberto, definirAberto] = useState(false);
  const corrigir = async () => {
    if (rascunho.trim()) await aoMudar({ faz: 'corrigir', id: o.id, texto: rascunho });
    definirFazendo(null);
  };
  return (
    <LinhaColuna fixa>
      {fazendo === 'corrigir' ? (
        <textarea
          autoFocus value={rascunho} rows={2} maxLength={600} aria-label="Corrigir o que ela notou"
          onChange={(e) => definirRascunho(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              void corrigir();
            } else if (e.key === 'Escape') definirFazendo(null);
          }}
          className="block w-full resize-y bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
          style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)', borderRadius: 'var(--mac-campo-raio)', padding: 'var(--mac-campo-py) var(--mac-campo-px)' }}
        />
      ) : (
        <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', lineHeight: 'var(--mem-item-lh)', textWrap: 'pretty' }}>{o.texto}</p>
      )}
      <p className="text-text-secondary flex items-center" style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)', gap: 6 }}>
        <Icone nome="cadeado" tamanho="var(--mac-cadeado)" />
        {`${quando(o.criada)} · ${ESTADO[o.estado]}`}
      </p>
      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        {fazendo === 'corrigir' ? (
          <>
            <Botao tipo="destaque" onClick={() => void corrigir()} disabled={!rascunho.trim()}>Salvar</Botao>
            <Botao onClick={() => definirFazendo(null)}>Cancelar</Botao>
          </>
        ) : fazendo === 'arrancar' ? (
          <>
            <span className="text-text-primary" style={MIUDO}>Arrancar a página? Ela esquece e não volta a insistir nisso.</span>
            <Botao tipo="perigo" autoFocus onClick={() => void aoMudar({ faz: 'arrancar', id: o.id })}>Arrancar</Botao>
            <Botao onClick={() => definirFazendo(null)}>Cancelar</Botao>
          </>
        ) : (
          <>
            {o.estado === 'novo' && <Botao tipo="destaque" onClick={() => void aoMudar({ faz: 'confirmar', id: o.id })}>Faz sentido</Botao>}
            <Botao onClick={() => { definirRascunho(o.texto); definirFazendo('corrigir'); }}>Corrigir</Botao>
            <Botao onClick={() => definirFazendo('arrancar')}>Arrancar a página</Botao>
            {o.fontes.length > 0 && (
              <button
                type="button" onClick={() => definirAberto((x) => !x)} aria-expanded={aberto}
                className="text-text-secondary hover:text-text-primary hover:underline" style={MIUDO}
              >
                {aberto ? 'Esconder de onde saiu' : `De onde saiu (${o.fontes.length})`}
              </button>
            )}
          </>
        )}
      </div>
      {aberto && !fazendo && (
        <ul style={{ marginTop: 'var(--mac-botao-top)' }}>
          {o.fontes.map((f, i) => (
            <li key={i} className="text-text-secondary" style={{ ...MIUDO, textWrap: 'pretty' }}>{`${quando(f.quando)}: ${f.texto}`}</li>
          ))}
        </ul>
      )}
    </LinhaColuna>
  );
}

export function ElaNotou() {
  const [notado, definirNotado] = useState<Notado | null>(null);
  const [recado, definirRecado] = useState<string | null>(null);
  const [lendo, definirLendo] = useState(false);
  useEffect(() => {
    let vivo = true;
    void oQueElaNotou().then((r) => vivo && !('erro' in r) && definirNotado(r));
    return () => {
      vivo = false;
    };
  }, []);
  const mudar = async (pedido: Parameters<typeof oQueElaNotou>[0]) => {
    const antes = notado?.observacoes.length ?? 0;
    const r = await oQueElaNotou(pedido);
    if ('erro' in r) return definirRecado(r.erro);
    definirNotado(r);
    definirRecado(pedido?.faz === 'ler' && r.observacoes.length <= antes ? 'Ela leu tudo e não achou nada novo que se repita.' : null);
  };
  // Quem nunca falou com ela não vê a seção.
  if (!notado || (!notado.falas && !notado.observacoes.length)) return null;
  return (
    <section aria-label="O que a PSIA notou">
      <GrupoColuna primeiro>O que a PSIA notou</GrupoColuna>
      {notado.observacoes.map((o) => <Pagina key={o.id} o={o} aoMudar={mudar} />)}
      <div className="flex flex-wrap items-center" style={{ gap: 'var(--mac-botao-gap)', paddingBlock: 'var(--mem-item-pad-y)' }}>
        <Botao
          disabled={lendo}
          onClick={() => {
            definirLendo(true);
            void mudar({ faz: 'ler' }).finally(() => definirLendo(false));
          }}
        >
          {lendo ? 'Lendo…' : 'Ler agora'}
        </Botao>
        <span role="status" className="text-text-secondary" style={MIUDO}>
          {recado ?? (notado.observacoes.length ? 'Ela lê uma vez por dia, só com as IAs em que você confia pra isso.' : 'Nada ainda. Ela lê uma vez por dia, só com as IAs em que você confia pra isso, e só anota o que se repete em dias diferentes.')}
        </span>
      </div>
      <GrupoColuna>O que o Solis sabe</GrupoColuna>
    </section>
  );
}
