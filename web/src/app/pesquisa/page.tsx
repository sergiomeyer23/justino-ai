import type { Metadata } from "next";
import { Pesquisar } from "@/components/Pesquisar";

export const metadata: Metadata = { title: "Pesquisar no acervo" };
export default async function Page({ searchParams }: { searchParams: Promise<{ q?: string | string[] }> }) {
  const q = (await searchParams).q;
  return <Pesquisar inicial={(Array.isArray(q) ? q[0] : q)?.slice(0, 500) ?? ""} />;
}
