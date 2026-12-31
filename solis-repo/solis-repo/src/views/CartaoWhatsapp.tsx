import { useEffect, useState } from 'react';
import { Botao, Interruptor } from '../components/Controles';
import { whatsapp, type EstadoWhatsapp } from '../servidor';

/** Configurações → Celular e servidor → WhatsApp (backend/solis/whatsapp.py, 31/12/2026): o Solis manda
 *  mensagem no WhatsApp dele, pela API oficial da Meta. Ligar é uma vez só: os passos na Meta são dele
 *  (a conta é dele), e o Solis confere cada campo antes de guardar.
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

const CAMPOS = [
  ['telefone', 'Phone number ID', 'text'],
  ['conta', 'WhatsApp Business Account ID', 'text'],
  ['chave', 'A chave (token)', 'password'],
  ['numero', 'O seu WhatsApp, com DDD', 'tel'],
] as const;

const VAZIO = { telefone: '', conta: '', chave: '', numero: '' };

const MODELO: Record<string, string> = {
  APPROVED: '',
  REJECTED: 'A Meta recusou o modelo de mensagem do Solis. No painel dela aparece o motivo.',
  PAUSED: 'A Meta pausou o modelo de mensagem do Solis.',
  DISABLED: 'A Meta desativou o modelo de mensagem do Solis.',
};

export function CartaoWhatsapp() {
  const [estado, definirEstado] = useState<EstadoWhatsapp | null | undefined>(undefined);
  const [abrindo, definirAbrindo] = useState(false);
  const [campos, definirCampos] = useState(VAZIO);
  const [ocupado, definirOcupado] = useState(false);
  // Quando a chave vence, só ela muda: o resto fica como estava.
  const [soChave, definirSoChave] = useState(false);
  const [testou, definirTestou] = useState(false);
  const [recado, definirRecado] = useState<{ texto: string; erro?: boolean } | null>(null);

  useEffect(() => {
    void whatsapp('GET').then((r) => definirEstado(r.estado));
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

  const ligar = async () => {
    if (!(await pedir('POST', '', campos))) return;
    definirCampos(VAZIO);
    definirAbrindo(false);
    definirSoChave(false);
    definirRecado({ texto: 'Ligado. Mande um teste pra ver se chega.' });
  };

  const testar = async (outra = false) => {
    const r = await pedir('POST', `/testar${outra ? '?outra=true' : ''}`);
    definirTestou(!!r);
    if (r) definirRecado({ texto: `A Meta aceitou a mensagem${r.em_ingles ? ' (a de teste dela, em inglês: "Hello World")' : ''}. Chegou no seu WhatsApp?` });
  };

  const trocar = (qual: string, liga: boolean) =>
    void pedir('PUT', '', { escolhidos: liga ? [...(estado?.escolhidos ?? []), qual] : (estado?.escolhidos ?? []).filter((q) => q !== qual) });

  const formulario = (quais: readonly (typeof CAMPOS)[number][], fechar: () => void) => (
    <form
      style={{ display: 'grid', gap: 12, marginTop: 'var(--cer-linha-pad)', maxWidth: 'var(--cer-texto-max)' }}
      onSubmit={(e) => {
        e.preventDefault();
        void ligar();
      }}
    >
      {quais.map(([id, nome, tipo]) => (
        <label key={id} className="block text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>
          {nome}
          <input
            type={tipo}
            value={campos[id]}
            onChange={(e) => definirCampos({ ...campos, [id]: e.target.value })}
            autoComplete="off"
            spellCheck={false}
            className="block w-full bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]"
            style={{ marginTop: 4, borderRadius: 'var(--mac-campo-raio)', padding: 'var(--mac-campo-py) var(--mac-campo-px)' }}
          />
        </label>
      ))}
      <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
        <Botao tipo="destaque" type="submit" disabled={ocupado || quais.some(([id]) => !campos[id].trim())}>
          {ocupado ? 'Conferindo na Meta…' : 'Ligar'}
        </Botao>
        <Botao onClick={fechar}>Cancelar</Botao>
      </div>
    </form>
  );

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
          {formulario(CAMPOS, () => definirAbrindo(false))}
        </div>
      )}

      {estado?.ligado && (
        <>
          <p className="text-text-secondary border-t border-divider" style={{ ...dica, ...linha }}>
            Ligado no número com final {estado.numero}. {estado.no_mes ? `${estado.no_mes} ${estado.no_mes === 1 ? 'mensagem' : 'mensagens'} este mês.` : 'Nenhuma mensagem este mês.'}
          </p>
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
          </div>
          <div className="flex flex-wrap" style={botoes}>
            <Botao disabled={ocupado} onClick={() => void testar()}>Mandar um teste</Botao>
            {estado.erro && !soChave && <Botao disabled={ocupado} onClick={() => definirSoChave(true)}>Trocar a chave</Botao>}
            {testou && <Botao disabled={ocupado} onClick={() => void testar(true)}>Não chegou</Botao>}
            <Botao disabled={ocupado} onClick={() => void pedir('DELETE')}>Desligar</Botao>
          </div>
          {soChave && formulario(CAMPOS.filter(([id]) => id === 'chave'), () => definirSoChave(false))}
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
