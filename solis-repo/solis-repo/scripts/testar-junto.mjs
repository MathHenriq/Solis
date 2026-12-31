// Confere que a tela liga o servidor junto (backend/junto.mjs), como no scripts/app-dev.ps1. Precisa das portas livres.
//   node scripts/testar-junto.mjs
import { execFileSync, spawn } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { portaOcupada } from '../backend/junto.mjs';

const SERVIDOR = 8765, TELA = 1420, windows = process.platform === 'win32';
const pasta = mkdtempSync(join(tmpdir(), 'solis-junto-'));
const env = { ...process.env, SOLIS_BANCO: join(pasta, 'teste.db'), SOLIS_COFRE_ARQUIVO: join(pasta, 'cofre.chave'), SOLIS_AVISOS: '0' };
const dormir = (ms) => new Promise((r) => setTimeout(r, ms));
// O Vite escuta em "localhost", que no Windows pode ser só o IPv6: aqui o que vale é responder, como a janela do app pede.
const responde = (url) => fetch(url, { signal: AbortSignal.timeout(1500) }).then((r) => r.ok, () => false);
const saude = () => responde(`http://127.0.0.1:${SERVIDOR}/saude`);
const tela = () => responde(`http://localhost:${TELA}/`);

async function ate(oque, faz, segundos) {
  const t = Date.now();
  while (Date.now() - t < segundos * 1000) {
    if (await faz()) return console.log(`ok    ${oque} (${((Date.now() - t) / 1000).toFixed(1)} s)`);
    await dormir(150);
  }
  throw new Error(`FALHOU ${oque}: passou de ${segundos} s`);
}

/** O processo que escuta numa porta. */
function dono(porta) {
  if (!windows) return Number(execFileSync('sh', ['-c', `for p in /proc/[0-9]*; do tr '\\0' ' ' < $p/cmdline 2>/dev/null | grep -q '${porta === TELA ? 'bin/vite' : 'solis.no_app'}' && basename $p; done | head -1`]).toString());
  return Number(execFileSync('powershell', ['-NoProfile', '-Command', `(Get-NetTCPConnection -LocalPort ${porta} -State Listen | Select-Object -First 1).OwningProcess`]).toString());
}
const matar = (pid) => (windows ? execFileSync('taskkill', ['/F', '/PID', String(pid)]) : process.kill(pid, 'SIGKILL'));
const abrir = () => spawn('npm', ['run', 'dev'], { cwd: join(import.meta.dirname, '..'), env, stdio: 'inherit', shell: windows });

let falhou = 0;
try {
  if ((await portaOcupada(SERVIDOR)) || (await tela())) throw new Error('as portas 8765 e 1420 precisam estar livres');
  abrir();
  await ate('a tela abre', tela, 60);
  if (!(await saude())) throw new Error('FALHOU a tela abriu com o servidor desligado');
  console.log('ok    e o servidor já estava de pé');
  matar(dono(SERVIDOR));
  await ate('o servidor cai', async () => !(await saude()), 5);
  await ate('e volta sozinho', saude, 40);
  matar(dono(TELA)); // à força, sem dar chance de despedida
  await ate('a tela morre', async () => !(await tela()), 10);
  await ate('e o servidor desliga junto', async () => !(await portaOcupada(SERVIDOR)), 20);
} catch (e) {
  console.log(e.message);
  falhou = 1;
  for (const p of [TELA, SERVIDOR]) try { matar(dono(p)); } catch { /* já não havia */ }
}
process.exit(falhou);
