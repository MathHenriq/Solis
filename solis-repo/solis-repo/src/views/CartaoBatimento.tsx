import { useEffect, useState } from 'react';
import { Botao } from '../components/Controles';
import { FormularioDeLigar } from '../components/FormularioDeLigar';
import { batimento, naoDeu, type Batimento, type NaoDeu } from '../projetos';
import { quando } from './CartaoAgendadas';

/** Configurações → Celular e servidor → Se o Solis cair (backend/solis/batimento.py, 01/01/2027): quem está caído não avisa, então
 *  um serviço de fora escuta o Solis e avisa quando ele se cala. Só existe no servidor: no PC, desligar o computador soaria como queda.
 *  PROVISÓRIO: desenho próprio no molde do cartão da Ligação. */

export function CartaoBatimento() {
  const [estado, definirEstado] = useState<Batimento | null>(null);
  const [abrindo, definirAbrindo] = useState(false);
  const [ocupado, definirOcupado] = useState(false);
  const [erro, definirErro] = useState('');
  useEffect(() => void batimento.ver().then((r) => !naoDeu(r) && definirEstado(r)), []);
  if (!estado?.vale) return null;

  const fazer = async (acao: () => Promise<Batimento | NaoDeu>) => {
    definirOcupado(true);
    const r = await acao();
    definirOcupado(false);
    definirErro(naoDeu(r) ? r.motivo : '');
    if (naoDeu(r)) return;
    definirEstado(r);
    definirAbrindo(false);
  };
  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' } as const;
  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Se o Solis cair</h2>
      <p className="text-text-secondary" style={dica}>
        {estado.ligado
          ? `Um serviço de fora escuta o Solis a cada 5 minutos${estado.bateu ? `; a última vez foi ${quando(estado.bateu)}` : ''}. Se ele se calar, o aviso vem de lá.`
          : 'Caído, ele não consegue te avisar. Um serviço de fora escuta o Solis a cada 5 minutos e te avisa por e-mail ou Telegram quando ele se cala. De graça, e sem receber nada seu.'}
      </p>
      {estado.erro && <p className="text-[var(--erro)]" role="alert" style={dica}>{`A última batida não chegou: ${estado.erro}.`}</p>}
      {abrindo && (
        <>
          <ol className="text-text-secondary list-decimal" style={{ ...dica, marginTop: 'var(--cer-linha-pad)', paddingLeft: '1.4em', display: 'grid', gap: 10 }}>
            <li>
              Crie uma conta grátis no Healthchecks.{' '}
              <a href="https://healthchecks.io/accounts/signup/" target="_blank" rel="noreferrer" className="text-accent hover:underline whitespace-nowrap">Abrir a página</a>
            </li>
            <li>Crie um “check” com período de 5 minutos e tolerância (grace) de 10.</li>
            <li>Copie o endereço dele, que começa com https://hc-ping.com, e cole aqui.</li>
          </ol>
          <FormularioDeLigar
            campos={[['endereco', 'O endereço que recebe as batidas', 'text']]} ocupado={ocupado} conferindo="Mandando a primeira…" acao="Ativar"
            aoCancelar={() => definirAbrindo(false)} aoLigar={(v) => void fazer(() => batimento.ligar(v.endereco))}
          />
        </>
      )}
      {!abrindo && (
        <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
          <Botao disabled={ocupado} onClick={() => definirAbrindo(true)}>{estado.ligado ? 'Trocar o endereço' : 'Ativar'}</Botao>
          {estado.ligado && <Botao disabled={ocupado} onClick={() => void fazer(batimento.desligar)}>Desativar</Botao>}
        </div>
      )}
      {erro && <p className="text-[var(--erro)]" role="alert" style={dica}>{erro}</p>}
    </section>
  );
}
