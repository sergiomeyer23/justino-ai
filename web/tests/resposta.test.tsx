import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RespostaView } from "@/components/RespostaView";
import { fonte, respostaOk } from "./fixtures";

describe("RespostaView", () => {
  it("marcador [E1] vira link para a fonte; [E7] inexistente fica como texto", () => {
    const { container } = render(<RespostaView r={respostaOk} />);
    const link = screen.getByRole("link", { name: "Ir para a fonte E1" });
    expect(link).toHaveAttribute("href", "#fonte-E1");
    expect(container.querySelector("#fonte-E1")).not.toBeNull();
    expect(screen.queryByRole("link", { name: /E7/ })).toBeNull();
    expect(container.textContent).toContain("[E7]");
  });
  it("texto do modelo é renderizado como texto, nunca como HTML", () => {
    const r = { ...respostaOk, resposta: '<img src=x onerror="alert(1)"><script>alert(2)</script> [E1]' };
    const { container } = render(<RespostaView r={r} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(container.textContent).toContain("<script>alert(2)</script>");
  });
  it("trecho com HTML vindo do acervo também é texto", () => {
    const { container } = render(<RespostaView r={{ ...respostaOk, fontes: [{ ...fonte, trecho: "<b onmouseover=x>negrito</b>" }] }} />);
    expect(container.querySelector("b")).toBeNull();
  });
  it("não exibe nenhum indicador de confiança", () => {
    const { container } = render(<RespostaView r={respostaOk} />);
    expect(container.textContent).not.toMatch(/confian|certeza|probabilidade|\d+\s?%/i);
  });
  it("mostra a abstenção por norma só mencionada, com a explicação e sem texto de resposta", () => {
    const r = { ...respostaOk, abstem: true, resposta: null, fontes: [], categoria_abstencao: "apenas_mencionada" as const, motivo_abstencao: "Lei nº 14.133 não está no acervo como documento.",
      referencias_consultadas: [{ referencia: "Lei nº 14.133", presenca: "apenas_mencionada", norm_ids: [], classe_juridica: null, observacao: null, n_mencoes: 20, mencoes: [{ unit_id: "BR-DL-2848:art.337D", norma_que_cita: "Código Penal" }] }] };
    render(<RespostaView r={r} />);
    expect(screen.getByRole("status")).toHaveTextContent("não está no acervo como documento");
    expect(screen.getByText("Só citada por outros textos")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Código Penal/ })).toHaveAttribute("href", "/unidade/BR-DL-2848%3Aart.337D");
    expect(screen.queryByText("Resposta gerada por IA local")).toBeNull();
  });
  it("resposta descartada pela validação mostra os trechos consultados com título que não sugere resposta", () => {
    render(<RespostaView r={{ ...respostaOk, abstem: true, resposta: null, categoria_abstencao: "validacao", motivo_abstencao: "descartada" }} />);
    expect(screen.getByRole("heading", { name: /Trechos consultados \(não sustentam uma resposta\)/ })).toBeInTheDocument();
  });
  it("aviso de súmula cancelada aparece em destaque e o selo tem texto, não só cor", () => {
    const f = { ...fonte, avisos: ["ATENÇÃO: súmula CANCELADA"], status: { ...fonte.status, classe: "sumula_cancelada", rotulo: "Súmula cancelada", gravidade: "critico" as const } };
    render(<RespostaView r={{ ...respostaOk, fontes: [f], avisos: ["Súmula 528: CANCELADA"] }} />);
    expect(screen.getAllByText(/Súmula cancelada/).length).toBeGreaterThan(0);
    expect(screen.getByLabelText("Avisos de vigência")).toHaveTextContent("CANCELADA");
  });
  it("modo trechos não finge ser resposta de IA", () => {
    render(<RespostaView r={{ ...respostaOk, modo: "trechos", resposta: null, modelo: null }} />);
    expect(screen.getByText(/Não há texto gerado por IA/)).toBeInTheDocument();
  });
  it("link oficial só quando existe; senão avisa", () => {
    render(<RespostaView r={{ ...respostaOk, fontes: [{ ...fonte, link_oficial: "https://normas.leg.br/x" }, { ...fonte, id: "E2", unit_id: "X:1" }] }} />);
    const ext = screen.getByRole("link", { name: /Fonte oficial/ });
    expect(ext).toHaveAttribute("rel", expect.stringContaining("noopener"));
    expect(screen.getByText("Sem link oficial no acervo")).toBeInTheDocument();
  });
});
