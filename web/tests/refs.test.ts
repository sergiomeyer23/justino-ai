import { describe, expect, it } from "vitest";
import { decodificar, dividirCitacoes, linkExterno, linkNorma, linkUnidade } from "@/lib/refs";

describe("citações [E#]", () => {
  it("só vira link o marcador que existe nas fontes", () => {
    const t = dividirCitacoes("A. [E1] B. [E9] C.", [{ id: "E1" }, { id: "E2" }]);
    expect(t.filter((x) => x.tipo === "cit").map((x) => x.texto)).toEqual(["[E1]"]);
    expect(t.map((x) => x.texto).join("")).toBe("A. [E1] B. [E9] C.");
  });
  it("texto sem marcador fica inteiro", () => {
    expect(dividirCitacoes("sem citação", [])).toEqual([{ tipo: "texto", texto: "sem citação" }]);
  });
});

describe("links", () => {
  it("codifica o id da unidade e decodifica de volta", () => {
    const id = "BR-CF1988:art.5";
    expect(linkUnidade(id)).toBe("/unidade/BR-CF1988%3Aart.5");
    expect(decodificar("BR-CF1988%3Aart.5")).toBe(id);
    expect(decodificar("%E0%A4%A")).toBe("%E0%A4%A"); // inválido não lança
    expect(linkNorma("A B")).toBe("/norma/A%20B");
  });
  it("link externo só http(s)", () => {
    expect(linkExterno("https://normas.leg.br/x")).toBe("https://normas.leg.br/x");
    expect(linkExterno("javascript:alert(1)")).toBeNull();
    expect(linkExterno("/caminho/local/arquivo.pdf")).toBeNull();
    expect(linkExterno("SAPL Cascavel")).toBeNull();
    expect(linkExterno(null)).toBeNull();
  });
});
