import { publico } from "./publico";
import type { Busca, ErroApi, Esfera, Resposta, StatusApi } from "./types";

export class ApiError extends Error {
  codigo: string;
  status: number;
  constructor(status: number, erro: ErroApi) {
    super(erro.mensagem);
    this.codigo = erro.codigo;
    this.status = status;
  }
}

/** Mensagens para quem não é técnico; o que fazer a seguir vem junto. */
export function mensagemDeErro(e: unknown): string {
  if (e instanceof ApiError) {
    switch (e.codigo) {
      case "acesso_negado":
        return "O código de acesso não vale mais ou não foi informado. Entre de novo pela tela de acesso.";
      case "limite_por_minuto":
      case "muitas_tentativas":
        return "Muitos pedidos em pouco tempo. Aguarde um minuto e tente de novo.";
      case "backend_fora":
        if (publico()) return "O servidor do JUSTINO não está respondendo agora (o serviço gratuito pode estar acordando; leva até 1 minuto). Tente de novo em instantes.";
        return "O servidor do JUSTINO não está respondendo neste computador. Inicie o backend (veja o README) e tente de novo.";
      case "ocupado":
        return "Já existe uma resposta sendo gerada. Aguarde terminar e tente de novo.";
      case "modelo_indisponivel":
      case "modelo_falhou":
        return e.message + " Você pode usar o modo \"Só trechos do acervo\", que não precisa do modelo.";
      case "timeout":
        return "A resposta demorou demais e foi interrompida. Tente o modo \"Só trechos do acervo\".";
      default:
        return e.message;
    }
  }
  if (e instanceof DOMException && e.name === "AbortError") return "Consulta cancelada.";
  return publico() ? "Não consegui concluir a consulta. Tente de novo em instantes." : "Não foi possível concluir a consulta. Verifique se o backend está ligado.";
}

async function chamar<T>(caminho: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(caminho, { ...init, cache: "no-store", headers: { "content-type": "application/json", ...(init?.headers ?? {}) } });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError(0, { codigo: "backend_fora", mensagem: publico() ? "Sem conexão com o servidor. Tente de novo em instantes." : "Sem conexão com o servidor local." });
  }
  const texto = await r.text();
  let corpo: unknown = null;
  try {
    corpo = texto ? JSON.parse(texto) : null;
  } catch {
    /* resposta que não é JSON: tratada abaixo */
  }
  if (!r.ok) {
    const erro = (corpo as { erro?: ErroApi } | null)?.erro;
    if (r.status === 401 && erro?.codigo === "acesso_negado" && publico() && typeof window !== "undefined") window.location.assign("/acesso");
    throw new ApiError(r.status, erro ?? { codigo: "erro_http", mensagem: publico() ? `O servidor não respondeu direito (erro ${r.status}). Tente de novo em instantes.` : `Erro ${r.status} do servidor local.` });
  }
  return corpo as T;
}

export const api = {
  status: (signal?: AbortSignal) => chamar<StatusApi>("/api/status", { signal }),
  perguntar: (pergunta: string, esferas: Esfera[], modo: "agente" | "trechos", signal?: AbortSignal, aceiteExterno = false) =>
    chamar<Resposta>("/api/perguntar", { method: "POST", body: JSON.stringify({ pergunta, esferas: esferas.length ? esferas : null, modo, aceite_externo: aceiteExterno }), signal }),
  buscar: (q: string, esferas: Esfera[], k: number, signal?: AbortSignal) =>
    chamar<Busca>("/api/busca", { method: "POST", body: JSON.stringify({ q, esferas: esferas.length ? esferas : null, k }), signal }),
  feedback: (corpo: { avaliacao: "util" | "inutil" | "erro"; comentario?: string; unit_ids: string[]; abstencao?: boolean; modo?: string; consulta?: string; resposta_id?: string }) =>
    chamar<{ ok: boolean }>("/api/feedback", { method: "POST", body: JSON.stringify(corpo) }),
};
