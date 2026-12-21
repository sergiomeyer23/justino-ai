import { CODIGO_MAX, CABECALHO_ACESSO, cookieDeEntrada, cookieDeSaida, publico } from "@/lib/publico";
import { erroJson, mesmaOrigem } from "@/lib/proxy";

export const dynamic = "force-dynamic";
export const maxDuration = 120; // o servidor gratuito da API pode levar até ~1 min para acordar
const BACKEND = (process.env.JUSTINO_BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const seguro = () => process.env.NODE_ENV === "production";

/** Entrar: confere o código na API (que é quem decide) e, se valer, guarda num cookie httpOnly. */
export async function POST(req: Request): Promise<Response> {
  if (!publico()) return erroJson(404, "nao_encontrado", "Recurso não encontrado.");
  if (!mesmaOrigem(req.headers.get("origin"), req.headers.get("host"))) return erroJson(403, "origem_invalida", "Origem não permitida.");
  let codigo = "";
  try {
    const t = await req.text();
    if (t.length > 1024) return erroJson(413, "corpo_grande", "Pedido grande demais.");
    codigo = String((JSON.parse(t) as { codigo?: unknown }).codigo ?? "").trim();
  } catch {
    return erroJson(422, "pedido_invalido", "Pedido inválido.");
  }
  if (!codigo || codigo.length > CODIGO_MAX) return erroJson(401, "acesso_negado", "Código de acesso ausente ou incorreto.");
  try {
    const r = await fetch(`${BACKEND}/api/status`, { headers: { [CABECALHO_ACESSO]: codigo }, cache: "no-store", signal: AbortSignal.timeout(110_000) });
    if (r.status === 429) return erroJson(429, "muitas_tentativas", "Muitas tentativas. Aguarde um minuto e tente de novo.");
    if (r.status === 401) return erroJson(401, "acesso_negado", "Código de acesso ausente ou incorreto.");
    if (!r.ok) return erroJson(502, "backend_fora", "O servidor do JUSTINO não respondeu. Tente de novo em instantes.");
  } catch {
    return erroJson(502, "backend_fora", "O servidor do JUSTINO não respondeu. Tente de novo em instantes.");
  }
  return new Response(JSON.stringify({ ok: true }), {
    status: 200,
    headers: { "content-type": "application/json", "cache-control": "no-store", "set-cookie": cookieDeEntrada(codigo, seguro()) },
  });
}

/** Sair: apaga o cookie. */
export async function DELETE(req: Request): Promise<Response> {
  if (!publico()) return erroJson(404, "nao_encontrado", "Recurso não encontrado.");
  if (!mesmaOrigem(req.headers.get("origin"), req.headers.get("host"))) return erroJson(403, "origem_invalida", "Origem não permitida.");
  return new Response(JSON.stringify({ ok: true }), { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store", "set-cookie": cookieDeSaida(seguro()) } });
}
