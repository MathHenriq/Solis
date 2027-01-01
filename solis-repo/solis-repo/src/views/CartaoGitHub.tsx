import { useEffect, useState } from 'react';
import { Botao } from '../components/Controles';
import { FormularioDeLigar, type Campo } from '../components/FormularioDeLigar';
import { github, naoDeu, type GitHub, type NaoDeu } from '../projetos';
import { quando } from './CartaoAgendadas';

/** Configurações → Celular e servidor → GitHub (backend/solis/github.py, 01/01/2027): o código dos projetos vai e volta por
 *  ele, e uma segunda cópia do Solis inteiro, trancada, mora num repositório privado, fora do PC e fora do servidor.
 *  PROVISÓRIO: desenho próprio no molde do cartão da Ligação. */

const TOKEN: Campo[] = [['token', 'O token do GitHub', 'password']];
const tamanho = (bytes: number) => `${Math.max(1, Math.round(bytes / 1048576))} MB`;

export function CartaoGitHub() {
  const [estado, definirEstado] = useState<GitHub | null | undefined>(undefined);
  const [abrindo, definirAbrindo] = useState<'' | 'token' | 'copia' | 'buscar'>('');
  const [ocupado, definirOcupado] = useState('');
  const [recado, definirRecado] = useState<{ texto: string; erro?: boolean } | null>(null);

  useEffect(() => void github.ver().then((r) => definirEstado(naoDeu(r) ? null : r)), []);

  const fazer = async <T extends object>(como: string, acao: () => Promise<T | NaoDeu>, feito: (r: T) => string) => {
    definirOcupado(como);
    definirRecado(null);
    const r = await acao();
    definirOcupado('');
    if (naoDeu(r)) return definirRecado({ texto: r.motivo, erro: true });
    definirAbrindo('');
    definirRecado({ texto: feito(r) });
    const agora = await github.ver();
    if (!naoDeu(agora)) definirEstado(agora);
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)', textWrap: 'pretty' } as const;
  const linha = { marginTop: 'var(--cer-linha-pad)', paddingTop: 'var(--cer-linha-pad)' } as const;
  const daCopia: Campo[] = [
    ['repo', 'O repositório privado (dono/nome)', 'text'],
    ...(estado?.pede_senha ? ([['senha', 'Uma senha pra trancar, de 12 letras ou mais', 'password']] as Campo[]) : []),
  ];
  const copia = estado?.copia;

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>GitHub</h2>
      <p className="text-text-secondary" style={dica}>
        Com ele, os projetos são trazidos, mandados e guardados de qualquer máquina, e uma segunda cópia do Solis fica fora do PC e do servidor.
      </p>
      {estado === null && <p className="text-text-secondary" style={{ ...dica, ...linha }}>O servidor do Solis não respondeu.</p>}

      {estado && (
        <div role="group" aria-label="Conta" className="border-t border-divider" style={linha}>
          <div className="flex items-start justify-between flex-wrap" style={{ gap: 'var(--cer-controles-gap)' }}>
            <div style={{ flex: '1 1 260px' }}>
              <p className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>A sua conta</p>
              <p className="text-text-secondary" style={dica}>{estado.quem ? `Ligada como ${estado.quem}.` : 'Ainda não está ligada.'}</p>
            </div>
            <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)' }}>
              {abrindo !== 'token' && <Botao disabled={!!ocupado} onClick={() => definirAbrindo('token')}>{estado.quem ? 'Trocar o token' : 'Ligar'}</Botao>}
              {estado.quem && <Botao disabled={!!ocupado} onClick={() => void fazer('conta', github.desligar, () => 'Desligado. Os projetos continuam aqui.')}>Desligar</Botao>}
            </div>
          </div>
          {abrindo === 'token' && (
            <>
              <ol className="text-text-secondary list-decimal" style={{ ...dica, marginTop: 'var(--cer-linha-pad)', paddingLeft: '1.4em', display: 'grid', gap: 10 }}>
                <li>
                  Crie um token no GitHub.{' '}
                  <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noreferrer" className="text-accent hover:underline whitespace-nowrap">Abrir a página dele</a>
                </li>
                <li>Em “Repository access”, marque “All repositories”.</li>
                <li>Em “Permissions”, dê “Read and write” em Administration, Contents e Pull requests.</li>
                <li>Copie o token e cole aqui. Ele fica trancado no Solis, e nenhuma IA vê.</li>
              </ol>
              <FormularioDeLigar
                campos={TOKEN} ocupado={!!ocupado} conferindo="Conferindo no GitHub…" aoCancelar={() => definirAbrindo('')}
                aoLigar={(v) => void fazer('conta', () => github.ligar(v.token), (r) => `Ligado como ${r.quem}.`)}
              />
            </>
          )}
        </div>
      )}

      {estado && (
        <div role="group" aria-label="Segunda cópia" className="border-t border-divider" style={linha}>
          <p className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>Segunda cópia do Solis</p>
          <p className="text-text-secondary" style={dica}>
            {copia
              ? copia.quando
                ? `Vai sozinha uma vez por dia pra ${copia.repo}. A última: ${quando(copia.quando)}${copia.tamanho ? `, ${tamanho(copia.tamanho)}` : ''}.`
                : `Vai sozinha uma vez por dia pra ${copia.repo}. A primeira ainda não foi.`
              : 'Uma vez por dia, tudo que o Solis sabe vai, trancado com senha, pra um repositório privado. Ficam as 7 últimas.'}
          </p>
          {copia?.erro && <p className="text-[var(--erro)]" role="alert" style={dica}>{copia.erro}</p>}
          <div className="flex flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)' }}>
            {!copia && abrindo !== 'copia' && <Botao disabled={!!ocupado || !estado.quem} onClick={() => definirAbrindo('copia')}>Ativar</Botao>}
            {copia && <Botao disabled={!!ocupado} onClick={() => void fazer('copiando', github.copiarAgora, () => 'A cópia foi.')}>{ocupado === 'copiando' ? 'Mandando…' : 'Copiar agora'}</Botao>}
            {copia && <Botao disabled={!!ocupado} onClick={() => void fazer('copia', github.desligarCopia, () => 'Desligada. As cópias que já foram continuam lá.')}>Desativar</Botao>}
            {abrindo !== 'buscar' && <Botao disabled={!!ocupado || !estado.quem} onClick={() => definirAbrindo('buscar')}>Recuperar de uma cópia</Botao>}
          </div>
          {!estado.quem && <p className="text-text-secondary" style={dica}>Ligue a conta primeiro.</p>}
          {abrindo === 'copia' && (
            <FormularioDeLigar
              campos={daCopia} ocupado={!!ocupado} conferindo="Conferindo o repositório…" acao="Ativar" aoCancelar={() => definirAbrindo('')}
              aoLigar={(v) => void fazer('copia', () => github.ligarCopia(v.repo, v.senha ?? ''), () => 'Ativada. Guarde a senha fora daqui: sem ela, a cópia não abre.')}
            />
          )}
          {abrindo === 'buscar' && (
            <FormularioDeLigar
              campos={[['repo', 'O repositório das cópias (dono/nome)', 'text'], ['senha', 'A senha que trancou a cópia', 'password']]}
              ocupado={!!ocupado} conferindo="Buscando…" acao="Buscar" aoCancelar={() => definirAbrindo('')}
              aoLigar={(v) => void fazer('buscar', () => github.buscarCopia(v.repo, v.senha), (r) => `A cópia de ${r.dia.split('-').reverse().join('/')} (${tamanho(r.tamanho)}) abriu e está guardada neste PC. Pra pôr no lugar do que há hoje, use “Restaurar a cópia na nuvem”, no cartão do servidor.`)}
            />
          )}
        </div>
      )}
      {recado && <p className={recado.erro ? 'text-[var(--erro)]' : 'text-text-secondary'} role={recado.erro ? 'alert' : 'status'} style={dica}>{recado.texto}</p>}
    </section>
  );
}
