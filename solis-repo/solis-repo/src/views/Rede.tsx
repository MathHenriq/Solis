import { useEffect, useMemo, useRef, useState } from 'react';
import { Botao } from '../components/Controles';
import { quando } from '../datas';
import { limites, montarRede, passo, type Ponto, type Rede as Desenho } from '../rede';
import { arrumarRede, lerRede, type NoRede, type RedeLida } from '../servidor';

/** O Conhecimento em rede: o que o Solis sabe, ligado (backend/solis/rede.py; docs/VISAO.md).
 *
 *  PROVISÓRIO — desenho próprio (28/12/2026, layout.visualNovo.rede), na largura toda da tela, que
 *  é o que uma rede pede. A forma do ponto diz o que ele é, e a cor só reforça (três matizes e o
 *  neutro, conferidos nos três temas). Ao lado, o ponto escolhido em texto, com as ligações em
 *  botões: dá pra andar pela rede inteira sem o mouse no desenho. Sem ponto escolhido, o painel é
 *  do bibliotecário. */

type Tipo = NoRede['tipo'];
const TIPOS: { tipo: Tipo; um: string; varios: string }[] = [
  { tipo: 'tema', um: 'Tema', varios: 'Temas' },
  { tipo: 'memoria', um: 'Memória', varios: 'Memórias' },
  { tipo: 'nome', um: 'Nome', varios: 'Nomes' },
  { tipo: 'arquivo', um: 'Arquivo', varios: 'Arquivos' },
  { tipo: 'conversa', um: 'Conversa', varios: 'Conversas' },
  { tipo: 'projeto', um: 'Projeto', varios: 'Projetos' },
];
const DICA = { fontSize: 'var(--cfg-dica)' } as const;
const PASSOS_ANTES = 90;
const LISTA_MAX = 40;

const curto = (t: string, n = 34) => (t.length > n ? `${t.slice(0, n - 1).trimEnd()}…` : t);
const semAcento = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

function forma(c: CanvasRenderingContext2D, tipo: Tipo, x: number, y: number, r: number) {
  c.beginPath();
  if (tipo === 'arquivo') c.rect(x - r * 0.85, y - r * 0.85, r * 1.7, r * 1.7);
  else if (tipo === 'projeto' || tipo === 'nome') {
    const lados = tipo === 'projeto' ? 4 : 3;
    for (let i = 0; i < lados; i++) {
      const a = -Math.PI / 2 + (i * 2 * Math.PI) / lados;
      c.lineTo(x + r * 1.2 * Math.cos(a), y + r * 1.2 * Math.sin(a));
    }
    c.closePath();
  } else c.arc(x, y, r, 0, 2 * Math.PI);
}

const COR: Record<Tipo, string> = {
  tema: 'var(--accent)', memoria: 'var(--vn-inativo)', conversa: 'var(--vn-inativo)',
  arquivo: 'var(--rede-dado)', projeto: 'var(--rede-dado)', nome: 'var(--rede-nome)',
};

/** O mesmo desenho do ponto, na legenda. */
function Marca({ tipo }: { tipo: Tipo }) {
  const traco = tipo === 'conversa' ? { fill: 'none', stroke: COR[tipo], strokeWidth: 1.6 } : { fill: COR[tipo] };
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden className="shrink-0">
      {tipo === 'arquivo' ? <rect x="2" y="2" width="8" height="8" {...traco} />
        : tipo === 'projeto' ? <path d="M6 1l5 5-5 5-5-5z" {...traco} />
        : tipo === 'nome' ? <path d="M6 1.5l5 8.5H1z" {...traco} />
        : <circle cx="6" cy="6" r={tipo === 'memoria' ? 3 : 4.4} {...traco} />}
    </svg>
  );
}

export function RedeDoConhecimento({ busca, aoAbrirConversa, aoContar }: {
  busca: string;
  aoAbrirConversa: (id: number) => void;
  aoContar: (texto: string) => void;
}) {
  const [lida, definirLida] = useState<RedeLida | null | undefined>(undefined);
  const [escondidos, definirEscondidos] = useState<Tipo[]>([]);
  const [escolhido, definirEscolhido] = useState<string | null>(null);
  const [erro, definirErro] = useState('');
  const [arrumando, definirArrumando] = useState(false); // no celular, o bibliotecário aberto
  const tela = useRef<HTMLCanvasElement>(null);
  const desenho = useRef<Desenho | null>(null);
  const vista = useRef({ x: 0, y: 0, zoom: 1, mexida: false });
  const sobre = useRef<number | null>(null);
  const redesenhar = useRef<() => void>(() => {});
  const centrar = useRef<(id: string) => void>(() => {});

  const carregar = () => lerRede().then(definirLida);
  useEffect(() => void carregar(), []);

  const nos = useMemo(() => lida?.nos.filter((n) => !escondidos.includes(n.tipo)) ?? [], [lida, escondidos]);
  const achados = useMemo(() => {
    const b = semAcento(busca.trim());
    return b ? new Set(nos.filter((n) => semAcento(n.nome).includes(b)).map((n) => n.id)) : null;
  }, [nos, busca]);
  const contagem = useMemo(() => {
    const q = new Map<Tipo, number>();
    lida?.nos.forEach((n) => q.set(n.tipo, (q.get(n.tipo) ?? 0) + 1));
    return q;
  }, [lida]);

  useEffect(() => {
    if (!lida) return;
    const memorias = contagem.get('memoria') ?? 0;
    const n = lida.ligacoes.length;
    aoContar(`${memorias} ${memorias === 1 ? 'memória' : 'memórias'}${lida.total > memorias ? ` das ${lida.total}` : ''} · ${n} ${n === 1 ? 'ligação' : 'ligações'}`);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lida]);

  // O desenho: nasce quase pronto (os primeiros passos fora da tela), assenta e para.
  useEffect(() => {
    const c = tela.current;
    if (!c || !lida || !nos.length) return;
    const r = montarRede(nos, lida.ligacoes);
    // O que já estava na tela continua onde estava (esconder um tipo não embaralha o resto).
    const antes = new Map(desenho.current?.pontos.map((p) => [p.no.id, p]));
    if (antes.size) {
      r.pontos.forEach((p) => {
        const a = antes.get(p.no.id);
        if (a) [p.x, p.y] = [a.x, a.y];
      });
      r.calor = 0.4;
    } else for (let i = 0; i < PASSOS_ANTES; i++) passo(r);
    desenho.current = r;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) while (passo(r));

    const ctx = c.getContext('2d')!;
    let quadro = 0;
    let andando = true;
    let arrasto: { ponto: number | null; x: number; y: number; andou: boolean } | null = null;
    const dedos = new Map<number, { x: number; y: number }>();

    const enquadrar = () => {
      const v = vista.current;
      const l = limites(r.pontos);
      // Embaixo fica a legenda, e o nome de cada ponto sai por baixo dele; numa tela estreita, a folga dos lados encolhe.
      const [lado, cima, baixo] = [Math.min(60, c.clientWidth * 0.12), 44, 68];
      v.zoom = Math.min(1.6, (c.clientWidth - lado * 2) / Math.max(1, l.x1 - l.x0), (c.clientHeight - cima - baixo) / Math.max(1, l.y1 - l.y0));
      v.zoom = Math.max(0.15, v.zoom);
      v.x = c.clientWidth / 2 - ((l.x0 + l.x1) / 2) * v.zoom;
      v.y = (cima + c.clientHeight - baixo) / 2 - ((l.y0 + l.y1) / 2) * v.zoom;
    };

    const pintar = () => {
      const v = vista.current;
      if (!v.mexida) enquadrar();
      const css = getComputedStyle(c);
      const cor = (nome: string) => {
        // Resolve o color-mix: o canvas só entende a cor pronta.
        ctx.fillStyle = '#000';
        c.style.color = nome;
        return css.color;
      };
      const cores = Object.fromEntries(TIPOS.map((t) => [t.tipo, cor(COR[t.tipo])])) as Record<Tipo, string>;
      const [texto, fundo, linha] = [cor('var(--text-primary)'), cor('var(--canvas)'), cor('var(--text-secondary)')];
      const fonte = css.fontFamily;
      const dpr = devicePixelRatio || 1;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, c.clientWidth, c.clientHeight);
      const foco = sobre.current ?? r.pontos.findIndex((p) => p.no.id === escolhidoAgora.current);
      const doFoco = foco >= 0 ? r.pontos[foco].vizinhos : null;
      const acha = achadosAgora.current;
      const aceso = (i: number) => (doFoco ? i === foco || doFoco.has(i) : acha ? acha.has(r.pontos[i].no.id) : true);
      const px = (p: Ponto) => [p.x * v.zoom + v.x, p.y * v.zoom + v.y] as const;

      ctx.lineWidth = 1;
      ctx.strokeStyle = linha;
      for (const l of r.ligacoes) {
        const viva = doFoco ? l.a === foco || l.b === foco : !acha;
        ctx.globalAlpha = viva ? (doFoco ? 0.8 : 0.28) : 0.07;
        ctx.setLineDash(l.tipo === 'parecida' ? [3, 3] : []);
        ctx.beginPath();
        ctx.moveTo(...px(r.pontos[l.a]));
        ctx.lineTo(...px(r.pontos[l.b]));
        ctx.stroke();
      }
      ctx.setLineDash([]);
      const escala = Math.max(0.7, Math.min(1.8, Math.sqrt(v.zoom)));
      r.pontos.forEach((p, i) => {
        const [x, y] = px(p);
        ctx.globalAlpha = aceso(i) ? 1 : 0.16;
        forma(ctx, p.no.tipo, x, y, p.raio * escala);
        ctx.fillStyle = p.no.tipo === 'conversa' ? fundo : cores[p.no.tipo];
        ctx.fill();
        ctx.lineWidth = 1.6;
        ctx.strokeStyle = p.no.tipo === 'conversa' ? cores.conversa : fundo;
        ctx.stroke();
        if (p.no.id === escolhidoAgora.current) {
          ctx.beginPath();
          ctx.arc(x, y, p.raio * escala + 5, 0, 2 * Math.PI);
          ctx.strokeStyle = texto;
          ctx.stroke();
        }
      });

      // Os nomes: do mais ligado pro menos, e só onde não cobre outro.
      const ocupado: [number, number, number, number][] = [];
      const ordem = r.pontos.map((_, i) => i).filter((i) => {
        const t = r.pontos[i].no.tipo;
        if (!aceso(i)) return false;
        return i === foco || !!doFoco || !!acha || t === 'tema' || (t !== 'memoria' && v.zoom > 0.75) || v.zoom > 2;
      });
      ordem.sort((a, b) => Number(b === foco) - Number(a === foco) || Number(r.pontos[b].no.tipo === 'tema') - Number(r.pontos[a].no.tipo === 'tema') || r.pontos[b].vizinhos.size - r.pontos[a].vizinhos.size);
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.lineJoin = 'round';
      for (const i of ordem) {
        const p = r.pontos[i];
        const [x, y] = px(p);
        const tema = p.no.tipo === 'tema';
        ctx.font = `${tema ? 600 : 400} ${tema ? 14 : 12.5}px ${fonte}`;
        const nome = curto(p.no.nome, i === foco ? 60 : 30);
        const largura = ctx.measureText(nome).width;
        const topo = y + p.raio * escala + 4;
        const caixa: [number, number, number, number] = [x - largura / 2 - 3, topo - 1, x + largura / 2 + 3, topo + 16];
        if (i !== foco && ocupado.some((o) => caixa[0] < o[2] && caixa[2] > o[0] && caixa[1] < o[3] && caixa[3] > o[1])) continue;
        ocupado.push(caixa);
        ctx.globalAlpha = 1;
        ctx.lineWidth = 4;
        ctx.strokeStyle = fundo;
        ctx.strokeText(nome, x, topo);
        ctx.fillStyle = tema || i === foco ? texto : linha;
        ctx.fillText(nome, x, topo);
      }
      ctx.globalAlpha = 1;
    };

    const quadroNovo = () => {
      quadro = 0;
      if (andando) andando = passo(r, arrasto?.ponto ?? null);
      pintar();
      if (andando) quadro = requestAnimationFrame(quadroNovo);
    };
    const pedir = () => {
      if (!quadro) quadro = requestAnimationFrame(quadroNovo);
    };
    redesenhar.current = pedir;
    centrar.current = (id) => {
      const p = r.pontos.find((q) => q.no.id === id);
      if (!p) return;
      const v = vista.current;
      v.mexida = true;
      v.zoom = Math.max(v.zoom, 0.9);
      v.x = c.clientWidth / 2 - p.x * v.zoom;
      v.y = c.clientHeight / 2 - p.y * v.zoom;
      pedir();
    };

    let largura = c.clientWidth;
    const medir = () => {
      const dpr = devicePixelRatio || 1;
      // A janela mudou bastante de tamanho: o enquadramento de antes não serve mais.
      if (Math.abs(c.clientWidth - largura) > 120) vista.current.mexida = false;
      largura = c.clientWidth;
      c.width = c.clientWidth * dpr;
      c.height = c.clientHeight * dpr;
      pedir();
    };
    const olho = new ResizeObserver(medir);
    olho.observe(c);
    // Trocou o tema: as cores são outras.
    const tema = new MutationObserver(pedir);
    tema.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

    const onde = (e: PointerEvent | WheelEvent) => {
      const b = c.getBoundingClientRect();
      return { x: e.clientX - b.left, y: e.clientY - b.top };
    };
    const embaixo = (x: number, y: number) => {
      const v = vista.current;
      let melhor: number | null = null;
      let perto = 14;
      r.pontos.forEach((p, i) => {
        const d = Math.hypot(p.x * v.zoom + v.x - x, p.y * v.zoom + v.y - y) - p.raio;
        if (d < perto) [perto, melhor] = [d, i];
      });
      return melhor;
    };
    const aproximar = (x: number, y: number, vezes: number) => {
      const v = vista.current;
      const zoom = Math.max(0.12, Math.min(5, v.zoom * vezes));
      v.x = x - ((x - v.x) / v.zoom) * zoom;
      v.y = y - ((y - v.y) / v.zoom) * zoom;
      v.zoom = zoom;
      v.mexida = true;
      pedir();
    };
    const roda = (e: WheelEvent) => {
      e.preventDefault();
      const { x, y } = onde(e);
      aproximar(x, y, Math.exp(-e.deltaY * 0.0015));
    };
    const desce = (e: PointerEvent) => {
      const { x, y } = onde(e);
      c.setPointerCapture(e.pointerId);
      dedos.set(e.pointerId, { x, y });
      arrasto = { ponto: dedos.size === 1 ? embaixo(x, y) : null, x, y, andou: dedos.size > 1 };
    };
    const move = (e: PointerEvent) => {
      const { x, y } = onde(e);
      if (dedos.size === 2 && dedos.has(e.pointerId)) {
        const outro = [...dedos].find(([id]) => id !== e.pointerId)![1];
        const meu = dedos.get(e.pointerId)!;
        aproximar((x + outro.x) / 2, (y + outro.y) / 2, Math.hypot(x - outro.x, y - outro.y) / Math.max(1, Math.hypot(meu.x - outro.x, meu.y - outro.y)));
        dedos.set(e.pointerId, { x, y });
        return;
      }
      if (!arrasto) {
        const i = embaixo(x, y);
        c.style.cursor = i === null ? 'grab' : 'pointer';
        if (i !== sobre.current) {
          sobre.current = i;
          pedir();
        }
        return;
      }
      if (!arrasto.andou && Math.hypot(x - arrasto.x, y - arrasto.y) < 4) return;
      const v = vista.current;
      v.mexida = true;
      if (arrasto.ponto !== null) {
        const p = r.pontos[arrasto.ponto];
        p.x = (x - v.x) / v.zoom;
        p.y = (y - v.y) / v.zoom;
        r.calor = Math.max(r.calor, 0.3);
        andando = true;
      } else {
        v.x += x - arrasto.x;
        v.y += y - arrasto.y;
      }
      arrasto = { ...arrasto, x, y, andou: true };
      pedir();
    };
    const solta = (e: PointerEvent) => {
      dedos.delete(e.pointerId);
      if (arrasto && !arrasto.andou && e.type === 'pointerup') {
        definirEscolhido(arrasto.ponto === null ? null : r.pontos[arrasto.ponto].no.id);
      }
      arrasto = null;
      pedir();
    };
    const sai = () => {
      if (sobre.current !== null) {
        sobre.current = null;
        pedir();
      }
    };
    c.addEventListener('wheel', roda, { passive: false });
    c.addEventListener('pointerdown', desce);
    c.addEventListener('pointermove', move);
    c.addEventListener('pointerup', solta);
    c.addEventListener('pointercancel', solta);
    c.addEventListener('pointerleave', sai);
    medir();
    return () => {
      cancelAnimationFrame(quadro);
      olho.disconnect();
      tema.disconnect();
      sobre.current = null;
      c.removeEventListener('wheel', roda);
      c.removeEventListener('pointerdown', desce);
      c.removeEventListener('pointermove', move);
      c.removeEventListener('pointerup', solta);
      c.removeEventListener('pointercancel', solta);
      c.removeEventListener('pointerleave', sai);
    };
  }, [nos, lida]);

  // O desenho lê estes por fora do React, pra um clique não refazer a rede.
  const escolhidoAgora = useRef<string | null>(null);
  const achadosAgora = useRef<Set<string> | null>(null);
  escolhidoAgora.current = escolhido;
  achadosAgora.current = achados;
  useEffect(() => redesenhar.current(), [escolhido, achados]);

  const no = lida?.nos.find((n) => n.id === escolhido);
  const porId = useMemo(() => new Map(lida?.nos.map((n) => [n.id, n])), [lida]);
  const ir = (id: string) => {
    definirEscolhido(id);
    centrar.current(id);
  };
  const vizinhos = no
    ? lida!.ligacoes.flatMap((l) => (l.de === no.id ? [{ n: porId.get(l.para)!, tipo: l.tipo }] : l.para === no.id ? [{ n: porId.get(l.de)!, tipo: l.tipo }] : []))
    : [];

  const decidir = async (id: string, arrumar: boolean) => {
    const falha = await arrumarRede(id, arrumar);
    definirErro(falha ?? '');
    await carregar();
  };

  const botaoNo = (n: NoRede, extra = '') => (
    <li key={n.id + extra}>
      <button type="button" onClick={() => ir(n.id)} className="flex items-baseline w-full text-left text-text-primary hover:bg-[var(--mem-hover)]" style={{ gap: 8, padding: '5px 8px', marginInline: -8, borderRadius: 'var(--vn-sb-item-raio)', fontSize: 'var(--cfg-dica)' }}>
        <Marca tipo={n.tipo} />
        <span className="min-w-0">{curto(n.nome, 90)}{extra && <span className="text-text-secondary"> · {extra}</span>}</span>
      </button>
    </li>
  );

  if (lida === undefined) return <p className="text-text-secondary text-center" style={DICA}>Montando a rede…</p>;
  if (lida === null) return <p className="text-text-secondary text-center" style={DICA}>Não consegui ler a rede agora.</p>;
  if (!lida.nos.length) {
    return (
      <p className="text-text-secondary text-center" style={{ ...DICA, marginTop: 40, paddingInline: 'var(--vn-tela-px)' }}>
        A rede nasce do que o Solis aprende com você. Converse com ele ou adicione um arquivo em Fontes.
      </p>
    );
  }

  return (
    <div className="flex-1 min-h-0 flex max-md:flex-col">
      <div className="relative flex-1 min-w-0 min-h-0">
        <canvas ref={tela} role="img" aria-label={`Rede com ${nos.length} pontos. As ligações de cada um estão no painel ao lado.`} className="absolute inset-0 w-full h-full" style={{ touchAction: 'none' }} />
        <div className="absolute bg-canvas" style={{ left: 16, top: 4 }}>
          <Botao
            onClick={() => {
              vista.current.mexida = false;
              redesenhar.current();
            }}
          >
            Ver tudo
          </Botao>
        </div>
        <div className="absolute flex flex-wrap" style={{ left: 16, right: 16, bottom: 12, gap: '4px 6px' }} role="group" aria-label="O que aparece na rede">
          {TIPOS.filter((t) => contagem.get(t.tipo)).map((t) => {
            const some = escondidos.includes(t.tipo);
            return (
              <button
                key={t.tipo}
                type="button"
                aria-pressed={!some}
                title={some ? 'Mostrar' : 'Esconder'}
                onClick={() => definirEscondidos((e) => (some ? e.filter((x) => x !== t.tipo) : [...e, t.tipo]))}
                className={`flex items-center text-text-secondary hover:text-text-primary bg-canvas ${some ? 'opacity-50 line-through' : ''}`}
                style={{ gap: 6, padding: '3px 8px', borderRadius: 'var(--vn-sb-item-raio)', fontSize: 13 }}
              >
                <Marca tipo={t.tipo} />
                {contagem.get(t.tipo) === 1 ? t.um : t.varios} {contagem.get(t.tipo)}
              </button>
            );
          })}
        </div>
      </div>

      <aside aria-label="Detalhes" className={`rede-painel ${!no && !achados && !arrumando ? 'rede-painel-quieto' : ''} shrink-0 overflow-y-auto border-divider`} style={{ padding: '4px 20px 20px' }}>
        {achados ? (
          <>
            <h2 className="text-text-secondary" style={{ ...DICA, marginBottom: 6 }}>{achados.size === 1 ? '1 achado' : `${achados.size} achados`}</h2>
            <ul>{nos.filter((n) => achados.has(n.id)).slice(0, LISTA_MAX).map((n) => botaoNo(n))}</ul>
          </>
        ) : null}
        {no && (
          <section style={{ marginTop: achados ? 20 : 0 }}>
            <div className="flex items-center justify-between text-text-secondary" style={DICA}>
              <span>{TIPOS.find((t) => t.tipo === no.tipo)!.um}{no.quando ? ` · ${quando(no.quando)}` : ''}{no.privado ? ' · privado' : ''}</span>
              <button type="button" onClick={() => definirEscolhido(null)} className="hover:text-text-primary">Fechar</button>
            </div>
            <p className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)', marginTop: 6, overflowWrap: 'anywhere' }}>{no.nome}</p>
            {no.tipo === 'conversa' && no.conversa != null && (
              <div style={{ marginTop: 10 }}><Botao tipo="destaque" onClick={() => aoAbrirConversa(no.conversa!)}>Abrir a conversa</Botao></div>
            )}
            {vizinhos.length > 0 && <h2 className="text-text-secondary" style={{ ...DICA, margin: '18px 0 6px' }}>Ligado a</h2>}
            <ul>{vizinhos.slice(0, LISTA_MAX).map(({ n, tipo }) => botaoNo(n, tipo === 'parecida' ? 'parecido' : ''))}</ul>
            {vizinhos.length > LISTA_MAX && <p className="text-text-secondary" style={DICA}>E mais {vizinhos.length - LISTA_MAX}.</p>}
          </section>
        )}
        {!no && !achados && (
          <section>
            <div className="flex items-center justify-between">
              <h2 className="text-text-primary" style={{ fontSize: 'var(--mem-item-texto)' }}>Bibliotecário</h2>
              <button
                type="button" aria-expanded={arrumando} onClick={() => definirArrumando(!arrumando)}
                className="rede-abrir text-accent" style={{ ...DICA, minHeight: 44, paddingInline: 8, marginBlock: -10 }}
              >
                {arrumando ? 'Fechar' : lida.propostas.length ? `Ver ${lida.propostas.length} pra arrumar` : 'Ver'}
              </button>
            </div>
            <div className="rede-arrumar">
            <p className="text-text-secondary" style={{ ...DICA, marginTop: 4 }}>
              {lida.propostas.length ? 'O que dá pra arrumar na memória. Nada muda sem o seu clique.' : 'Tudo arrumado: nada repetido, nem tema em dobro.'}
            </p>
            {erro && <p role="alert" className="text-[var(--erro)]" style={DICA}>{erro}</p>}
            <ul>
              {lida.propostas.map((p) => (
                <li key={p.id} className="border-t border-divider" style={{ marginTop: 12, paddingTop: 12 }}>
                  <p className="text-text-primary" style={{ ...DICA, overflowWrap: 'anywhere' }}>{p.texto}</p>
                  <div className="flex" style={{ gap: 4, marginTop: 8 }}>
                    <Botao tipo="destaque" onClick={() => void decidir(p.id, true)}>
                      {p.tipo === 'temas' ? `Usar "${curto(p.fica!, 14)}"` : p.tipo === 'repetidas' ? 'Ficar com a nova' : `Pôr em ${curto(p.tema!, 14)}`}
                    </Botao>
                    <Botao onClick={() => void decidir(p.id, false)}>Deixar assim</Botao>
                  </div>
                </li>
              ))}
            </ul>
            {!lida.com_sentido && (
              <p className="text-text-secondary" style={{ ...DICA, marginTop: 16 }}>
                As ligações por sentido aparecem quando o Ollama indexar as memórias.
              </p>
            )}
            </div>
          </section>
        )}
      </aside>
    </div>
  );
}
