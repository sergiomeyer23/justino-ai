/** Paleta do JUSTINO e cálculo de contraste (WCAG 2.x). Usado pelo teste que impede cor ilegível. */
export const PALETA = {
  marinho: "#0B1F3A",
  marinhoClaro: "#1C3558",
  douradoDiscreto: "#B8935A",
  douradoEscuro: "#7A5A1E",
  branco: "#FFFFFF",
  cinzaFundo: "#F5F6F8",
  cinzaTexto: "#4A5565",
  vermelho: "#9B1C1C",
  ambar: "#7A4B00",
  verde: "#1E6B3A",
  cinzaStatus: "#4A5565",
} as const;

function canal(v: number): number {
  const s = v / 255;
  return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
}

export function luminancia(hex: string): number {
  const n = parseInt(hex.slice(1), 16);
  return 0.2126 * canal((n >> 16) & 255) + 0.7152 * canal((n >> 8) & 255) + 0.0722 * canal(n & 255);
}

export function contraste(a: string, b: string): number {
  const [x, y] = [luminancia(a), luminancia(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}
