import { useEffect, useState } from 'react';
import { Icone, type NomeIcone } from '../components/icons';
import { LinhaColuna, TelaColuna } from '../components/TelaNova';
import { lerFerramentas, lerPecas, tirarPeca, type FerramentaSolis, type Peca } from '../servidor';
import { Acao } from './CartaoAgendadas';
import { abrirAbaConfiguracoes } from './Configuracoes';
import { LinhaArquivos, Registro, useArquivos } from './FerramentaArquivos';

/** Ferramentas — o que o Solis faz, do que cada coisa precisa e se funciona agora.
 *
 *  Até 28/12/2026 só a linha Arquivos era de verdade: as outras eram interruptores de
 *  exemplo da referência 14, que não ligavam nada. Agora cada linha vem do servidor
 *  (backend/solis/selos.py), com o estado de verdade e os selos de requisito
 *  (docs/IDEIAS.md): onde roda, quanto pesa, quanto custa. Aberta, explica como funciona.
 *
 *  Os ajustes moram em Configurações: aqui se vê e se chega lá, sem um segundo
 *  interruptor pra mesma coisa. A moldura é a do visual novo aprovado. */

const MIUDO = { fontSize: 'var(--mem-origem)', lineHeight: 1.5 } as const;

function Linha({ f, aberta, aoAbrir, aoIrConfigurar }: {
  f: FerramentaSolis;
  aberta: boolean;
  aoAbrir: () => void;
  aoIrConfigurar: () => void;
}) {
  return (
    <div>
      <LinhaColuna aoClicar={aoAbrir} rotulo={`${f.nome}: ${f.pronta ? 'funciona agora' : f.falta}`}>
        <div className="flex items-start gap-xl">
          <span className="text-text-secondary shrink-0 flex items-center" style={{ height: 'var(--vn-ajuste-h)' }}>
            <Icone nome={f.icone as NomeIcone} tamanho={26} />
          </span>
          <div className="flex-1 min-w-0">
            <div className="flex flex-wrap items-baseline justify-between" style={{ columnGap: 12 }}>
              <span className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>{f.nome}</span>
              <span className={f.pronta ? 'text-text-secondary' : 'text-[var(--erro)]'} style={MIUDO}>{f.pronta ? 'Funciona agora' : f.falta}</span>
            </div>
            <div className="text-text-secondary" style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}>{f.faz}</div>
            <div className="text-text-secondary" style={{ fontSize: 'var(--et-chip-texto)', marginTop: 6 }}>{f.selos.join(' · ')}</div>
          </div>
        </div>
      </LinhaColuna>
      {aberta && (
        <div style={{ paddingBlock: 'var(--mem-item-pad-y)', paddingLeft: 'calc(26px + var(--space-xl, 32px))' }}>
          <p className="text-text-primary" style={{ ...MIUDO, textWrap: 'pretty' }}>{f.como}</p>
          {f.onde && (
            <button
              type="button" className="text-accent hover:underline" style={{ ...MIUDO, marginTop: 8 }}
              onClick={() => {
                abrirAbaConfiguracoes(f.onde!);
                aoIrConfigurar();
              }}
            >
              Resolver em Configurações
            </button>
          )}
        </div>
      )}
    </div>
  );
}

/** Uma função que o Solis criou pra si, aprovada por ele (backend/solis/oficina.py). */
function LinhaPeca({ p, aoTirar }: { p: Peca; aoTirar: () => void }) {
  const [tirando, definirTirando] = useState(false);
  return (
    <LinhaColuna fixa>
      <div className="flex flex-wrap items-baseline justify-between" style={{ columnGap: 12 }}>
        <span className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>{p.nome}</span>
        <span className="text-text-secondary" style={MIUDO}>{p.mexe.length ? 'Pede aprovação a cada uso' : 'Só calcula'}</span>
      </div>
      <div className="text-text-secondary" style={{ ...MIUDO, marginTop: 'var(--mem-origem-top)' }}>{p.descricao}</div>
      <div className="flex flex-wrap items-baseline" style={{ columnGap: 'var(--agd-acoes-gap)', marginTop: 6 }}>
        <span className="text-text-secondary" style={{ fontSize: 'var(--et-chip-texto)' }}>
          {['Criada pelo Solis', ...(p.mexe.length ? [`Mexe com ${p.mexe.join(', ')}`] : [])].join(' · ')}
        </span>
        {tirando ? (
          <>
            <Acao perigo onClick={() => void tirarPeca(p.nome).then(aoTirar)}>Desinstalar mesmo</Acao>
            <Acao onClick={() => definirTirando(false)}>Cancelar</Acao>
          </>
        ) : (
          <Acao onClick={() => definirTirando(true)}>Desinstalar</Acao>
        )}
      </div>
    </LinhaColuna>
  );
}

export function Ferramentas({ aoIrConfigurar }: { aoIrConfigurar: () => void }) {
  const arquivos = useArquivos();
  const [lista, definirLista] = useState<FerramentaSolis[] | null | undefined>(undefined);
  const [aberta, definirAberta] = useState<string | null>(null);
  const [pecas, definirPecas] = useState<Peca[]>([]);
  useEffect(() => {
    void lerPecas().then(definirPecas);
    void lerFerramentas().then(definirLista);
  }, []);
  const prontas = lista?.filter((f) => f.pronta).length ?? 0;
  return (
    <TelaColuna
      titulo="Ferramentas"
      subtitulo={lista ? `${prontas} de ${lista.length} funcionando agora. Toque numa pra ver como funciona` : lista === null ? 'Servidor do Solis desligado' : ''}
    >
      <LinhaArquivos estado={arquivos.estado} aoMudar={arquivos.definirEstado} />
      {lista?.map((f) => (
        <Linha key={f.id} f={f} aberta={aberta === f.id} aoAbrir={() => definirAberta((x) => (x === f.id ? null : f.id))} aoIrConfigurar={aoIrConfigurar} />
      ))}
      {pecas.map((p) => <LinhaPeca key={p.nome} p={p} aoTirar={() => void lerPecas().then(definirPecas)} />)}
      <Registro acoes={arquivos.registro} />
    </TelaColuna>
  );
}
