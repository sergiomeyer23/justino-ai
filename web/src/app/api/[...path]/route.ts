import { erroJson, MAX_CORPO, mesmaOrigem, permitida, TIMEOUT_MS } from "@/lib/proxy";
import { CABECALHO_ACESSO, codigoDoCookie, publico } from "@/lib/publico";

export const dynamic = "force-dynamic";
export const maxDuration = 120; // o servidor gratuito da API pode levar até ~1 min para acordar
const BACKEND = (process.env.JUSTINO_BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

async function encaminhar(req: Request, ctx: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const { path } = await ctx.params;
  const metodo = req.method;
  if (!permitida(metodo, "api/" + path.join("/"))) return erroJson(404, "nao_encontrado", "Recurso não encontrado.");
  if (!mesmaOrigem(req.headers.get("origin"), req.headers.get("host"))) return erroJson(403, "origem_invalida", "Origem não permitida.");

  let codigo: string | null = null;
  if (publico()) {
    codigo = codigoDoCookie(req.headers.get("cookie"));
    if (!codigo) return erroJson(401, "acesso_negado", "Código de acesso ausente ou incorreto.");
  }

  let corpo: string | undefined;
  if (metodo === "POST") {
    corpo = await req.text();
    if (new TextEncoder().encode(corpo).length > MAX_CORPO) return erroJson(413, "corpo_grande", "Pedido grande demais.");
  }
  const destino = `${BACKEND}/api/${path.map((p) => encodeURIComponent(p)).join("/")}`;
  const limite = AbortSignal.timeout(TIMEOUT_MS);
  try {
    const r = await fetch(destino, {
      method: metodo,
      body: corpo,
      headers: { ...(corpo !== undefined ? { "content-type": "application/json" } : {}), ...(codigo ? { [CABECALHO_ACESSO]: codigo } : {}) },
      signal: AbortSignal.any([limite, req.signal]),
      cache: "no-store",
    });
    return new Response(await r.text(), { status: r.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  } catch (e) {
    if (limite.aborted) return erroJson(504, "timeout", "A resposta demorou demais e foi interrompida.");
    if (req.signal.aborted) return erroJson(499, "cancelado", "Consulta cancelada.");
    void e;
    return erroJson(502, "backend_fora", publico() ? "O servidor do JUSTINO não está respondendo agora. Tente de novo em instantes." : "O servidor do JUSTINO não está respondendo neste computador.");
  }
}

export { encaminhar as GET, encaminhar as POST };
