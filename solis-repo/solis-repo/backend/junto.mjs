// O servidor do Solis liga junto com a tela no desenvolvimento (31/12/2026): `npm run dev`, `npm run tauri dev` e o
// scripts/app-dev.ps1. Antes pedia outro terminal com `npm run backend`, e quem esquecia achava o Solis "desligado".
//
// - Já tem um na porta (o `npm run backend`, o app instalado): usa o que está lá, e não o desliga no fim.
// - Roda o mesmo `solis.no_app` do app instalado: a tela segura o stdin dele e, quando ela fecha ou é morta, ele desliga
//   sozinho. Sem --reload: no Windows ele manda um Ctrl+C pro console inteiro, e levaria a tela junto. Pra mexer no
//   Python com ele recarregando, `npm run backend` antes.
// - Se cair, liga de novo, até 5 vezes seguidas, como o app.
// - SOLIS_SEM_SERVIDOR=1 deixa só a tela.
import { spawn } from 'node:child_process';
import { connect } from 'node:net';
import { pasta, python, SEM_VENV } from './venv.mjs';

const PORTA = 8765;
const SEGUIDAS = 5;
const ESPERA = 20_000; // a tela abre com o servidor já de pé; passou disso, abre assim mesmo

const dormir = (ms) => new Promise((r) => setTimeout(r, ms));

export function portaOcupada(porta) {
  return new Promise((r) => {
    const s = connect({ port: porta, host: '127.0.0.1' });
    const fim = (sim) => (s.destroy(), r(sim));
    s.once('connect', () => fim(true)).once('error', () => fim(false)).setTimeout(500, () => fim(false));
  });
}

const dePe = (porta) => fetch(`http://127.0.0.1:${porta}/saude`, { signal: AbortSignal.timeout(1000) }).then((r) => r.ok, () => false);

/** Liga e fica de olho. Devolve quando ele respondeu, e como soltar. */
export async function ligarJunto({ porta = PORTA, diz = console.log } = {}) {
  if (await portaOcupada(porta)) {
    diz('O servidor do Solis já estava ligado.');
    return { desligar() {} };
  }
  if (!python) {
    diz(SEM_VENV);
    return { desligar() {} };
  }
  let filho, saindo = false, quedas = 0;
  const ligar = () => {
    const desde = Date.now();
    // SOLIS_NO_APP=0: aqui, fechar a janela mata o servidor sem calma, e isso não é queda (quedas.py).
    filho = spawn(python, ['-m', 'solis.no_app', String(porta)], {
      cwd: pasta, stdio: ['pipe', 'inherit', 'inherit'], env: { ...process.env, SOLIS_NO_APP: '0', PYTHONIOENCODING: 'utf-8' },
    });
    filho.stdin.on('error', () => {}); // ele saiu antes de nós
    filho.once('error', (e) => diz(`O servidor do Solis não ligou: ${e.message}`));
    filho.once('exit', async () => {
      if (saindo) return;
      quedas = Date.now() - desde > 60_000 ? 1 : quedas + 1;
      if (quedas > SEGUIDAS) return diz('O servidor do Solis caiu várias vezes seguidas. O motivo está logo acima.');
      await dormir(2000);
      if (!saindo && !(await portaOcupada(porta))) ligar();
    });
  };
  ligar();
  for (const ate = Date.now() + ESPERA; Date.now() < ate && quedas <= SEGUIDAS; await dormir(200)) {
    if (await dePe(porta)) {
      diz('O servidor do Solis ligou.');
      break;
    }
  }
  return { desligar() { saindo = true; filho.stdin.end(); } };
}

/** O plugin do Vite (vite.config.ts). */
export function servidorJunto() {
  return {
    name: 'solis-servidor-junto',
    apply: 'serve',
    async configureServer() {
      // O Vite chama de novo quando o vite.config.ts muda: o servidor segue o mesmo.
      if (!process.env.SOLIS_SEM_SERVIDOR) globalThis.__solisJunto ??= await ligarJunto();
    },
  };
}
