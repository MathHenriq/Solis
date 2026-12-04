import { useEffect, useState, type CSSProperties } from 'react';
import { Botao } from '../components/Controles';
import { lerAgendasDeFora, porAgendaDeFora, tirarAgendaDeFora, type AgendaDeFora } from '../servidor';

/** Configurações → Ferramentas → Agendas de fora (backend/solis/agendas_de_fora.py):
 *  o Google Agenda e o Outlook pelo link secreto iCal, pra qualquer cérebro (os
 *  conectores do claude.ai só o Claude usa). Os compromissos de lá aparecem na
 *  Agenda, nos pedidos e na reunião ("cheguei, reunião em 20 minutos, resume a ata").
 *
 *  Desenho próprio na moldura do cartão Proibido (CartaoProibido.tsx): a lista
 *  em linhas com "Tirar", e embaixo o nome e o link com "Pôr". Medidas só dos
 *  tokens que já existem. Sem prints pra aprovação (decisão do Matheus, 29/11/2026). */

const CAMPO =
  'bg-transparent outline-none text-text-primary border border-[var(--vn-caixa-borda)] focus:border-[color-mix(in_srgb,var(--accent)_55%,transparent)]';

function quantos(a: AgendaDeFora): string {
  if (a.erro) return `Não consegui ler agora: ${a.erro}.`;
  if (!a.lida) return a.site;
  return `${a.site} · ${a.eventos} ${a.eventos === 1 ? 'compromisso' : 'compromissos'} (contando as repetições como um)`;
}

export function CartaoAgendasDeFora() {
  const [agendas, definirAgendas] = useState<AgendaDeFora[] | null | undefined>(undefined);
  const [nome, definirNome] = useState('');
  const [url, definirUrl] = useState('');
  const [salvando, definirSalvando] = useState(false);
  const [erro, definirErro] = useState('');
  const [como, definirComo] = useState(false);

  useEffect(() => {
    void lerAgendasDeFora().then(definirAgendas);
  }, []);

  const por = async () => {
    if (!url.trim()) return;
    definirSalvando(true);
    definirErro('');
    const r = await porAgendaDeFora(nome.trim(), url.trim());
    definirSalvando(false);
    if (r.agendas) {
      definirAgendas(r.agendas);
      definirNome('');
      definirUrl('');
    } else definirErro(`Não pus: ${r.erro}`);
  };

  const tirar = async (a: AgendaDeFora) => {
    const r = await tirarAgendaDeFora(a.id);
    if (r) definirAgendas(r);
  };

  const dica = { fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)', maxWidth: 'var(--cer-texto-max)' } as const;
  const caixa: CSSProperties = {
    height: 'var(--mac-botao-h)',
    borderRadius: 'var(--mac-campo-raio)',
    padding: '0 var(--mac-campo-px)',
    fontSize: 'var(--mac-botao-texto)',
    minWidth: 0,
  };

  return (
    <section className="cfg-cartao">
      <h2 className="text-text-primary" style={{ fontSize: 'var(--cfg-secao)' }}>Agendas de fora</h2>
      <p className="text-text-secondary" style={{ ...dica, textWrap: 'pretty' }}>
        O Google Agenda e o Outlook, pelo link secreto da agenda (iCal). Os compromissos de lá aparecem na Agenda
        e qualquer cérebro vê, pra responder “o que tenho hoje?” e “cheguei, reunião em 20 minutos, resume a ata”.
        Só leitura: mudar um compromisso é no Google ou no Outlook. O link fica guardado no cofre do Solis.
      </p>
      <button
        type="button"
        onClick={() => definirComo(!como)}
        aria-expanded={como}
        className="text-text-secondary hover:text-text-primary underline underline-offset-2"
        style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}
      >
        {como ? 'Esconder' : 'Onde acho o link?'}
      </button>
      {como && (
        <ul className="text-text-secondary list-disc" style={{ ...dica, paddingLeft: 18 }}>
          <li>
            Google Agenda: no computador, Configurações → clique na agenda (à esquerda) → “Endereço secreto no
            formato iCal”.
          </li>
          <li>
            Outlook: Configurações → Agenda → Agendas compartilhadas → Publicar uma agenda → escolha a agenda e “Pode
            ver todos os detalhes” → o link ICS. Na conta do trabalho, a empresa pode ter desligado isso.
          </li>
          <li>A agenda do trabalho é dado da empresa: pôr aqui é a sua autorização pro Solis ler.</li>
        </ul>
      )}

      {agendas === undefined && <p className="text-text-secondary" style={dica}>Vendo…</p>}
      {agendas === null && (
        <p className="text-text-secondary" style={dica}>Servidor do Solis desligado. Iniciar com npm run backend.</p>
      )}
      {agendas && agendas.length > 0 && (
        <ul aria-label="Agendas de fora" style={{ marginTop: 'var(--cer-linha-pad)' }}>
          {agendas.map((a) => (
            <li
              key={a.id}
              className="flex items-center justify-between border-t border-divider"
              style={{ gap: 'var(--cer-controles-gap)', paddingTop: 'var(--cer-linha-pad)', paddingBottom: 'var(--cer-linha-pad)' }}
            >
              <div className="min-w-0">
                <div className="text-text-primary" style={{ fontSize: 'var(--cfg-rotulo)' }}>{a.nome}</div>
                <div
                  className={a.erro ? 'text-[var(--erro)]' : 'text-text-secondary'}
                  style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}
                >
                  {quantos(a)}
                </div>
              </div>
              <Botao onClick={() => void tirar(a)} aria-label={`Tirar a agenda ${a.nome}`}>
                Tirar
              </Botao>
            </li>
          ))}
        </ul>
      )}

      {agendas !== null && (
        <div className="flex items-center flex-wrap" style={{ gap: 'var(--mac-botao-gap)', marginTop: 'var(--mac-botao-top)', maxWidth: 'var(--cer-texto-max)' }}>
          <input
            value={nome}
            onChange={(e) => definirNome(e.target.value)}
            placeholder="Nome (ex.: Trabalho)"
            aria-label="Nome da agenda"
            className={`placeholder:text-text-placeholder ${CAMPO}`}
            style={{ ...caixa, width: 160 }}
          />
          <input
            value={url}
            onChange={(e) => definirUrl(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void por();
            }}
            placeholder="https://… .ics"
            aria-label="Link secreto da agenda (iCal)"
            spellCheck={false}
            autoComplete="off"
            className={`flex-1 font-mono placeholder:text-text-placeholder ${CAMPO}`}
            style={{ ...caixa, minWidth: 200 }}
          />
          <Botao tipo="destaque" onClick={() => void por()} disabled={salvando || !url.trim()}>
            {salvando ? 'Lendo a agenda…' : 'Pôr'}
          </Botao>
        </div>
      )}
      {erro && (
        <div role="alert" className="text-[var(--erro)]" style={{ fontSize: 'var(--cfg-dica)', marginTop: 'var(--cfg-dica-top)' }}>
          {erro}
        </div>
      )}
    </section>
  );
}
