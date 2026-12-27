import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { JanelaChamada } from './JanelaChamada';
import { JanelaLegenda } from './JanelaLegenda';
import { abrirLink, esperarServidor } from './servidor';
import { ehJanelaChamada, ehJanelaLegenda, noApp } from './tauri';
import { Abertura } from './views/PrimeiraAbertura';
import './styles/index.css';

const raiz = document.getElementById('root');
if (!raiz) throw new Error('#root não encontrado no index.html');

// No app, a janela do Tauri não abre link em nova janela (o clique não fazia
// nada): todo link de página com target="_blank" vai pro navegador padrão do
// Windows, pelo servidor (POST /link/abrir). No navegador, segue o normal.
if (noApp) {
  document.addEventListener(
    'click',
    (e) => {
      const a = (e.target as Element | null)?.closest?.('a[target="_blank"]') as HTMLAnchorElement | null;
      if (!a || !/^https?:\/\//i.test(a.href)) return;
      e.preventDefault();
      void abrirLink(a.href);
    },
    true,
  );
}

const tela = createRoot(raiz);
const montar = () =>
  tela.render(
    <React.StrictMode>
      {ehJanelaChamada ? <JanelaChamada /> : ehJanelaLegenda ? <JanelaLegenda /> : (
        <Abertura>
          <App />
        </Abertura>
      )}
    </React.StrictMode>,
  );

// No app instalado, o servidor liga junto com a janela (src-tauri/src/lib.rs):
// as telas esperam ele responder, em vez de abrirem dizendo "desligado". No dev
// (e no celular), monta na hora, como sempre.
if (noApp && !import.meta.env.DEV) {
  if (!ehJanelaChamada && !ehJanelaLegenda) {
    tela.render(
      <div className="flex h-screen items-center justify-center text-text-secondary" style={{ fontSize: 13 }}>
        Ligando o Solis…
      </div>,
    );
  }
  void esperarServidor().then(montar);
} else {
  montar();
}
