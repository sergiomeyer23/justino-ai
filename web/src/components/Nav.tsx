"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { publico } from "@/lib/publico";

const ITENS = [
  { href: "/", rotulo: "Perguntar" },
  { href: "/pesquisa", rotulo: "Pesquisar no acervo" },
  { href: "/historico", rotulo: "Histórico" },
  { href: "/sobre", rotulo: "Sobre e limites" },
  { href: "/diagnostico", rotulo: "Diagnóstico" },
];

export function Nav() {
  const atual = usePathname() ?? "/";
  return (
    <nav aria-label="Principal">
      <ul className="nav">
        {ITENS.filter((i) => !(publico() && i.href === "/diagnostico")).map((i) => {
          const ativo = i.href === "/" ? atual === "/" : atual.startsWith(i.href);
          return (
            <li key={i.href}>
              <Link href={i.href} aria-current={ativo ? "page" : undefined}>
                {i.rotulo}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
