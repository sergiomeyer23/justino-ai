import type { Esfera } from "./types";

/** Histórico local: fica só no localStorage deste navegador. Nada disso é enviado ao servidor. */
export interface ItemHistorico {
  id: string;
  quando: string; // ISO
  tipo: "pergunta" | "busca";
  consulta: string;
  esferas: Esfera[];
  modo?: "agente" | "trechos";
  abstem?: boolean;
  resposta?: string | null;
  motivo?: string | null;
  fontes: { unit_id: string; rotulo: string; norma: string }[];
}

const CHAVE = "justino.historico.v1";
const PAUSA = "justino.historico.pausado";
export const MAX_ITENS = 100;

export function ler(): ItemHistorico[] {
  try {
    const v = JSON.parse(localStorage.getItem(CHAVE) ?? "[]");
    return Array.isArray(v) ? v : [];
  } catch {
    return [];
  }
}

export function pausado(): boolean {
  return localStorage.getItem(PAUSA) === "1";
}

export function definirPausa(p: boolean) {
  if (p) localStorage.setItem(PAUSA, "1");
  else localStorage.removeItem(PAUSA);
}

export function adicionar(item: Omit<ItemHistorico, "id" | "quando">): ItemHistorico | null {
  if (pausado()) return null;
  const novo: ItemHistorico = { ...item, id: `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`, quando: new Date().toISOString() };
  try {
    localStorage.setItem(CHAVE, JSON.stringify([novo, ...ler()].slice(0, MAX_ITENS)));
  } catch {
    return null; // cota cheia ou armazenamento bloqueado: a consulta continua funcionando
  }
  return novo;
}

export function remover(id: string) {
  localStorage.setItem(CHAVE, JSON.stringify(ler().filter((i) => i.id !== id)));
}

export function limpar() {
  localStorage.removeItem(CHAVE);
}

export function exportarJson(): string {
  return JSON.stringify(ler(), null, 2);
}
