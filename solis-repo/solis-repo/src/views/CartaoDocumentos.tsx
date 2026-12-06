import { useEffect, useRef, useState } from 'react';
import { Botao } from '../components/Controles';
import {
  lerDocumentos,
  prepararDocumentos,
  prepararLibreOffice,
  type EstadoDocumentos,
  type EstadoLibreOffice,
} from '../servidor';

/** Configurações → Documentos: o Claude cria Word, Excel, PowerPoint e PDF de
 *  verdade pelas skills da conta do claude.ai; as bibliotecas que elas usam
 *  ficam numa pasta só do Solis (backend/solis/documentos.py). E o LibreOffice
 *  (backend/solis/escritorio.py, 06/12/2026): converter e recalcular, pra
 *  qualquer cérebro; baixa sozinho no primeiro pedido, e aqui dá pra adiantar.
 *
 *  Aprovado pelo Matheus em 13/11/2026 — desenho próprio (13/11/2026): o cartão e as linhas do de
 *  Cérebros (layout.configuracoes.cerebros), com o botão da edição da Memória
 *  (layout.configuracoes.cerebros._documentos). A linha do LibreOffice segue a mesma moldura. */

const FASE: Record<NonNullable<EstadoLibreOffice['preparando']>['fase'], string> = {
  procurando: 'Procurando a versão mais nova no site oficial…',
  baixando: 'Baixando',
  extraindo: 'Extraindo na pasta do Solis… uns 2 minutos.',
  aquecendo: 'Preparando o primeiro uso…',
};

function textoLibreOffice(lo: EstadoLibreOffice): string {
  if (lo.preparando) {
    const { fase, feito, total } = lo.preparando;
    if (fase === 'baixando') {
      const mb = (n: number) => Math.round(n / 2 ** 20);
      return total ? `Baixando… ${mb(feito)} de ${mb(total)} MB.` : `Baixando… ${mb(feito)} MB.`;
    }
    return FASE[fase];
  }
  if (lo.pronto && lo.onde === 'sistema') return 'Pronto: o LibreOffice instalado no PC.';
  if (lo.pronto) return `Pronto${lo.versao ? ` (versão ${lo.versao})` : ''}, numa pasta só do Solis.`;
  if (!lo.pode_preparar) return 'Não está instalado aqui.';
  return 'Converte pra PDF e recalcula planilhas, com qualquer cérebro. Vem sozinho no primeiro pedido (uns 360 MB do site oficial, 1,2 GB na pasta do Solis); dá pra adiantar.';
}

export function CartaoDocumentos() {
  // undefined = lendo; null = servidor fora.
  const [estado, definirEstado] = useState<EstadoDocumentos | null | undefined>(undefined);
  const [preparando, definirPreparando] = useState(false);
  const [erro, definirErro] = useState<string | null>(null);
  const [erroLo, definirErroLo] = useState<string | null>(null);
  const relogio = useRef<number | null>(null);

  const ler = () => void lerDocumentos().then(definirEstado);
  useEffect(ler, []);

  // Enquanto o LibreOffice baixa, lê de novo a cada segundo e meio.
  const baixando = Boolean(estado?.libreoffice?.preparando);
  useEffect(() => {
    if (!baixando) return;
    relogio.current = window.setInterval(ler, 1500);
    return () => {
      if (relogio.current) window.clearInterval(relogio.current);
    };
  }, [baixando]);

  const preparar = async () => {
    definirPreparando(true);
    definirErro(null);
    const r = await prepararDocumentos();
    definirPreparando(false);
    if ('erro' in r) definirErro(r.erro);
    else definirEstado(r);
  };

  const adiantarLibreOffice = async () => {
    definirErroLo(null);
    const r = await prepararLibreOffice();
    if ('erro' in r) definirErroLo(r.erro);
    ler();
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)', gap: 'var(--cer-controles-gap)' } as const;
  const lo = estado?.libreoffice;

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Documentos</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        O Claude cria Word, Excel, PowerPoint e PDF de verdade, com as skills da sua conta do claude.ai. O arquivo
        aparece embaixo da resposta, pra abrir.
      </p>

      <div className="flex items-center justify-between border-t border-divider" style={linha}>
        <div className="min-w-0">
          <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>
            Bibliotecas dos documentos
          </div>
          <div className="text-text-secondary" style={dica}>
            {estado === undefined && 'Vendo…'}
            {estado === null && 'Servidor do Solis desligado. Iniciar com npm run backend.'}
            {estado?.pronto && 'Prontas, numa pasta só do Solis (cerca de 105 MB).'}
            {estado && !estado.pronto && !preparando &&
              `Faltam: ${estado.falta.join(', ')}. Preparar baixa cerca de 105 MB do npm e do PyPI, numa pasta só do Solis.`}
            {preparando && 'Baixando e instalando… leva um ou dois minutos.'}
          </div>
          {erro && (
            <div className="text-[var(--erro)]" style={dica}>
              Não deu: {erro}
            </div>
          )}
        </div>
        {estado && (
          <div className="shrink-0">
            <Botao tipo={estado.pronto ? 'texto' : 'destaque'} onClick={preparar} disabled={preparando}>
              {preparando ? 'Preparando…' : estado.pronto ? 'Preparar de novo' : 'Preparar'}
            </Botao>
          </div>
        )}
      </div>

      {lo && (
        <div className="flex items-center justify-between border-t border-divider" style={linha}>
          <div className="min-w-0">
            <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>
              LibreOffice
            </div>
            <div className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }} aria-live="polite">
              {textoLibreOffice(lo)}
            </div>
            {(erroLo || (lo.erro && !lo.preparando && !lo.pronto)) && (
              <div className="text-[var(--erro)]" style={dica}>
                Não deu: {erroLo || lo.erro}
              </div>
            )}
          </div>
          {!lo.pronto && lo.pode_preparar && (
            <div className="shrink-0">
              <Botao tipo="texto" onClick={adiantarLibreOffice} disabled={Boolean(lo.preparando)}>
                {lo.preparando ? 'Baixando…' : 'Baixar agora'}
              </Botao>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
