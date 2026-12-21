/** Versão publicada (só trechos, com código de acesso). Em uso local nada disto muda.
 *  NEXT_PUBLIC_JUSTINO_PUBLICO=1 é lido na hora do build (vale no servidor e no navegador). */
export const publico = (): boolean => process.env.NEXT_PUBLIC_JUSTINO_PUBLICO === "1";

export const COOKIE_ACESSO = "justino_acesso";
export const CABECALHO_ACESSO = "x-justino-codigo";
export const CODIGO_MAX = 128;
export const MAX_AGE_S = 60 * 60 * 24 * 30; // 30 dias

/** Lê o código do cabeçalho Cookie de um pedido (o cookie é httpOnly: o navegador nunca o mostra ao código da página). */
export function codigoDoCookie(cabecalhoCookie: string | null | undefined): string | null {
  if (!cabecalhoCookie) return null;
  for (const parte of cabecalhoCookie.split(";")) {
    const i = parte.indexOf("=");
    if (i < 0 || parte.slice(0, i).trim() !== COOKIE_ACESSO) continue;
    try {
      const v = decodeURIComponent(parte.slice(i + 1).trim());
      return v && v.length <= CODIGO_MAX ? v : null;
    } catch {
      return null;
    }
  }
  return null;
}

export function cookieDeEntrada(codigo: string, seguro: boolean): string {
  return `${COOKIE_ACESSO}=${encodeURIComponent(codigo)}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${MAX_AGE_S}${seguro ? "; Secure" : ""}`;
}

export function cookieDeSaida(seguro: boolean): string {
  return `${COOKIE_ACESSO}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0${seguro ? "; Secure" : ""}`;
}
