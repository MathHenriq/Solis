import { useSyncExternalStore } from 'react';
import { guardarPessoa, lerPessoa, type Pessoa } from './servidor';

/** O nome de quem usa este Solis (backend/solis/pessoa.py): dito na primeira
 *  abertura, mudado em Configurações → Geral. Um lugar só na tela: a saudação, a
 *  barra lateral e as amostras de voz leem daqui, e mudam juntas. */

let nome: string | null = null;
const ouvintes = new Set<() => void>();

function definir(novo: string | null) {
  nome = novo;
  ouvintes.forEach((avisar) => avisar());
}

/** Pergunta ao servidor quem usa. null: servidor desligado. */
export async function carregarPessoa(): Promise<Pessoa | null> {
  const p = await lerPessoa();
  if (p) definir(p.nome);
  return p;
}

/** Guarda o nome novo; false se o servidor não guardou. */
export async function mudarNome(novo: string): Promise<boolean> {
  const p = await guardarPessoa(novo);
  if (p) definir(p.nome);
  return p !== null;
}

export const nomeDaPessoa = () => nome;

export function useNome(): string | null {
  return useSyncExternalStore((avisar) => {
    ouvintes.add(avisar);
    return () => ouvintes.delete(avisar);
  }, nomeDaPessoa);
}
