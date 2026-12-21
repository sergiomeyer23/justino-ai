import { afterEach, describe, expect, it, vi } from "vitest";
import { codigoDoCookie, cookieDeEntrada, COOKIE_ACESSO } from "@/lib/publico";
import { GET, POST } from "@/app/api/[...path]/route";
import { POST as ENTRAR, DELETE as SAIR } from "@/app/api/acesso/route";
import { proxy } from "@/proxy";
import { NextRequest } from "next/server";

const ctx = (...path: string[]) => ({ params: Promise.resolve({ path }) });
const req = (url: string, init?: RequestInit) => new Request(`http://127.0.0.1:3000${url}`, { headers: { host: "127.0.0.1:3000", ...(init?.headers ?? {}) }, ...init });

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
});

describe("cookie do código de acesso", () => {
  it("lê o código do cabeçalho Cookie e ignora lixo", () => {
    expect(codigoDoCookie(`a=1; ${COOKIE_ACESSO}=abc%20123; b=2`)).toBe("abc 123");
    expect(codigoDoCookie("a=1")).toBeNull();
    expect(codigoDoCookie(null)).toBeNull();
    expect(codigoDoCookie(`${COOKIE_ACESSO}=`)).toBeNull();
    expect(codigoDoCookie(`${COOKIE_ACESSO}=%E0%A4%A`)).toBeNull();
    expect(codigoDoCookie(`${COOKIE_ACESSO}=${"x".repeat(500)}`)).toBeNull();
  });
  it("o cookie é httpOnly, SameSite=Strict e Secure em produção", () => {
    const c = cookieDeEntrada("c;o d", true);
    expect(c).toMatch(/HttpOnly/);
    expect(c).toMatch(/SameSite=Strict/);
    expect(c).toMatch(/Secure/);
    expect(c).not.toContain("c;o d");
  });
});

describe("proxy /api na versão publicada", () => {
  it("sem cookie: 401 e o backend nem é chamado", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    const f = vi.spyOn(globalThis, "fetch");
    const r = await POST(req("/api/perguntar", { method: "POST", body: '{"pergunta":"ab"}' }), ctx("perguntar"));
    expect(r.status).toBe(401);
    expect((await r.json()).erro.codigo).toBe("acesso_negado");
    expect((await GET(req("/api/status"), ctx("status"))).status).toBe(401);
    expect(f).not.toHaveBeenCalled();
  });
  it("com cookie: repassa o código ao backend por cabeçalho, sem repassar o cookie", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    await GET(req("/api/status", { headers: { cookie: `${COOKIE_ACESSO}=meu-codigo; outro=segredo` } }), ctx("status"));
    const [, init] = f.mock.calls[0] as [string, RequestInit];
    expect(init.headers).toEqual({ "x-justino-codigo": "meu-codigo" });
    expect(JSON.stringify(init.headers)).not.toMatch(/segredo|cookie/i);
  });
  it("código errado: o 401 do backend chega ao navegador; 429 também", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    const ck = { cookie: `${COOKIE_ACESSO}=errado` };
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response('{"erro":{"codigo":"acesso_negado","mensagem":"m"}}', { status: 401 }));
    expect((await GET(req("/api/status", { headers: ck }), ctx("status"))).status).toBe(401);
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response('{"erro":{"codigo":"limite_por_minuto","mensagem":"m"}}', { status: 429 }));
    expect((await POST(req("/api/busca", { method: "POST", body: "{}", headers: ck }), ctx("busca"))).status).toBe(429);
  });
  it("rotas fora da lista (ex.: diagnóstico da API, docs) continuam 404", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    const f = vi.spyOn(globalThis, "fetch");
    const ck = { cookie: `${COOKIE_ACESSO}=x` };
    for (const p of [["docs"], ["openapi.json"], ["health"], ["acesso"]]) expect((await GET(req("/api/" + p.join("/"), { headers: ck }), ctx(...p))).status).toBe(404);
    expect(f).not.toHaveBeenCalled();
  });
  it("uso local: não exige cookie e não manda cabeçalho de código", async () => {
    const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    const r = await GET(req("/api/status"), ctx("status"));
    expect(r.status).toBe(200);
    expect((f.mock.calls[0] as [string, RequestInit])[1].headers).toEqual({});
  });
});

describe("entrar e sair", () => {
  const entrar = (codigo: unknown, headers: Record<string, string> = {}) => ENTRAR(req("/api/acesso", { method: "POST", body: JSON.stringify({ codigo }), headers }));
  it("uso local: a rota nem existe", async () => {
    expect((await entrar("x")).status).toBe(404);
  });
  it("código certo (a API aceita): grava cookie httpOnly", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    const r = await entrar("  bom  ");
    expect(r.status).toBe(200);
    expect(r.headers.get("set-cookie")).toMatch(/justino_acesso=bom;.*HttpOnly/);
    expect((f.mock.calls[0] as [string, RequestInit])[1].headers).toEqual({ "x-justino-codigo": "bom" });
    expect(await r.text()).not.toContain("bom");
  });
  it("código errado (a API recusa): 401 e nenhum cookie", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response('{"erro":{}}', { status: 401 }));
    const r = await entrar("ruim");
    expect(r.status).toBe(401);
    expect(r.headers.get("set-cookie")).toBeNull();
  });
  it("vazio, grande demais, origem estranha, limite e API fora: nenhum cookie", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    const f = vi.spyOn(globalThis, "fetch");
    for (const c of ["", "   ", "x".repeat(200)]) {
      const r = await entrar(c);
      expect(r.status).toBe(401);
      expect(r.headers.get("set-cookie")).toBeNull();
    }
    expect((await entrar("a", { origin: "https://evil.example" })).status).toBe(403);
    expect(f).not.toHaveBeenCalled();
    f.mockResolvedValueOnce(new Response("{}", { status: 429 }));
    const lim = await entrar("a");
    expect(lim.status).toBe(429);
    expect(lim.headers.get("set-cookie")).toBeNull();
    f.mockRejectedValueOnce(new TypeError("fetch failed ECONNREFUSED"));
    const fora = await entrar("a");
    expect(fora.status).toBe(502);
    expect(await fora.text()).not.toMatch(/ECONNREFUSED/);
  });
  it("sair apaga o cookie", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    const r = await SAIR(req("/api/acesso", { method: "DELETE" }));
    expect(r.headers.get("set-cookie")).toMatch(/Max-Age=0/);
  });
});

describe("portão das páginas", () => {
  const pag = (path: string, cookie?: string) => new NextRequest(`http://127.0.0.1:3000${path}`, { headers: cookie ? { cookie } : {} });
  it("versão publicada sem cookie: toda página vai para /acesso (inclusive /diagnostico)", () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    for (const p of ["/", "/pesquisa", "/historico", "/sobre", "/diagnostico", "/unidade/X", "/norma/Y"]) {
      const r = proxy(pag(p));
      expect(r.status).toBe(307);
      expect(new URL(r.headers.get("location")!).pathname).toBe("/acesso");
    }
  });
  it("a tela de acesso e a /api passam; com cookie a página passa; uso local passa", () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    expect(proxy(pag("/acesso")).headers.get("location")).toBeNull();
    expect(proxy(pag("/api/acesso")).headers.get("location")).toBeNull();
    expect(proxy(pag("/", `${COOKIE_ACESSO}=x`)).headers.get("location")).toBeNull();
    vi.unstubAllEnvs();
    expect(proxy(pag("/")).headers.get("location")).toBeNull();
  });
});
