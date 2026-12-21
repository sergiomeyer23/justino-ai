import type { ErroApi } from "./types";

const BACKEND = (process.env.JUSTINO_BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export type Resultado<T> = { ok: true; dados: T } | { ok: false; status: number; erro: ErroApi };

/** Busca no backend a partir do servidor Next.js (páginas de leitura). Nunca lança: a página mostra o erro. */
export async function buscarNoBackend<T>(caminho: string): Promise<Resultado<T>> {
  try {
    const r = await fetch(`${BACKEND}${caminho}`, { cache: "no-store", signal: AbortSignal.timeout(15_000) });
    const corpo = await r.json().catch(() => null);
    if (!r.ok) return { ok: false, status: r.status, erro: corpo?.erro ?? { codigo: "erro_http", mensagem: `Erro ${r.status} do servidor local.` } };
    return { ok: true, dados: corpo as T };
  } catch {
    return { ok: false, status: 0, erro: { codigo: "backend_fora", mensagem: "O servidor do JUSTINO não está respondendo neste computador. Inicie o backend (veja o README)." } };
  }
}
