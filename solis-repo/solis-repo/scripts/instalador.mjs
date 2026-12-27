// O instalador do Solis (`npm run instalador`): monta a pasta do servidor
// (scripts/montar-servidor.py: o Python, as bibliotecas, o código e o Node) e
// gera o instalador do Windows com ela dentro (tauri.instalador.conf.json, que
// só junta os recursos e o NSIS por cima do tauri.conf.json). O `tauri dev`
// segue igual: sem a pasta, o app usa o `npm run backend`.
//
// Sai em src-tauri/target/release/bundle/nsis/Solis_<versão>_x64-setup.exe.
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const repo = join(dirname(fileURLToPath(import.meta.url)), '..');
const python = join(repo, 'backend', '.venv', 'Scripts', 'python.exe');
if (!existsSync(python)) {
  console.error('O instalador leva o .venv de backend/, e ele não existe (ver backend/subir.mjs).');
  process.exit(1);
}

const rodar = (programa, args) => {
  const r = spawnSync(programa, args, { cwd: repo, stdio: 'inherit', shell: programa === 'npx' });
  if (r.status !== 0) process.exit(r.status ?? 1);
};

rodar(python, [join('scripts', 'montar-servidor.py')]);
rodar('npx', ['tauri', 'build', '--config', join('src-tauri', 'tauri.instalador.conf.json')]);
