import { useEffect, useState, type CSSProperties } from 'react';
import { Botao, Interruptor } from '../components/Controles';
import { lerProibido, mudarProibido, type GrupoProibido, type ItemProibido, type TipoProibido } from '../servidor';

/** Configurações → Proibido (backend/solis/proibido.py): o que o Solis nunca faz,
 *  com nenhum cérebro, nem com o seu ok. O nível acima do cartão (docs/IDEIAS.md:
 *  livre, pergunta antes, proibido).
 *
 *  Desenho próprio na moldura do cartão Olhos (CartaoOlhos.tsx): uma linha por
 *  grupo com o interruptor; a lista de cada um abre embaixo, os itens por tipo e
 *  o campo de pôr um novo. Medidas só dos tokens que já existem (os campos e
 *  botões do cartão Hooks). Sem prints pra aprovação (decisão do Matheus, 29/11/2026). */

const CAMPO =
  'bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';

const TIPOS: readonly (readonly [TipoProibido, string, string])[] = [
  ['site', 'Sites', 'ex.: meubanco.com.br'],
  ['programa', 'Programas', 'ex.: steam.exe'],
  ['arquivo', 'Arquivos', 'ex.: *.kdbx, senhas.txt ou C:\\Pasta\\Privada'],
  ['janela', 'Janelas com', 'palavras do título, ex.: Internet Banking'],
];

/** O tipo mais provável do que ele digitou (ele pode trocar). */
function adivinhar(v: string): TipoProibido {
  const t = v.trim().toLowerCase();
  if (t.endsWith('.exe')) return 'programa';
  if (/[*\\%]/.test(t) || /^[a-z]:/.test(t)) return 'arquivo';
  if (/^(https?:\/\/)?([a-z0-9-]+\.)+[a-z]{2,}(\/.*)?$/.test(t) && !/\.(txt|pdf|docx?|xlsx?|csv|json|db|kdbx?)$/.test(t))
    return 'site';
  if (/\.[a-z0-9]{2,5}$/.test(t)) return 'arquivo';
  return 'janela';
}

export function CartaoProibido() {
  const [grupos, definirGrupos] = useState<GrupoProibido[] | null | undefined>(undefined);
  const [erro, definirErro] = useState('');
  useEffect(() => {
    void lerProibido().then(definirGrupos);
  }, []);

  const mudar = async (m: Parameters<typeof mudarProibido>[0]) => {
    definirErro('');
    const r = await mudarProibido(m);
    if (r.grupos) definirGrupos(r.grupos);
    else definirErro(`Não mudei: ${r.erro}`);
    return !!r.grupos;
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Proibido</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        O que o Solis nunca faz, com nenhum cérebro, nem se você pedir na conversa. Ele recusa antes de qualquer
        cartão, mostra na conversa o que foi barrado e não tenta por outro caminho. Pra liberar, é só aqui.
      </p>
      {grupos === undefined && <p className="text-text-secondary" style={{ ...dica, ...linha }}>Vendo…</p>}
      {grupos === null && (
        <p className="text-text-secondary" style={{ ...dica, ...linha }}>
          Servidor do Solis desligado. Iniciar com npm run backend.
        </p>
      )}
      {grupos?.map((g) => <Grupo key={g.id} grupo={g} aoMudar={mudar} />)}
      {erro && (
        <div role="alert" className="text-[var(--erro)]" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}>
          {erro}
        </div>
      )}
    </section>
  );
}

function Grupo({
  grupo: g,
  aoMudar,
}: {
  grupo: GrupoProibido;
  aoMudar: (m: Parameters<typeof mudarProibido>[0]) => Promise<boolean>;
}) {
  const [aberto, definirAberto] = useState(g.id === 'seus' && g.itens.length > 0);
  const dica = { fontSize: 'var(--cfg-dica)', textWrap: 'pretty', maxWidth: 'var(--cer-texto-max)' } as const;
  const temLista = g.id !== 'documentos';

  return (
    <div className="border-t border-divider" style={{ marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' }}>
      <div className="flex items-center justify-between" style={{ gap: 'var(--cer-controles-gap)' }}>
        <div className="min-w-0">
          <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{g.nome}</div>
          <div className="text-text-secondary" style={{ ...dica, marginTop: 'var(--cfg-dica-top)' }}>
            {g.explica}
            {!g.ligado && ' Desligado: o Solis pode fazer isso (com o cartão, onde ele pede).'}
          </div>
          {temLista && (
            <button
              type="button"
              onClick={() => definirAberto(!aberto)}
              aria-expanded={aberto}
              className="text-text-secondary hover:text-text-primary underline underline-offset-2"
              style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}
            >
              {aberto
                ? 'Esconder a lista'
                : g.itens.length
                  ? `Ver e mudar a lista (${g.itens.length} ${g.itens.length === 1 ? 'item' : 'itens'})`
                  : 'Pôr um item'}
            </button>
          )}
        </div>
        {g.id !== 'seus' && (
          <Interruptor ligado={g.ligado} rotulo={g.nome} aoTrocar={(v) => void aoMudar({ categoria: g.id, ligado: v })} />
        )}
      </div>
      {aberto && temLista && <Lista grupo={g} aoMudar={aoMudar} />}
    </div>
  );
}

function Lista({
  grupo: g,
  aoMudar,
}: {
  grupo: GrupoProibido;
  aoMudar: (m: Parameters<typeof mudarProibido>[0]) => Promise<boolean>;
}) {
  const [valor, definirValor] = useState('');
  const [tipo, definirTipo] = useState<TipoProibido>(g.id === 'banco' ? 'site' : 'arquivo');
  const [escolheu, definirEscolheu] = useState(false);
  const [salvando, definirSalvando] = useState(false);

  const tirar = (item: ItemProibido) =>
    void aoMudar({ categoria: g.id, itens: g.itens.filter((i) => !(i.tipo === item.tipo && i.valor === item.valor)) });

  const por = async () => {
    if (!valor.trim()) return;
    definirSalvando(true);
    const ok = await aoMudar({ categoria: g.id, itens: [...g.itens, { tipo, valor: valor.trim() }] });
    definirSalvando(false);
    if (ok) {
      definirValor('');
      definirEscolheu(false);
    }
  };

  const caixa: CSSProperties = {
    height: 'var(--mac-botao-h)',
    borderRadius: 'var(--mac-campo-raio)',
    padding: '0 var(--mac-campo-px)',
    fontSize: 'var(--mac-botao-texto)',
  };

  return (
    <div style={{ marginTop: 'var(--mac-botao-top)', maxWidth: 'var(--cer-texto-max)' }}>
      {TIPOS.map(([t, rotulo]) => {
        const deste = g.itens.filter((i) => i.tipo === t);
        if (!deste.length) return null;
        return (
          <div key={t} style={{ marginTop: 'var(--agd-campo-gap)' }}>
            <div className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>{rotulo}</div>
            <ul className="flex flex-wrap" style={{ gap: 'var(--agd-campo-gap)', marginTop: 'var(--agd-campo-gap)' }} aria-label={rotulo}>
              {deste.map((i) => (
                <li
                  key={i.valor}
                  className="flex items-center text-text-primary border border-[var(--vn-caixa-borda)]"
                  style={{ borderRadius: 'var(--mac-campo-raio)', paddingLeft: 'var(--mac-campo-px)', fontSize: 'var(--cfg-dica)' }}
                >
                  <span className={t === 'janela' ? undefined : 'font-mono'}>{i.valor}</span>
                  <button
                    type="button"
                    onClick={() => tirar(i)}
                    aria-label={`Tirar ${i.valor} da lista`}
                    title="Tirar da lista"
                    className="text-text-secondary hover:text-text-primary"
                    style={{ padding: '0 var(--mac-campo-px)', lineHeight: 'var(--mac-botao-h)' }}
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
      <div className="flex items-center" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
        <select
          value={tipo}
          onChange={(e) => {
            definirTipo(e.target.value as TipoProibido);
            definirEscolheu(true);
          }}
          aria-label="Tipo do item"
          className={`solis-data text-text-secondary bg-canvas shrink-0 ${CAMPO}`}
          style={caixa}
        >
          {TIPOS.map(([t, rotulo]) => (
            <option key={t} value={t}>{rotulo === 'Janelas com' ? 'Janela com' : rotulo.slice(0, -1)}</option>
          ))}
        </select>
        <input
          value={valor}
          onChange={(e) => {
            definirValor(e.target.value);
            if (!escolheu && e.target.value.trim()) definirTipo(adivinhar(e.target.value));
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') void por();
          }}
          placeholder={TIPOS.find(([t]) => t === tipo)?.[2]}
          aria-label={`Novo item de ${g.nome}`}
          spellCheck={false}
          className={`flex-1 placeholder:text-text-placeholder ${CAMPO}`}
          style={{ ...caixa, minWidth: 0 }}
        />
        <Botao tipo="destaque" onClick={() => void por()} disabled={salvando || !valor.trim()}>
          {salvando ? 'Pondo…' : 'Pôr na lista'}
        </Botao>
      </div>
      {g.tem_padrao && !g.padrao && (
        <div style={{ marginTop: 'var(--agd-campo-gap)' }}>
          <Botao onClick={() => void aoMudar({ categoria: g.id, restaurar: true })}>Voltar à lista que veio com o Solis</Botao>
        </div>
      )}
    </div>
  );
}
