// O Python do .venv, pra quem liga o servidor (subir.mjs e junto.mjs).
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const pasta = dirname(fileURLToPath(import.meta.url));
export const python = [join(pasta, '.venv', 'Scripts', 'python.exe'), join(pasta, '.venv', 'bin', 'python')].find(existsSync);
export const SEM_VENV =
  'O servidor do Solis precisa do .venv em backend/, e ele não existe.\n' +
  'Uma vez só, na pasta backend:\n' +
  '  python -m venv .venv\n' +
  '  .venv\\Scripts\\Activate.ps1   (no Linux: source .venv/bin/activate)\n' +
  '  pip install -r requirements.txt -r requirements-dev.txt';
