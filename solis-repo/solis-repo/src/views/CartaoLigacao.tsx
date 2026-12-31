import { useEffect, useState } from 'react';
import { Botao, Interruptor } from '../components/Controles';
import { FormularioDeLigar, type Campo } from '../components/FormularioDeLigar';
import { ligacao, type EstadoLigacao } from '../servidor';

/** Configurações → Celular e servidor → Ligação (backend/solis/ligacao.py, 31/12/2026): o Solis liga pra ele quando algo
 *  cai, dá errado ou ele pede. Duas operadoras, uma grátis e uma paga, e ele troca num clique.
 *  PROVISÓRIO: desenho próprio no molde do cartão do WhatsApp. */

type Operadora = { id: string; nome: string; preco: string; sobre: string; passos: { texto: string; site?: string; nome?: string }[]; campos: Campo[]; conferindo: string };

const OPERADORAS: Operadora[] = [
  {
    id: 'telegram',
    nome: 'Pelo Telegram',
    preco: 'Grátis',
    sobre: 'Toca no aplicativo do Telegram, com internet. É o CallMeBot, um serviço pequeno e sem garantia: bom pra testar. No iPhone, o áudio às vezes não sai.',
    passos: [
      { texto: 'No Telegram, crie um nome de usuário em Configurações.' },
      { texto: 'Mande /start pro robô que faz as ligações.', site: 'https://t.me/CallMeBot_txtbot', nome: 'Abrir o robô' },
    ],
    campos: [['usuario', 'O seu nome de usuário do Telegram', 'text']],
    conferindo: 'Guardando…',
  },
  {
    id: 'twilio',
    nome: 'Pelo telefone',
    preco: 'Uns US$ 5 por mês',
    sobre: 'Toca como qualquer ligação, até sem internet. É a Twilio: o número do Brasil custa US$ 4,25 por mês, e cada minuto, US$ 0,07.',
    passos: [
      { texto: 'Crie a conta e compre um número do Brasil. Ela pede um documento com endereço.', site: 'https://console.twilio.com', nome: 'Abrir a Twilio' },
      { texto: 'Em Voice → Settings → Geo permissions, marque Brazil.' },
      { texto: 'Na primeira página dela, copie o Account SID e o Auth Token.' },
    ],
    campos: [
      ['sid', 'Account SID', 'text'],
      ['token', 'Auth Token', 'password'],
      ['de', 'O número da Twilio, com o +', 'tel'],
      ['numero', 'O seu celular, com DDD', 'tel'],
    ],
    conferindo: 'Conferindo na Twilio…',
  },
];

const FICOU: Record<string, string> = {
  atendeu: 'Você atendeu. Está funcionando.',
  nao_atendeu: 'Tocou e você não atendeu. Está funcionando.',
  ocupado: 'Deu ocupado. Tente de novo.',
  tocou: 'A ligação saiu. Se não tocou no seu celular, veja se você mandou /start pro robô e se o nome de usuário está certo.',
};

export function CartaoLigacao() {
  const [estado, definirEstado] = useState<EstadoLigacao | null | undefined>(undefined);
  const [abrindo, definirAbrindo] = useState('');
  const [ocupado, definirOcupado] = useState<'' | 'ligando' | 'mudando'>('');
  const [recado, definirRecado] = useState<{ texto: string; erro?: boolean } | null>(null);

  useEffect(() => {
    void ligacao('GET').then((r) => definirEstado(r.estado));
  }, []);

  const pedir = async (como: 'ligando' | 'mudando', ...args: Parameters<typeof ligacao>) => {
    definirOcupado(como);
    definirRecado(null);
    const r = await ligacao(...args);
    definirOcupado('');
    if (r.estado) definirEstado(r.estado);
    if (r.motivo) definirRecado({ texto: r.motivo, erro: true });
    return r.motivo ? null : r.estado;
  };

  const testar = async () => {
    const r = await pedir('ligando', 'POST', '/testar');
    if (r) definirRecado({ texto: FICOU[r.ficou ?? 'tocou'] ?? FICOU.tocou });
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;
  const botoes = { gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' } as const;

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Ligação</h2>
      <p className="text-text-secondary" style={dica}>
        O Solis te liga e fala um recado curto quando algo cai ou dá errado, e quando você pede: “me liga às 7h”, “me liga quando terminar”.
        Ele só fala, ainda não escuta. O que é privado não vai.
      </p>

      {estado === null && <p className="text-text-secondary" style={{ ...dica, ...linha }}>O servidor do Solis não respondeu.</p>}

      {estado &&
        OPERADORAS.map((o) => {
          const dela = estado.operadoras[o.id];
          const usando = estado.operadora === o.id;
          return (
            <div key={o.id} role="group" aria-label={o.nome} className="border-t border-divider" style={linha}>
              <div className="flex items-start justify-between flex-wrap" style={{ gap: 'var(--cer-controles-gap)' }}>
                <div style={{ flex: '1 1 260px' }}>
                  <p className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>
                    {o.nome} <span className="text-text-secondary">· {o.preco}</span>
                  </p>
                  <p className="text-text-secondary" style={dica}>
                    {dela?.ligado ? `${usando ? 'Em uso' : 'Pronto, sem uso'}. Liga pra ${dela.pra || 'você'}.` : o.sobre}
                    {dela?.teste ? ' A conta é de teste: antes do recado toca um aviso da Twilio, e ela vence em 30 dias.' : ''}
                  </p>
                </div>
                <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
                  {!dela?.ligado && abrindo !== o.id && (
                    <Botao disabled={!!ocupado} onClick={() => definirAbrindo(o.id)}>Ativar</Botao>
                  )}
                  {dela?.ligado && !usando && <Botao disabled={!!ocupado} onClick={() => void pedir('mudando', 'PUT', '', { operadora: o.id })}>Usar esta</Botao>}
                  {dela?.ligado && <Botao disabled={!!ocupado} onClick={() => void pedir('mudando', 'DELETE', `/${o.id}`)}>Desativar</Botao>}
                </div>
              </div>
              {abrindo === o.id && (
                <>
                  <ol className="text-text-secondary list-decimal" style={{ ...dica, marginTop: 'var(--cer-linha-pad)', paddingLeft: '1.4em', display: 'grid', gap: 10 }}>
                    {o.passos.map((p) => (
                      <li key={p.texto}>
                        {p.texto}{' '}
                        {p.site && (
                          <a href={p.site} target="_blank" rel="noreferrer" className="text-accent hover:underline whitespace-nowrap">
                            {p.nome}
                          </a>
                        )}
                      </li>
                    ))}
                  </ol>
                  <FormularioDeLigar
                    campos={o.campos}
                    ocupado={!!ocupado}
                    conferindo={o.conferindo}
                    acao="Ativar"
                    aoCancelar={() => definirAbrindo('')}
                    aoLigar={(campos) =>
                      void pedir('mudando', 'POST', '', { operadora: o.id, campos }).then((r) => {
                        if (!r) return;
                        definirAbrindo('');
                        definirRecado({ texto: 'Pronto. Peça uma ligação de teste pra ver se toca.' });
                      })
                    }
                  />
                </>
              )}
            </div>
          );
        })}

      {estado?.ligado && (
        <>
          <div className="border-t border-divider" style={{ ...linha, display: 'grid', gap: 12 }}>
            {Object.entries(estado.quais).map(([id, nome]) => (
              <div key={id} className="flex items-center justify-between" style={{ gap: 'var(--cer-controles-gap)' }}>
                <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{nome}</span>
                <Interruptor
                  ligado={estado.escolhidos.includes(id)}
                  rotulo={nome}
                  aoTrocar={
                    ocupado
                      ? undefined
                      : (v) => void pedir('mudando', 'PUT', '', { escolhidos: v ? [...estado.escolhidos, id] : estado.escolhidos.filter((q) => q !== id) })
                  }
                />
              </div>
            ))}
            <div className="flex items-center justify-between" style={{ gap: 'var(--cer-controles-gap)' }}>
              <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>Ligar também das 22h às 7h</span>
              <Interruptor
                ligado={estado.de_noite}
                rotulo="Ligar também das 22h às 7h"
                aoTrocar={ocupado ? undefined : (v) => void pedir('mudando', 'PUT', '', { de_noite: v })}
              />
            </div>
          </div>
          {estado.erro && !recado?.erro && <p className="text-[var(--erro)]" role="alert" style={dica}>{estado.erro}</p>}
          <div className="flex flex-wrap items-center" style={botoes}>
            <Botao disabled={!!ocupado} onClick={() => void testar()}>{ocupado === 'ligando' ? 'Ligando…' : 'Me ligar agora'}</Botao>
            {estado.no_mes > 0 && (
              <span className="text-text-secondary" style={{ fontSize: 'var(--cfg-dica)' }}>
                {estado.no_mes} {estado.no_mes === 1 ? 'ligação' : 'ligações'} este mês
              </span>
            )}
          </div>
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
