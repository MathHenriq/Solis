import { useEffect, useState } from 'react';
import { Botao, Interruptor } from '../components/Controles';
import { FormularioDeLigar } from '../components/FormularioDeLigar';
import { LinhaDoResumo } from '../components/LinhaDoResumo';
import { diario, telegram, type EstadoDiario, type EstadoTelegram } from '../servidor';

/** Configurações → Celular e servidor → Telegram (backend/solis/telegram.py, 01/01/2027): falar com o Solis pelo celular, por
 *  um robô que é dele. Dois passos, uma vez só: a chave do robô, e abrir o link que diz quem é o dono. Só a tela mostra o link:
 *  quem achar o robô sem ele não recebe resposta.
 *  PROVISÓRIO: desenho próprio no molde do cartão do WhatsApp. */

export function CartaoTelegram() {
  const [estado, definirEstado] = useState<EstadoTelegram | null | undefined>(undefined);
  const [doDia, definirDoDia] = useState<EstadoDiario | null>(null);
  const [abrindo, definirAbrindo] = useState(false);
  const [ocupado, definirOcupado] = useState(false);
  const [recado, definirRecado] = useState<{ texto: string; erro?: boolean } | null>(null);

  useEffect(() => {
    void telegram('GET').then((r) => definirEstado(r.estado));
    void diario('GET').then((r) => definirDoDia(r.estado));
  }, []);

  // Esperando ele abrir o link no celular: a tela percebe sozinha.
  const esperando = !!estado?.robo && !estado.ligado;
  useEffect(() => {
    if (!esperando) return;
    const t = setInterval(() => void telegram('GET').then((r) => r.estado && definirEstado(r.estado)), 3000);
    return () => clearInterval(t);
  }, [esperando]);

  const pedir = async (...args: Parameters<typeof telegram>) => {
    definirOcupado(true);
    definirRecado(null);
    const r = await telegram(...args);
    definirOcupado(false);
    if (r.estado) definirEstado(r.estado);
    if (r.motivo) definirRecado({ texto: r.motivo, erro: true });
    else definirAbrindo(false);
  };
  const mudarDoDia = async (...args: Parameters<typeof diario>) => {
    definirOcupado(true);
    const r = await diario(...args);
    definirOcupado(false);
    if (r.estado) definirDoDia(r.estado);
    definirRecado(r.motivo ? { texto: r.motivo, erro: true } : r.estado?.mensagens ? { texto: 'Mandei o resumo das últimas 24 horas.' } : null);
  };
  const trocar = (qual: string, liga: boolean) =>
    void pedir('PUT', { escolhidos: liga ? [...(estado?.escolhidos ?? []), qual] : (estado?.escolhidos ?? []).filter((q) => q !== qual) });

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;
  const botoes = { gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' } as const;
  const interruptor = (id: string, nome: string, ligado: boolean, aoTrocar: (v: boolean) => void) => (
    <div key={id} className="flex items-center justify-between" style={{ gap: 'var(--cer-controles-gap)' }}>
      <span className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{nome}</span>
      <Interruptor ligado={ligado} rotulo={nome} aoTrocar={ocupado ? undefined : aoTrocar} />
    </div>
  );

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Telegram</h2>
      <p className="text-text-secondary" style={dica}>
        Fale com o Solis pelo celular: texto, áudio, foto e arquivo. É grátis. Sem WhatsApp ligado, os avisos e o resumo também vão por aqui. O Telegram
        consegue ler o que passa por um robô, então o que é privado fica no Solis.
      </p>
      {estado === null && <p className="text-text-secondary" style={{ ...dica, ...linha }}>O servidor do Solis não respondeu.</p>}

      {estado && !estado.robo && !abrindo && (
        <div className="flex" style={botoes}>
          <Botao tipo="destaque" onClick={() => definirAbrindo(true)}>Ligar</Botao>
        </div>
      )}
      {abrindo && (
        <div className="border-t border-divider" style={linha}>
          <ol className="text-text-secondary list-decimal" style={{ fontSize: 'var(--cfg-dica)', maxWidth: 'var(--cer-texto-max)', paddingLeft: '1.4em', display: 'grid', gap: 10 }}>
            <li>
              No Telegram, abra o BotFather e mande /newbot. Ele pede um nome e um usuário que termine em “bot”.{' '}
              <a href="https://t.me/BotFather" target="_blank" rel="noreferrer" className="text-accent hover:underline whitespace-nowrap">Abrir o BotFather</a>
            </li>
            <li>Ele responde com a chave do robô, parecida com 123456789:AAE… Copie e cole aqui.</li>
          </ol>
          <FormularioDeLigar
            campos={[['chave', 'A chave do robô', 'password']]} ocupado={ocupado} conferindo="Conferindo no Telegram…"
            aoLigar={(c) => void pedir('POST', c)} aoCancelar={() => definirAbrindo(false)}
          />
        </div>
      )}

      {esperando && !abrindo && (
        <>
          <p className="text-text-secondary border-t border-divider" style={{ ...dica, ...linha }}>
            Falta dizer que o dono é você: abra este link no celular em que você usa o Telegram e toque em Começar. Ele vale por 30 minutos.
          </p>
          <p style={{ ...dica, overflowWrap: 'anywhere' }}>
            <a href={estado?.link} target="_blank" rel="noreferrer" className="text-accent hover:underline">{estado?.link}</a>
          </p>
          <div className="flex flex-wrap" style={botoes}>
            <Botao onClick={() => void navigator.clipboard.writeText(estado?.link ?? '').then(() => definirRecado({ texto: 'Link copiado.' }))}>Copiar o link</Botao>
            <Botao disabled={ocupado} onClick={() => void pedir('DELETE')}>Desligar</Botao>
          </div>
        </>
      )}

      {estado?.ligado && !abrindo && (
        <>
          <p className="text-text-secondary border-t border-divider" style={{ ...dica, ...linha }}>
            {`Ligado em @${estado.robo}${estado.nome ? `, com ${estado.nome}` : ''}. Ele só responde a você. `}
            <a href={`https://t.me/${estado.robo}`} target="_blank" rel="noreferrer" className="text-accent hover:underline whitespace-nowrap">Abrir a conversa</a>
          </p>
          {estado.erro && !recado?.erro && <p className="text-[var(--erro)]" role="alert" style={dica}>{estado.erro}</p>}
          <div className="border-t border-divider" style={{ ...linha, display: 'grid', gap: 12 }}>
            {interruptor('aprova', 'Aprovar pedidos do Solis por lá', !!estado.aprova, (v) => void pedir('PUT', { aprova: v }))}
            {Object.entries(estado.quais).map(([id, nome]) => interruptor(id, nome, !!estado.escolhidos?.includes(id), (v) => trocar(id, v)))}
            {doDia && !doDia.whatsapp && <LinhaDoResumo doDia={doDia} ocupado={ocupado} aoMudar={(c) => void mudarDoDia('PUT', '', c)} />}
          </div>
          <div className="flex flex-wrap" style={botoes}>
            {doDia && !doDia.whatsapp && <Botao disabled={ocupado} onClick={() => void mudarDoDia('POST', '/agora')}>Mandar o resumo agora</Botao>}
            <Botao disabled={ocupado} onClick={() => definirAbrindo(true)}>Trocar a chave</Botao>
            <Botao disabled={ocupado} onClick={() => void pedir('DELETE')}>Desligar</Botao>
          </div>
        </>
      )}
      {recado && (
        <p className={recado.erro ? 'text-[var(--erro)]' : 'text-text-secondary'} role={recado.erro ? 'alert' : 'status'} style={dica}>{recado.texto}</p>
      )}
    </section>
  );
}
