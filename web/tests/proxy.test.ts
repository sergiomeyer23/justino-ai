import { describe, expect, it } from "vitest";
import { mesmaOrigem, permitida } from "@/lib/proxy";

describe("lista de rotas permitidas", () => {
  it("aceita só as rotas v1 com o método certo", () => {
    expect(permitida("GET", "api/status")).toBe(true);
    expect(permitida("POST", "api/perguntar")).toBe(true);
    expect(permitida("POST", "api/busca")).toBe(true);
    expect(permitida("POST", "api/feedback")).toBe(true);
    expect(permitida("GET", "api/unidade/BR-CF1988%3Aart.5")).toBe(true);
    expect(permitida("GET", "api/norma/BR-CF1988")).toBe(true);
  });
  it("recusa método trocado, rotas legadas, documentação e travessia de caminho", () => {
    expect(permitida("GET", "api/perguntar")).toBe(false);
    expect(permitida("POST", "api/status")).toBe(false);
    expect(permitida("GET", "search")).toBe(false);
    expect(permitida("GET", "docs")).toBe(false);
    expect(permitida("GET", "api/unidade/../../docs")).toBe(false);
    expect(permitida("GET", "api/norma/a/b")).toBe(false);
    expect(permitida("DELETE", "api/feedback")).toBe(false);
  });
});

describe("origem", () => {
  it("aceita a própria origem ou ausência de Origin", () => {
    expect(mesmaOrigem(null, "127.0.0.1:3000")).toBe(true);
    expect(mesmaOrigem("http://127.0.0.1:3000", "127.0.0.1:3000")).toBe(true);
  });
  it("recusa outra origem, porta diferente e Origin inválido", () => {
    expect(mesmaOrigem("https://evil.example", "127.0.0.1:3000")).toBe(false);
    expect(mesmaOrigem("http://127.0.0.1:4000", "127.0.0.1:3000")).toBe(false);
    expect(mesmaOrigem("lixo", "127.0.0.1:3000")).toBe(false);
    expect(mesmaOrigem("http://127.0.0.1:3000", null)).toBe(false);
  });
});
