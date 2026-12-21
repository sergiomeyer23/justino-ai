import type { Fonte } from "./types";

export type Trecho = { tipo: "texto"; texto: string } | { tipo: "cit"; id: string; texto: string };

/** Divide a resposta em texto e marcadores [E#]. Só vira link o marcador que existe nas fontes; o resto fica como texto. */
export function dividirCitacoes(texto: string, fontes: Pick<Fonte, "id">[]): Trecho[] {
  const ids = new Set(fontes.map((f) => f.id).filter(Boolean) as string[]);
  const out: Trecho[] = [];
  for (const parte of texto.split(/(\[E\d+\])/)) {
    if (!parte) continue;
    const m = /^\[(E\d+)\]$/.exec(parte);
    if (m && ids.has(m[1])) out.push({ tipo: "cit", id: m[1], texto: parte });
    else out.push({ tipo: "texto", texto: parte });
  }
  return out;
}

export function linkUnidade(unitId: string): string {
  return `/unidade/${encodeURIComponent(unitId)}`;
}

export function linkNorma(normId: string): string {
  return `/norma/${encodeURIComponent(normId)}`;
}

/** Decodifica o parâmetro de rota com segurança (o Next pode entregá-lo codificado ou não). */
export function decodificar(valor: string): string {
  try {
    return decodeURIComponent(valor);
  } catch {
    return valor;
  }
}

/** Só aceita http(s) como link externo. */
export function linkExterno(url: string | null | undefined): string | null {
  return url && /^https?:\/\/[^\s]+$/.test(url) ? url : null;
}
