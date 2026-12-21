import { afterEach, describe, expect, it, vi } from "vitest";
import { GET, POST } from "@/app/api/[...path]/route";

const ctx = (...path: string[]) => ({ params: Promise.resolve({ path }) });
const req = (url: string, init?: RequestInit) => new Request(`http://127.0.0.1:3000${url}`, { headers: { host: "127.0.0.1:3000", ...(init?.headers ?? {}) }, ...init });

afterEach(() => vi.restoreAllMocks());

describe("proxy /api", () => {
  it("rota fora da lista dá 404 sem chamar o backend", async () => {
    const f = vi.spyOn(globalThis, "fetch");
    const r = await GET(req("/api/search"), ctx("search"));
    expect(r.status).toBe(404);
    expect(f).not.toHaveBeenCalled();
  });
  it("origem estranha dá 403", async () => {
    const f = vi.spyOn(globalThis, "fetch");
    const r = await POST(req("/api/busca", { method: "POST", body: "{}", headers: { origin: "https://evil.example" } }), ctx("busca"));
    expect(r.status).toBe(403);
    expect(f).not.toHaveBeenCalled();
  });
  it("corpo grande demais dá 413", async () => {
    const f = vi.spyOn(globalThis, "fetch");
    const r = await POST(req("/api/busca", { method: "POST", body: "x".repeat(9000) }), ctx("busca"));
    expect(r.status).toBe(413);
    expect(f).not.toHaveBeenCalled();
  });
  it("repassa status e corpo do backend, sem cabeçalhos do cliente", async () => {
    const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response('{"erro":{"codigo":"ocupado","mensagem":"m"}}', { status: 429 }));
    const r = await POST(req("/api/perguntar", { method: "POST", body: '{"pergunta":"ab"}', headers: { cookie: "segredo=1", authorization: "Bearer x" } }), ctx("perguntar"));
    expect(r.status).toBe(429);
    expect((await r.json()).erro.codigo).toBe("ocupado");
    const [url, init] = f.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://127.0.0.1:8000/api/perguntar");
    expect(JSON.stringify(init.headers)).not.toMatch(/cookie|authorization|segredo/i);
  });
  it("codifica o id da unidade ao chamar o backend", async () => {
    const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    await GET(req("/api/unidade/BR-CF1988%3Aart.5"), ctx("unidade", "BR-CF1988:art.5"));
    expect((f.mock.calls[0] as [string])[0]).toBe("http://127.0.0.1:8000/api/unidade/BR-CF1988%3Aart.5");
  });
  it("backend desligado dá 502 com mensagem clara e sem detalhes internos", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("fetch failed ECONNREFUSED 127.0.0.1:8000"));
    const r = await GET(req("/api/status"), ctx("status"));
    const j = await r.json();
    expect(r.status).toBe(502);
    expect(j.erro.codigo).toBe("backend_fora");
    expect(JSON.stringify(j)).not.toMatch(/ECONNREFUSED|127\.0\.0\.1/);
  });
});
