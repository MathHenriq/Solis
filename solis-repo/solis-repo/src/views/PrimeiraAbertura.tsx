import { useEffect, useState, type ReactNode } from 'react';
import { SolisSimbolo } from '../components/SolisSimbolo';
import { Icone } from '../components/icons';
import { carregarPessoa, mudarNome } from '../pessoa';
import { COMO_LIGAR, listarCerebros, terminarPrimeiraAbertura, type Cerebro } from '../servidor';
import { CampoChave } from './CartaoCerebros';

/** A primeira abertura do Solis (27/12/2026): o nome de quem usa e um cérebro
 *  ligado, numa tela só e sem comando nenhum.
 *
 *  Desenho próprio na moldura do visual novo (a coluna, os títulos e as linhas
 *  das telas; nenhuma medida nova). Sem prints pra aprovação (decisão do
 *  Matheus, 29/11/2026).
 *
 *  Online primeiro: a Groq e o Gemini, grátis, com a chave colada aqui. Quem já
 *  tem o Claude Code ou o Codex no computador já tem um cérebro, e a tela diz.
 *  Dá pra começar sem nenhum: fica o modelo local, se houver, e o resto está em
 *  Configurações → Cérebros. */

/** Os que a tela oferece, na ordem: um basta. Os outros ficam em Configurações. */
const OFERECIDOS = ['groq', 'gemini'];

/** Segura o app até saber quem usa: na primeira vez, esta tela vem antes de tudo
 *  (e o App, com o microfone e a escuta, só monta depois dela). */
export function Abertura({ children }: { children: ReactNode }) {
  const [estado, definirEstado] = useState<'vendo' | 'primeira' | 'pronto'>('vendo');
  const [nome, definirNome] = useState('');

  useEffect(() => {
    let vivo = true;
    // Servidor desligado: o app abre como sempre, e cada tela diz o que falta.
    carregarPessoa().then((p) => {
      if (!vivo) return;
      definirNome(p?.nome ?? '');
      definirEstado(p?.primeira_abertura ? 'primeira' : 'pronto');
    });
    return () => {
      vivo = false;
    };
  }, []);

  if (estado === 'vendo') return null;
  if (estado === 'primeira') return <PrimeiraAbertura nomeGuardado={nome} aoTerminar={() => definirEstado('pronto')} />;
  return children;
}

function PrimeiraAbertura({ nomeGuardado, aoTerminar }: { nomeGuardado: string; aoTerminar: () => void }) {
  const [nome, definirNome] = useState(nomeGuardado);
  const [cerebros, definirCerebros] = useState<Cerebro[] | null>(null);
  const [colando, definirColando] = useState<string | null>(null);
  const [guardando, definirGuardando] = useState(false);
  const [erro, definirErro] = useState(false);

  useEffect(() => {
    listarCerebros().then(definirCerebros);
  }, []);

  const doComputador = (cerebros ?? []).filter((c) => c.tipo === 'cli' && c.instalado && c.ligado);
  const oferecidos = OFERECIDOS.flatMap((n) => (cerebros ?? []).filter((c) => c.nome === n));
  const temCerebro = doComputador.length > 0 || (cerebros ?? []).some((c) => c.tipo === 'api' && c.instalado && c.ligado);

  async function comecar() {
    if (!nome.trim() || guardando) return;
    definirGuardando(true);
    definirErro(false);
    // As duas coisas no servidor antes de abrir: se ele caiu, a tela fica e diz.
    const ok = (await mudarNome(nome)) && (await terminarPrimeiraAbertura()) !== null;
    definirGuardando(false);
    if (ok) aoTerminar();
    else definirErro(true);
  }

  return (
    <main className="h-full overflow-y-auto bg-canvas text-text-primary font-sans">
      <div
        style={{
          maxWidth: 'calc(var(--vn-coluna) + 2 * var(--vn-tela-px))',
          marginInline: 'auto',
          padding: 'var(--mem-titulo-top) var(--vn-tela-px)',
        }}
      >
        <SolisSimbolo className="text-accent" style={{ width: 'var(--vazio-icone)' }} />
        <h1 className="font-display leading-none" style={{ fontSize: 'var(--mem-titulo)', marginTop: 'var(--vn-tela-secao-top)' }}>
          Olá. Eu sou o Solis.
        </h1>
        <p className="text-text-secondary" style={{ fontSize: 'var(--mem-contagem)', marginTop: 'var(--vn-tela-contagem-gap)' }}>
          Duas coisas e a gente começa.
        </p>

        <label
          htmlFor="nome-da-pessoa"
          className="block"
          style={{ fontSize: 'var(--vn-tela-secao)', marginTop: 'var(--vn-tela-secao-top)' }}
        >
          Como você quer que eu te chame?
        </label>
        <input
          id="nome-da-pessoa"
          autoFocus
          autoComplete="given-name"
          maxLength={40}
          value={nome}
          onChange={(e) => definirNome(e.target.value)}
          placeholder="Seu nome ou apelido"
          className="block w-full outline-none text-text-primary placeholder:text-text-placeholder border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
          style={{
            height: 'var(--mem-busca-h)',
            marginTop: 'var(--vn-tela-busca-top)',
            padding: '0 var(--vn-tela-busca-pl)',
            borderRadius: 'var(--mem-busca-raio)',
            background: 'var(--vn-caixa-fundo)',
            fontSize: 'var(--mem-item-texto)',
          }}
        />

        <h2 style={{ fontSize: 'var(--vn-tela-secao)', marginTop: 'var(--vn-tela-secao-top)' }}>Quem vai pensar por mim?</h2>
        <p className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', textWrap: 'pretty' }}>
          Eu uso um cérebro online pra responder, e um basta. Os dois são grátis: crie a chave no site e cole aqui.
          Ela fica guardada neste computador, criptografada.
        </p>

        {doComputador.map((c) => (
          <Linha key={c.nome} titulo={c.rotulo} dica="Encontrado neste computador. Responde pela conta que está nele." ligado />
        ))}
        {oferecidos.map((c, i) => (
          <Linha
            key={c.nome}
            titulo={i === 0 ? `${c.rotulo} (recomendado)` : c.rotulo}
            dica={c.nota}
            ligado={c.instalado && c.ligado}
            aoLigar={colando === c.nome ? undefined : () => definirColando(c.nome)}
          >
            {colando === c.nome && (
              <CampoChave
                c={c}
                aoSalvar={(lista) => {
                  definirCerebros(lista);
                  definirColando(null);
                }}
                aoCancelar={() => definirColando(null)}
              />
            )}
          </Linha>
        ))}

        <div className="flex flex-wrap items-center" style={{ marginTop: 'var(--vn-tela-secao-top)', gap: 16 }}>
          <button
            type="button"
            onClick={comecar}
            disabled={!nome.trim() || guardando}
            className="bg-accent text-canvas shrink-0 disabled:opacity-50"
            style={{
              height: 'var(--vn-sb-nova-h)',
              padding: '0 var(--vn-tela-etiqueta-px)',
              borderRadius: 'var(--vn-sb-nova-raio)',
              fontSize: 'var(--vn-sb-rotulo)',
              fontWeight: 500,
            }}
          >
            {temCerebro ? 'Começar' : 'Começar sem cérebro online'}
          </button>
          <p
            role={erro ? 'alert' : undefined}
            className={erro ? 'text-[var(--erro)]' : 'text-text-secondary'}
            style={{ fontSize: 'var(--mem-origem)' }}
          >
            {erro
              ? `O servidor do Solis não respondeu, e nada foi guardado. ${COMO_LIGAR}`
              : temCerebro
                ? 'Dá pra mudar tudo isso em Configurações.'
                : 'Sem um, só respondo com um modelo instalado neste computador. Dá pra ligar depois, em Configurações → Cérebros.'}
          </p>
        </div>
      </div>
    </main>
  );
}

function Linha({
  titulo,
  dica,
  ligado,
  aoLigar,
  children,
}: {
  titulo: string;
  dica?: string;
  ligado: boolean;
  aoLigar?: () => void;
  children?: ReactNode;
}) {
  return (
    <div className="border-b border-divider" style={{ padding: 'var(--cer-linha-pad) 0' }}>
      <div className="flex items-center justify-between" style={{ gap: 16 }}>
        <div className="min-w-0">
          <div style={{ fontSize: 'var(--cfg-rotulo)' }}>{titulo}</div>
          {dica && (
            <div className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}>
              {dica}
            </div>
          )}
        </div>
        {ligado ? (
          <span className="flex items-center shrink-0 text-accent" style={{ gap: 8, fontSize: 'var(--vn-sb-rotulo)' }}>
            <Icone nome="feito" tamanho={16} />
            Ligado
          </span>
        ) : (
          aoLigar && (
            <button
              type="button"
              onClick={aoLigar}
              aria-label={`Ligar ${titulo}`}
              className="shrink-0 hover:bg-[var(--mem-hover-forte)]"
              style={{
                height: 'var(--vn-sb-nova-h)',
                padding: '0 var(--vn-tela-botao-px)',
                borderRadius: 'var(--vn-sb-nova-raio)',
                border: '1px solid var(--vn-caixa-borda)',
                fontSize: 'var(--vn-sb-rotulo)',
                fontWeight: 500,
              }}
            >
              Ligar
            </button>
          )
        )}
      </div>
      {children}
    </div>
  );
}
