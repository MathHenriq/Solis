import { useEffect, useState } from 'react';
import { Botao, Interruptor } from '../components/Controles';
import { FormularioDeLigar, type Campo } from '../components/FormularioDeLigar';
import { diario, whatsapp, type EstadoDiario, type EstadoWhatsapp } from '../servidor';

/** Configurações → Celular e servidor → WhatsApp (backend/solis/whatsapp.py, 31/12/2026): o Solis manda
 *  mensagem no WhatsApp dele, pela API oficial da Meta. Ligar é uma vez só: os passos na Meta são dele
 *  (a conta é dele), e o Solis confere cada campo antes de guardar. O resumo do dia (diario.py) mora aqui porque é por
 *  aqui que ele chega.
 *  PROVISÓRIO: desenho próprio no molde do cartão Avisos no celular. */

const PASSOS: { texto: string; site?: string; nome?: string }[] = [
  { texto: 'Crie um app na Meta com o caso de uso do WhatsApp. Ela já dá um número de teste, grátis.', site: 'https://developers.facebook.com/apps', nome: 'Abrir a Meta' },
  { texto: 'No app, abra WhatsApp → API Setup. Em "To", adicione o seu número e digite o código que chegar no seu WhatsApp.' },
  { texto: 'Na mesma página, copie o Phone number ID e o WhatsApp Business Account ID.' },
  {
    texto:
      'Crie a chave que não vence: um usuário do sistema com acesso ao app e à conta do WhatsApp, e as permissões whatsapp_business_messaging e whatsapp_business_management.',
    site: 'https://business.facebook.com/settings/system-users',
    nome: 'Abrir os usuários do sistema',
  },
];

const CAMPOS: Campo[] = [
  ['telefone', 'Phone number ID', 'text'],
  ['conta', 'WhatsApp Business Account ID', 'text'],
  ['chave', 'A chave (token)', 'password'],
  ['numero', 'O seu WhatsApp, com DDD', 'tel'],
];
// Já ligado, dá pra trocar só uma parte: a chave que venceu, ou o número que manda (o de teste por um só do Solis).
const PARTES: Record<'chave' | 'manda', string[]> = { chave: ['chave'], manda: ['telefone', 'conta'] };

const MODELO: Record<string, string> = {
  APPROVED: '',
  REJECTED: 'A Meta recusou o modelo de mensagem do Solis. No painel dela aparece o motivo.',
  PAUSED: 'A Meta pausou o modelo de mensagem do Solis.',
  DISABLED: 'A Meta desativou o modelo de mensagem do Solis.',
};

export function CartaoWhatsapp() {
  const [estado, definirEstado] = useState<EstadoWhatsapp | null | undefined>(undefined);
  const [abrindo, definirAbrindo] = useState(false);
  const [ocupado, definirOcupado] = useState(false);
  const [parte, definirParte] = useState<keyof typeof PARTES | null>(null);
  const [doDia, definirDoDia] = useState<EstadoDiario | null>(null);
  const [testou, definirTestou] = useState(false);
  const [recado, definirRecado] = useState<{ texto: string; erro?: boolean } | null>(null);

  useEffect(() => {
    void whatsapp('GET').then((r) => definirEstado(r.estado));
    void diario('GET').then((r) => definirDoDia(r.estado));
  }, []);

  const pedir = async (...args: Parameters<typeof whatsapp>) => {
    definirOcupado(true);
    definirRecado(null);
    const r = await whatsapp(...args);
    definirOcupado(false);
    if (r.estado) definirEstado(r.estado);
    if (r.motivo) definirRecado({ texto: r.motivo, erro: true });
    return r.motivo ? null : r.estado;
  };

  const ligar = async (campos: Record<string, string>) => {
    if (!(await pedir('POST', '', campos))) return;
    definirAbrindo(false);
    definirParte(null);
    definirRecado({ texto: 'Ligado. Mande um teste pra ver se chega.' });
  };

  const testar = async (outra = false) => {
    const r = await pedir('POST', `/testar${outra ? '?outra=true' : ''}`);
    definirTestou(!!r);
    if (r) definirRecado({ texto: `A Meta aceitou a mensagem${r.em_ingles ? ' (a de teste dela, em inglês: "Hello World")' : ''}. Chegou no seu WhatsApp?` });
  };

  const mudarDoDia = async (...args: Parameters<typeof diario>) => {
    definirOcupado(true);
    definirRecado(null);
    const r = await diario(...args);
    definirOcupado(false);
    if (r.estado) definirDoDia(r.estado);
    if (args[0] === 'POST') void whatsapp('GET').then((w) => w.estado && definirEstado(w.estado)); // a contagem do mês mudou
    if (r.motivo) definirRecado({ texto: r.motivo, erro: true });
    else if (r.estado?.mensagens) definirRecado({ texto: `Mandei o resumo das últimas 24 horas, em ${r.estado.mensagens} ${r.estado.mensagens === 1 ? 'mensagem' : 'mensagens'}.` });
  };

  const trocar = (qual: string, liga: boolean) =>
    void pedir('PUT', '', { escolhidos: liga ? [...(estado?.escolhidos ?? []), qual] : (estado?.escolhidos ?? []).filter((q) => q !== qual) });

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;
  const botoes = { gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' } as const;
  const modelo = estado?.ligado ? (MODELO[estado.modelo ?? ''] ?? 'A Meta está revisando o modelo de mensagem do Solis. Os avisos começam quando ela aprovar; dá pra testar já.') : '';

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>WhatsApp</h2>
      <p className="text-text-secondary" style={dica}>
        O Solis manda mensagem no seu WhatsApp: os avisos, o resultado das tarefas e o que você pedir com “me manda isso no WhatsApp”. Vai
        pela Meta, então o que é privado não vai. Responder por lá ainda não dá.
      </p>

      {estado === null && <p className="text-text-secondary" style={{ ...dica, ...linha }}>O servidor do Solis não respondeu.</p>}

      {estado && !estado.ligado && !abrindo && (
        <div className="flex" style={botoes}>
          <Botao tipo="destaque" onClick={() => definirAbrindo(true)}>Ligar</Botao>
        </div>
      )}

      {estado && !estado.ligado && abrindo && (
        <div className="border-t border-divider" style={linha}>
          <ol className="text-text-secondary list-decimal" style={{ fontSize: 'var(--cfg-dica)', maxWidth: 'var(--cer-texto-max)', paddingLeft: '1.4em', display: 'grid', gap: 10 }}>
            {PASSOS.map((p) => (
              <li key={p.texto} style={{ textWrap: 'pretty' }}>
                {p.texto}{' '}
                {p.site && (
                  <a href={p.site} target="_blank" rel="noreferrer" className="text-accent hover:underline whitespace-nowrap">
                    {p.nome}
                  </a>
                )}
              </li>
            ))}
          </ol>
          <FormularioDeLigar campos={CAMPOS} ocupado={ocupado} conferindo="Conferindo na Meta…" aoLigar={(c) => void ligar(c)} aoCancelar={() => definirAbrindo(false)} />
        </div>
      )}

      {estado?.ligado && (
        <>
          <p className="text-text-secondary border-t border-divider" style={{ ...dica, ...linha }}>
            Ligado no número com final {estado.numero}. {estado.no_mes ? `${estado.no_mes} ${estado.no_mes === 1 ? 'mensagem' : 'mensagens'} este mês.` : 'Nenhuma mensagem este mês.'}
          </p>
          {estado.vence && (
            <p className="text-text-secondary" style={dica}>
              Este é o número de teste da Meta. Ele vale uns 90 dias: renove lá perto de {new Date(`${estado.vence}T12:00`).toLocaleDateString('pt-BR')}, ou use um
              número só do Solis.
            </p>
          )}
          {modelo && <p className="text-text-secondary" style={dica}>{modelo}</p>}
          {estado.categoria === 'MARKETING' && (
            <p className="text-text-secondary" style={dica}>A Meta classificou o modelo como marketing. Num número pago, cada mensagem custa cerca de nove vezes mais.</p>
          )}
          {estado.erro && !recado?.erro && <p className="text-[var(--erro)]" role="alert" style={dica}>{estado.erro}</p>}
          <div className="border-t border-divider" style={{ ...linha, display: 'grid', gap: 12 }}>
            {Object.entries(estado.quais).map(([id, nome]) => (
              <div key={id} className="flex items-center justify-between" style={{ gap: 'var(--cer-controles-gap)' }}>
                <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{nome}</span>
                <Interruptor ligado={!!estado.escolhidos?.includes(id)} rotulo={nome} aoTrocar={ocupado ? undefined : (v) => trocar(id, v)} />
              </div>
            ))}
            {doDia && (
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
                      onBlur={(e) => e.target.value && e.target.value !== doDia.hora && void mudarDoDia('PUT', '', { hora: e.target.value })}
                      aria-label="A hora do resumo"
                      className="solis-data text-text-secondary bg-transparent outline-none border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
                      style={{ borderRadius: 'var(--mac-campo-raio)', padding: 'var(--mac-campo-py) var(--mac-campo-px)', width: 'var(--tf-hora-l)' }}
                    />
                  )}
                  <Interruptor ligado={doDia.ligado} rotulo="Resumo do dia" aoTrocar={ocupado ? undefined : (v) => void mudarDoDia('PUT', '', { ligado: v })} />
                </span>
              </div>
            )}
          </div>
          <div className="flex flex-wrap" style={botoes}>
            <Botao disabled={ocupado} onClick={() => void testar()}>Mandar um teste</Botao>
            <Botao disabled={ocupado} onClick={() => void mudarDoDia('POST', '/agora')}>Mandar o resumo agora</Botao>
            {estado.erro && !parte && <Botao disabled={ocupado} onClick={() => definirParte('chave')}>Trocar a chave</Botao>}
            {!parte && <Botao disabled={ocupado} onClick={() => definirParte('manda')}>Trocar o número que manda</Botao>}
            {testou && <Botao disabled={ocupado} onClick={() => void testar(true)}>Não chegou</Botao>}
            <Botao disabled={ocupado} onClick={() => void pedir('DELETE')}>Desligar</Botao>
          </div>
          {parte && (
            <FormularioDeLigar
              key={parte}
              campos={CAMPOS.filter(([id]) => PARTES[parte].includes(id))}
              ocupado={ocupado}
              conferindo="Conferindo na Meta…"
              aoLigar={(c) => void ligar(c)}
              aoCancelar={() => definirParte(null)}
            />
          )}
        </>
      )}

      {recado && (
        <p className={recado.erro ? 'text-[var(--erro)]' : 'text-text-secondary'} role={recado.erro ? 'alert' : 'status'} style={dica}>
          {recado.texto}
        </p>
      )}
    </section>
  );
}
