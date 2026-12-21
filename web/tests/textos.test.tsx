import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Acesso from "@/app/acesso/page";
import Sobre from "@/app/sobre/page";
import { RespostaView } from "@/components/RespostaView";
import { api, mensagemDeErro } from "@/lib/api";
import { fonte, respostaOk } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
});

const trechos = (cortado: boolean) => ({ ...respostaOk, modo: "trechos" as const, resposta: null, modelo: null, fontes: [{ ...fonte, trecho_truncado: cortado }] });
const CORTADO = "Trecho cortado: exceções e condições podem estar no restante.";

describe("textos sobre os limites", () => {
  it("modo trechos diz que o trecho pode não se aplicar; o aviso de corte só aparece se cortou", () => {
    render(<RespostaView r={trechos(true)} />);
    expect(screen.getByText(/não quer dizer que se apliquem ao seu caso. Isto não é orientação jurídica/)).toBeInTheDocument();
    expect(screen.getByText(CORTADO)).toBeInTheDocument();
    cleanup();
    render(<RespostaView r={trechos(false)} />);
    expect(screen.queryByText(CORTADO)).toBeNull();
  });
  it("telas de acesso e Sobre dizem o mesmo sobre a vigência", () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    for (const Pagina of [Acesso, Sobre]) {
      const { container } = render(<Pagina />);
      expect(container.textContent).toContain("Súmulas do STJ: situação conforme PDF de 05/12/2025, pode ter mudado.");
      cleanup();
    }
  });
  it("Sobre conta que a abstenção pode falhar", () => {
    const { container } = render(<Sobre />);
    expect(container.textContent).toContain("2 de 12 perguntas sem resposta no acervo");
    expect(container.textContent).not.toContain("prefere não responder a arriscar");
  });
});

describe("mensagens de erro", () => {
  const erroDe = async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("<html>500</html>", { status: 500 }));
    return mensagemDeErro(await api.status().catch((e) => e));
  };
  it("publicado: fala em tentar de novo, sem servidor local nem backend", async () => {
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    expect(await erroDe()).toBe("O servidor não respondeu direito (erro 500). Tente de novo em instantes.");
    expect(mensagemDeErro(new Error("x"))).toBe("Não consegui concluir a consulta. Tente de novo em instantes.");
  });
  it("sem rede: a mensagem publicada não fala em servidor local", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("fetch failed"));
    expect((await api.status().catch((e) => e)).message).toBe("Sem conexão com o servidor local.");
    vi.stubEnv("NEXT_PUBLIC_JUSTINO_PUBLICO", "1");
    expect((await api.status().catch((e) => e)).message).toBe("Sem conexão com o servidor. Tente de novo em instantes.");
  });
  it("uso local: mantém a pista do backend", async () => {
    expect(await erroDe()).toBe("Erro 500 do servidor local.");
    expect(mensagemDeErro(new Error("x"))).toMatch(/backend está ligado/);
  });
});
