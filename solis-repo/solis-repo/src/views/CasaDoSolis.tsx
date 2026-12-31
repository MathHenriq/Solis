import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { lerServidorDoPC, naCasa, recomecarAsTelas, type AcaoDaCasa, type ServidorDoPC } from '../servidor';

/** Onde o Solis mora (backend/solis/casa.py, 31/12/2026): neste PC ou na nuvem, com tudo. Dentro do cartão do Servidor.
 *  PROVISÓRIO: desenho próprio, no molde do cartão em volta. */

const HORA = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
const tamanho = (bytes: number) => `${Math.max(1, Math.round(bytes / 1048576))} MB`;

const NOMES: [string, string, string][] = [
  ['conversas', 'conversa', 'conversas'],
  ['mensagens', 'mensagem', 'mensagens'],
  ['memorias', 'memória', 'memórias'],
  ['tarefas', 'tarefa', 'tarefas'],
  ['compromissos', 'compromisso', 'compromissos'],
  ['lancamentos', 'gasto', 'gastos'],
  ['treino', 'registro do treino', 'registros do treino'],
  ['documentos', 'documento', 'documentos'],
];

function contado(linhas: Record<string, number>): string {
  const partes = NOMES.filter(([t]) => linhas[t]).map(([t, um, varios]) => `${linhas[t]} ${linhas[t] === 1 ? um : varios}`);
  return partes.length > 1 ? `${partes.slice(0, -1).join(', ')} e ${partes[partes.length - 1]}` : (partes[0] ?? 'o banco vazio');
}

/** O que a ação pede antes de fazer, e o que acontece se ele disser sim. */
const CONFIRMAR: Partial<Record<AcaoDaCasa, { texto: string; sim: string }>> = {
  mudar: {
    texto:
      'Vai tudo: conversas, memórias, agenda, gastos, treino, agentes, arquivos e as chaves das IAs, trancado com a senha do servidor. Durante a mudança, nada novo é anotado. O que está neste PC não é apagado.',
    sim: 'Levar tudo',
  },
  voltar: {
    texto: 'Tudo que está na nuvem vem pra este PC, e o celular fica sem o Solis até você mudar de novo. Com a nuvem fora do ar, volta com a última cópia.',
    sim: 'Voltar pro PC',
  },
  restaurar: {
    texto: 'A última cópia vai pro servidor cujo endereço está guardado aqui embaixo. Use se a máquina da nuvem sumiu e você montou outra.',
    sim: 'Restaurar a cópia',
  },
};

/** O andamento mora fora do componente: a mudança refaz as telas (a casa é outra), e na volta o servidor do PC reinicia. */
type Andamento = {
  fazendo: AcaoDaCasa | null;
  recado: { texto: string; erro?: boolean } | null;
  /** Ia trocar um Solis que já está lá: o motivo, e qual ação repetir com o sim dele. */
  jaTem: { acao: AcaoDaCasa; motivo: string } | null;
};
let andamento: Andamento = { fazendo: null, recado: null, jaTem: null };
const ouvintes = new Set<() => void>();
const anotar = (novo: Partial<Andamento>) => {
  andamento = { ...andamento, ...novo };
  ouvintes.forEach((o) => o());
};
const ouvir = (o: () => void) => {
  ouvintes.add(o);
  return () => void ouvintes.delete(o);
};

export function CasaDoSolis({ estado, aoMudar }: { estado: ServidorDoPC; aoMudar: (s: ServidorDoPC) => void }) {
  const [perguntando, definirPerguntando] = useState<AcaoDaCasa | null>(null);
  const { fazendo, recado, jaTem } = useSyncExternalStore(ouvir, () => andamento);
  const mudou = useRef(aoMudar);
  mudou.current = aoMudar;

  // Os passos da mudança, enquanto ela anda (mesmo que ele tenha saído da tela e voltado).
  const andando = fazendo !== null || estado.mudanca.etapa !== null;
  useEffect(() => {
    if (!andando) return;
    const de = setInterval(() => void lerServidorDoPC().then((s) => s && mudou.current(s)), 1200);
    return () => clearInterval(de);
  }, [andando]);

  const fazer = async (acao: AcaoDaCasa, deNovo = false) => {
    definirPerguntando(null);
    anotar({ fazendo: acao, recado: null, jaTem: null });
    const r = await naCasa(acao, deNovo);
    if (!r.ok) {
      const agora = await lerServidorDoPC();
      if (agora) mudou.current(agora);
      return anotar(r.jaTem ? { fazendo: null, jaTem: { acao, motivo: r.motivo } } : { fazendo: null, recado: { texto: r.motivo, erro: true } });
    }
    if (acao === 'voltar') {
      // O Solis do PC reinicia com o banco que chegou: espera ele cair e voltar.
      await new Promise((pronto) => setTimeout(pronto, 2500));
      for (let vez = 0; vez < 40 && !(await lerServidorDoPC()); vez++) await new Promise((pronto) => setTimeout(pronto, 1000));
    }
    mudou.current((await lerServidorDoPC()) ?? r.estado);
    if (acao !== 'copiar') recomecarAsTelas();
    anotar({
      fazendo: null,
      recado: { texto: { mudar: 'Pronto. O Solis mora na nuvem.', 'morar-la': 'Pronto. O Solis mora na nuvem de novo.', voltar: 'Pronto. O Solis mora neste PC.', restaurar: 'Pronto. A nuvem está como na cópia.', copiar: 'Cópia guardada.' }[acao] },
    });
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' } as const;
  const botao = { padding: '8px 14px', borderRadius: 10, fontSize: 'var(--cfg-dica)' } as const;
  const classe = 'border border-[var(--vn-caixa-borda)] text-text-primary hover:bg-[var(--mem-hover)] disabled:opacity-50';
  const nuvem = estado.casa === 'nuvem';
  const pronto = !!estado.endereco && estado.tem_senha;
  const feito = estado.mudanca.feito;

  const Botao = ({ acao, texto, desligado }: { acao: AcaoDaCasa; texto: string; desligado?: boolean }) => (
    <button
      type="button"
      className={classe}
      style={botao}
      disabled={andando || desligado}
      onClick={() => (CONFIRMAR[acao] ? definirPerguntando(acao) : void fazer(acao))}
    >
      {texto}
    </button>
  );

  return (
    <div className="border-t border-divider" style={{ marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' }}>
      <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>
        {nuvem ? 'O Solis mora na nuvem' : 'O Solis mora neste PC'}
      </div>
      <div className="text-text-secondary" style={dica}>
        {nuvem
          ? 'Este app, o celular e qualquer navegador abrem o mesmo Solis, com o PC ligado ou não. Aqui no PC ficam só o microfone, a tela e as pastas.'
          : pronto
            ? 'Na nuvem, ele abre do celular ou de qualquer lugar com tudo que tem aqui, e este app passa a ser só mais uma porta.'
            : 'Guarde o endereço e a senha do servidor aqui embaixo pra poder levar tudo pra nuvem.'}
      </div>
      {nuvem && (
        <div className="text-text-secondary" style={dica}>
          {estado.copia
            ? `Última cópia neste PC: ${HORA.format(new Date(estado.copia.quando))}, ${tamanho(estado.copia.tamanho)}. Uma por dia, as 7 últimas ficam. Quem abre ela é a senha do servidor: guarde a senha fora deste PC também.`
            : 'A primeira cópia de segurança vem sozinha em um minuto.'}
        </div>
      )}
      {nuvem && estado.nuvem_fora && (
        <div className="text-[var(--erro)]" role="alert" style={dica}>{estado.nuvem_fora}</div>
      )}

      {andando ? (
        <div className="text-text-primary" role="status" style={dica}>
          {estado.mudanca.etapa ?? (fazendo === 'copiar' ? 'Copiando' : 'Terminando')}…
        </div>
      ) : jaTem ? (
        <>
          <div className="text-text-primary" role="alert" style={dica}>{jaTem.motivo}</div>
          <div className="flex items-center" style={{ gap: 10, marginTop: 10, flexWrap: 'wrap' }}>
            {jaTem.acao === 'mudar' && (
              <button type="button" className={classe} style={botao} onClick={() => void fazer('morar-la')}>Só voltar a morar lá</button>
            )}
            <button type="button" className={classe} style={botao} onClick={() => void fazer(jaTem.acao, true)}>Trocar o que está lá</button>
            <button type="button" className={classe} style={botao} onClick={() => anotar({ jaTem: null })}>Cancelar</button>
          </div>
        </>
      ) : perguntando ? (
        <>
          <div className="text-text-primary" style={dica}>{CONFIRMAR[perguntando]!.texto}</div>
          <div className="flex items-center" style={{ gap: 10, marginTop: 10, flexWrap: 'wrap' }}>
            <button type="button" className={classe} style={botao} onClick={() => void fazer(perguntando)}>{CONFIRMAR[perguntando]!.sim}</button>
            <button type="button" className={classe} style={botao} onClick={() => definirPerguntando(null)}>Cancelar</button>
          </div>
        </>
      ) : (
        <div className="flex items-center" style={{ gap: 10, marginTop: 10, flexWrap: 'wrap' }}>
          {nuvem ? (
            <>
              <Botao acao="copiar" texto="Copiar agora" />
              <Botao acao="voltar" texto="Voltar a morar neste PC" />
              {estado.copia && <Botao acao="restaurar" texto="Restaurar a cópia na nuvem" />}
            </>
          ) : (
            <Botao acao="mudar" texto="Levar tudo pra nuvem" desligado={!pronto} />
          )}
        </div>
      )}

      {recado && !andando && (
        <div className={recado.erro ? 'text-[var(--erro)]' : 'text-text-secondary'} role={recado.erro ? 'alert' : 'status'} style={dica}>{recado.texto}</div>
      )}
      {nuvem && feito && !andando && (
        <div className="text-text-secondary" style={dica}>
          Mudou em {HORA.format(new Date(feito.quando))}, com {contado(feito.linhas)}, {tamanho(feito.tamanho)} no total.
          {feito.fora.length > 0 && ` Ficaram só neste PC, por terem mais de 50 MB: ${feito.fora.map((f) => f.split('/').pop()).join(', ')}.`}
          {feito.nao_abriram > 0 && ` ${feito.nao_abriram} coisas seladas já não abriam neste PC, e foram como estavam.`}
        </div>
      )}
    </div>
  );
}
