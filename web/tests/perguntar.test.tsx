import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Perguntar } from "@/components/Perguntar";
import { ler } from "@/lib/history";
import { respostaOk } from "./fixtures";

const statusOk = { versao: "t", aviso: "x", acervo: { normas: 1, unidades: 1, por_esfera: {}, por_classe: null, por_presenca: null, baixado_ate: null }, recuperacao: "A", esferas: [],
  modelo: { nome: "ollama:teste", disponivel: true, configurado: true }, feedback: { gravavel: true }, depuracao: false, nota_atualidade: "" };
const json = (corpo: unknown, status = 200) => new Response(JSON.stringify(corpo), { status });

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

function mock(rotas: Record<string, () => Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (url) => {
    const f = rotas[String(url)];
    if (!f) throw new TypeError("sem rota " + String(url));
    return f();
  });
}

describe("Perguntar", () => {
  it("pergunta, mostra resposta com fonte e grava no histórico local", async () => {
    const f = mock({ "/api/status": () => json(statusOk), "/api/perguntar": () => json(respostaOk) });
    render(<Perguntar />);
    await waitFor(() => expect(screen.getByLabelText(/Resposta escrita pela IA local/)).toBeEnabled());
    fireEvent.click(screen.getByLabelText(/Resposta escrita pela IA local/));
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "igualdade perante a lei" } });
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    await screen.findByText("Resposta gerada por IA local");
    const corpo = JSON.parse((f.mock.calls.find((c) => c[0] === "/api/perguntar")![1] as RequestInit).body as string);
    expect(corpo).toEqual({ pergunta: "igualdade perante a lei", esferas: null, modo: "agente", aceite_externo: false });
    expect(ler()[0]).toMatchObject({ consulta: "igualdade perante a lei", tipo: "pergunta", abstem: false });
    expect(screen.getByRole("heading", { name: "Esta resposta ajudou?" })).toBeInTheDocument();
  });
  it("leva o foco e a rolagem até o resultado, sem animar para quem pede menos movimento", async () => {
    mock({ "/api/status": () => json(statusOk), "/api/perguntar": () => json(respostaOk) });
    const rolar = vi.fn();
    HTMLElement.prototype.scrollIntoView = rolar;
    for (const [menosMovimento, behavior] of [[false, "smooth"], [true, "auto"]] as const) {
      vi.stubGlobal("matchMedia", () => ({ matches: menosMovimento }));
      render(<Perguntar />);
      expect(rolar).not.toHaveBeenCalled();
      fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "igualdade perante a lei" } });
      fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
      const resultado = await screen.findByRole("region", { name: "Resultado" });
      await waitFor(() => expect(resultado).toHaveFocus());
      expect(rolar).toHaveBeenLastCalledWith({ block: "start", behavior });
      cleanup();
      rolar.mockClear();
    }
    vi.unstubAllGlobals();
    delete (HTMLElement.prototype as { scrollIntoView?: unknown }).scrollIntoView;
  });
  it("modelo indisponível: avisa e usa o modo de trechos como padrão", async () => {
    mock({ "/api/status": () => json({ ...statusOk, modelo: { nome: "ollama:teste", disponivel: false, configurado: true } }) });
    render(<Perguntar />);
    await screen.findByText(/modelo de linguagem local não está disponível/);
    expect(screen.getByLabelText(/Só trechos do acervo/)).toBeChecked();
    expect(screen.getByLabelText(/Resposta escrita pela IA local/)).toBeDisabled();
  });
  it("mostra o erro do backend em linguagem clara (429 ocupado)", async () => {
    mock({ "/api/status": () => json(statusOk), "/api/perguntar": () => json({ erro: { codigo: "ocupado", mensagem: "Já existe uma resposta." } }, 429) });
    render(<Perguntar />);
    await screen.findByLabelText(/Resposta escrita pela IA local/);
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "qualquer coisa" } });
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Aguarde terminar");
    expect(ler()).toEqual([]);
  });
  it("backend fora do ar: orienta o que fazer", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("falhou"));
    render(<Perguntar />);
    expect((await screen.findAllByRole("alert"))[0]).toHaveTextContent(/não está respondendo/);
  });
  it("não envia pergunta curta e filtros de esfera vão no pedido", async () => {
    const f = mock({ "/api/status": () => json(statusOk), "/api/perguntar": () => json(respostaOk) });
    render(<Perguntar />);
    await screen.findByLabelText(/Resposta escrita pela IA local/);
    expect(screen.getByRole("button", { name: "Perguntar" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "consumidor" } });
    fireEvent.click(screen.getByLabelText("Federal"));
    fireEvent.click(screen.getByLabelText(/Só trechos do acervo/));
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    await waitFor(() => expect(f.mock.calls.some((c) => c[0] === "/api/perguntar")).toBe(true));
    const corpo = JSON.parse((f.mock.calls.find((c) => c[0] === "/api/perguntar")![1] as RequestInit).body as string);
    expect(corpo).toEqual({ pergunta: "consumidor", esferas: ["federal"], modo: "trechos", aceite_externo: false });
  });
  it("sem lugar para guardar, o formulário de comentário não aparece", async () => {
    mock({ "/api/status": () => json({ ...statusOk, feedback: { gravavel: false } }), "/api/perguntar": () => json(respostaOk) });
    render(<Perguntar />);
    await screen.findByLabelText(/Resposta escrita pela IA local/);
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "consumidor" } });
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    await screen.findByText("Resposta gerada por IA local");
    expect(screen.queryByRole("heading", { name: "Esta resposta ajudou?" })).toBeNull();
  });
  it("modelo externo: só envia depois do aceite e manda aceite_externo", async () => {
    const f = mock({ "/api/status": () => json({ ...statusOk, modelo: { nome: "externo:teste", disponivel: null, configurado: true, externo: true } }),
                     "/api/perguntar": () => json(respostaOk) });
    render(<Perguntar />);
    await waitFor(() => expect(screen.getByLabelText(/Resposta escrita pela IA externa/)).toBeEnabled());
    fireEvent.click(screen.getByLabelText(/Resposta escrita pela IA externa/));
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "consumidor" } });
    expect(screen.getByRole("button", { name: "Perguntar" })).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/limpa de identificadores/));
    expect(screen.getByRole("button", { name: "Perguntar" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    await waitFor(() => expect(f.mock.calls.some((c) => c[0] === "/api/perguntar")).toBe(true));
    const corpo = JSON.parse((f.mock.calls.find((c) => c[0] === "/api/perguntar")![1] as RequestInit).body as string);
    expect(corpo).toEqual({ pergunta: "consumidor", esferas: null, modo: "agente", aceite_externo: true });
  });
  it("com modelo disponível começa em “só trechos” e apenas oferece a IA", async () => {
    mock({ "/api/status": () => json(statusOk) });
    render(<Perguntar />);
    await waitFor(() => expect(screen.getByLabelText(/Resposta escrita pela IA local/)).toBeEnabled());
    expect(screen.getByLabelText(/Só trechos do acervo/)).toBeChecked();
  });
  it("status com erro 502: mostra o erro, não oferece a IA e envia em “só trechos”", async () => {
    const f = mock({ "/api/status": () => json({}, 502), "/api/perguntar": () => json(respostaOk) });
    render(<Perguntar />);
    await screen.findByRole("alert");
    expect(screen.getByLabelText(/Só trechos do acervo/)).toBeChecked();
    expect(screen.getByLabelText(/Resposta escrita pela IA local/)).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "consumidor" } });
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    await waitFor(() => expect(f.mock.calls.some((c) => c[0] === "/api/perguntar")).toBe(true));
    expect(JSON.parse((f.mock.calls.find((c) => c[0] === "/api/perguntar")![1] as RequestInit).body as string).modo).toBe("trechos");
  });
  it("na espera o leitor de tela não ouve o relógio; anuncia a demora e o cancelamento", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url, init) => {
      if (String(url) === "/api/status") return json(statusOk);
      return new Promise<Response>((_, recusar) => init?.signal?.addEventListener("abort", () => recusar(new DOMException("x", "AbortError"))));
    });
    render(<Perguntar />);
    await waitFor(() => expect(screen.getByLabelText(/Resposta escrita pela IA local/)).toBeEnabled());
    fireEvent.click(screen.getByLabelText(/Resposta escrita pela IA local/));
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "consumidor" } });
    vi.useFakeTimers();
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    const anuncio = screen.getByRole("status");
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(anuncio).toHaveTextContent(/^Procurando as fontes e gerando a resposta$/);
    expect(screen.getByText(/… 5 s/).closest("[aria-hidden='true']")).not.toBeNull();
    await act(() => vi.advanceTimersByTimeAsync(20000));
    expect(anuncio).toHaveTextContent(/ainda está trabalhando/);
    expect(anuncio.textContent).not.toMatch(/\d+ s/);
    await act(async () => void fireEvent.click(screen.getByRole("button", { name: "Cancelar" })));
    expect(screen.getByRole("alert")).toHaveTextContent("Consulta cancelada.");
    expect(anuncio).toBeEmptyDOMElement();
  });
  it("histórico pausado não grava", async () => {
    localStorage.setItem("justino.historico.pausado", "1");
    mock({ "/api/status": () => json(statusOk), "/api/perguntar": () => json(respostaOk) });
    render(<Perguntar />);
    await screen.findByLabelText(/Resposta escrita pela IA local/);
    fireEvent.change(screen.getByLabelText("Sua pergunta"), { target: { value: "consumidor" } });
    fireEvent.click(screen.getByRole("button", { name: "Perguntar" }));
    await screen.findByText("Resposta gerada por IA local");
    expect(ler()).toEqual([]);
  });
});
