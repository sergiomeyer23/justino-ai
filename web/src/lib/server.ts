import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { CABECALHO_ACESSO, codigoDoCookie, publico } from "./publico";
import type { ErroApi } from "./types";

const BACKEND = (process.env.JUSTINO_BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export type Resultado<T> = { ok: true; dados: T } | { ok: false; status: number; erro: ErroApi };

/** Busca no backend a partir do servidor Next.js (páginas de leitura). Nunca lança: a página mostra o erro. */
export async function buscarNoBackend<T>(caminho: string): Promise<Resultado<T>> {
  const pub = publico();
  let codigo: string | null = null;
  if (pub) {
    codigo = codigoDoCookie((await cookies()).toString());
    if (!codigo) redirect("/acesso");
  }
  let res: Resultado<T>;
  try {
    const r = await fetch(`${BACKEND}${caminho}`, { cache: "no-store", signal: AbortSignal.timeout(pub ? 100_000 : 15_000), headers: codigo ? { [CABECALHO_ACESSO]: codigo } : undefined });
    const corpo = await r.json().catch(() => null);
    res = !r.ok
      ? { ok: false, status: r.status, erro: corpo?.erro ?? { codigo: "erro_http", mensagem: `Erro ${r.status} do servidor${pub ? "" : " local"}.` } }
      : { ok: true, dados: corpo as T };
  } catch {
    res = { ok: false, status: 0, erro: { codigo: "backend_fora", mensagem: pub ? "O servidor do JUSTINO não está respondendo agora. Tente de novo em instantes." : "O servidor do JUSTINO não está respondendo neste computador. Inicie o backend (veja o README)." } };
  }
  if (pub && !res.ok && res.status === 401) redirect("/acesso"); // código revogado ou trocado
  return res;
}
