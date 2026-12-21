import { describe, expect, it } from "vitest";
import { contraste, PALETA as P } from "@/lib/contrast";

describe("contraste (WCAG AA = 4,5:1 para texto)", () => {
  const pares: [string, string, string][] = [
    ["texto principal sobre branco", P.marinho, P.branco],
    ["texto principal sobre fundo cinza", P.marinho, P.cinzaFundo],
    ["texto secundário sobre branco", P.cinzaTexto, P.branco],
    ["texto secundário sobre fundo cinza", P.cinzaTexto, P.cinzaFundo],
    ["branco sobre marinho (botão, topo)", P.branco, P.marinho],
    ["branco sobre marinho claro (faixa de aviso)", P.branco, P.marinhoClaro],
    ["dourado discreto sobre marinho (decoração/logo)", P.douradoDiscreto, P.marinho],
    ["dourado escuro sobre branco (marcador [E#])", P.douradoEscuro, P.branco],
    ["vermelho sobre fundo crítico", P.vermelho, "#FBEAEA"],
    ["âmbar sobre fundo de atenção", "#7A4B00", "#FFF4DC"],
    ["verde sobre fundo informativo", P.verde, "#E8F3EC"],
    ["cinza sobre fundo neutro", P.cinzaStatus, "#ECEFF3"],
    ["link marinho claro sobre branco", P.marinhoClaro, P.branco],
  ];
  it.each(pares)("%s", (_nome, fg, bg) => {
    expect(contraste(fg, bg)).toBeGreaterThanOrEqual(4.5);
  });
  it("o dourado discreto NÃO serve de texto sobre branco (por isso só é usado como filete)", () => {
    expect(contraste(P.douradoDiscreto, P.branco)).toBeLessThan(4.5);
  });
});
