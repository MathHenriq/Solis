// Sobe o servidor do Solis com o Python do .venv — é o `npm run backend`.
//
// No dia a dia não precisa: a tela liga o servidor junto (junto.mjs). Este é pra
// mexer no Python, porque recarrega ao salvar.
//
// Antes o script chamava `python` do PATH, e sem o .venv ativado o servidor
// subia com o Python do sistema, com outras bibliotecas (visto no notebook,
// 1º/11/2026). Aqui o .venv é procurado direto, e sem ele o servidor NÃO sobe:
// melhor parar dizendo o que fazer do que rodar com o Python errado.
//
//   npm run backend                 # 127.0.0.1:8765, recarregando ao salvar
//   npm run backend -- --port 8766  # o que vier depois do -- vai pro uvicorn
import { spawn } from 'node:child_process';
import { pasta, python, SEM_VENV } from './venv.mjs';

if (!python) {
  console.error(SEM_VENV);
  process.exit(1);
}

// Opção repetida no uvicorn vale a última: um --port depois do -- troca a padrão.
const args = ['-m', 'uvicorn', 'solis.main:app', '--host', '127.0.0.1', '--port', '8765', '--reload', ...process.argv.slice(2)];
const servidor = spawn(python, args, { cwd: pasta, stdio: 'inherit' });
servidor.on('exit', (codigo, sinal) => process.exit(sinal ? 1 : (codigo ?? 0)));
// Ctrl+C NÃO é repassado: ele já chega sozinho a todos os processos do
// console (e do grupo, no Linux). Repassar matava o servidor a cada
// recarregamento — no Windows o --reload reinicia o processo mandando um
// Ctrl+C pro console inteiro, e este script o tomava como "pare" (visto em
// 08/11/2026). Aqui ele só é ignorado, e o script sai quando o servidor sair.
process.on('SIGINT', () => {});
process.on('SIGTERM', () => servidor.kill('SIGTERM'));
