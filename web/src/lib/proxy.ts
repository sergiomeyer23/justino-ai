/** Regras do proxy same-origin para o backend (testáveis sem subir servidor). */
export const MAX_CORPO = 8 * 1024; // 8 KB: a maior consulta tem 500 caracteres
export const TIMEOUT_MS = 190_000; // a geração local pode levar até ~60 s; o backend interrompe em 180 s

const PERMITIDAS: { metodo: "GET" | "POST"; padrao: RegExp }[] = [
  { metodo: "GET", padrao: /^api\/status$/ },
  { metodo: "GET", padrao: /^api\/unidade\/[^?#]{1,300}$/ },
  { metodo: "GET", padrao: /^api\/norma\/[^/?#]{1,200}$/ },
  { metodo: "POST", padrao: /^api\/(perguntar|busca|feedback)$/ },
];

export function permitida(metodo: string, caminho: string): boolean {
  if (caminho.split("/").some((p) => p === ".." || p === ".")) return false;
  return PERMITIDAS.some((r) => r.metodo === metodo && r.padrao.test(caminho));
}

/** Pedido do navegador só vale se vier da própria origem (defesa contra outra página abrindo o app local). */
export function mesmaOrigem(origin: string | null, host: string | null): boolean {
  if (!origin) return true; // chamadas sem Origin (ex.: GET da própria página)
  try {
    return !!host && new URL(origin).host === host;
  } catch {
    return false;
  }
}

export function erroJson(status: number, codigo: string, mensagem: string): Response {
  return new Response(JSON.stringify({ erro: { codigo, mensagem } }), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}
