import { describe, expect, it } from "vitest";
import * as h from "@/lib/history";

const base = { tipo: "pergunta" as const, consulta: "q", esferas: [], fontes: [] };

describe("histórico local", () => {
  it("adiciona, remove e limpa", () => {
    const a = h.adicionar({ ...base, consulta: "um" })!;
    h.adicionar({ ...base, consulta: "dois" });
    expect(h.ler().map((i) => i.consulta)).toEqual(["dois", "um"]);
    h.remover(a.id);
    expect(h.ler().map((i) => i.consulta)).toEqual(["dois"]);
    h.limpar();
    expect(h.ler()).toEqual([]);
  });
  it("pausado não grava", () => {
    h.definirPausa(true);
    expect(h.adicionar(base)).toBeNull();
    expect(h.ler()).toEqual([]);
    h.definirPausa(false);
    expect(h.adicionar(base)).not.toBeNull();
  });
  it("limita o tamanho e tolera dado corrompido", () => {
    for (let i = 0; i < h.MAX_ITENS + 5; i++) h.adicionar({ ...base, consulta: String(i) });
    expect(h.ler().length).toBe(h.MAX_ITENS);
    localStorage.setItem("justino.historico.v1", "{lixo");
    expect(h.ler()).toEqual([]);
  });
});
