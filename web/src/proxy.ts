import { NextResponse, type NextRequest } from "next/server";
import { COOKIE_ACESSO, publico } from "@/lib/publico";

/** Versão publicada: sem o cookie do código de acesso, nenhuma página abre; vai para /acesso.
 *  (A API confere o código de verdade; isto só evita mostrar telas vazias.) */
export function proxy(req: NextRequest) {
  if (!publico()) return NextResponse.next();
  const { pathname } = req.nextUrl;
  if (pathname === "/acesso" || pathname.startsWith("/api/")) return NextResponse.next();
  if (req.cookies.get(COOKIE_ACESSO)?.value) return NextResponse.next();
  return NextResponse.redirect(new URL("/acesso", req.url));
}

export const config = { matcher: ["/((?!_next/|favicon.ico|icon|robots.txt).*)"] };
