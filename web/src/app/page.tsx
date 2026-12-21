import { Perguntar } from "@/components/Perguntar";

export default async function Home({ searchParams }: { searchParams: Promise<{ q?: string | string[] }> }) {
  const q = (await searchParams).q;
  const consulta = (Array.isArray(q) ? q[0] : q)?.slice(0, 500) ?? "";
  return <Perguntar inicial={{ consulta, esferas: [] }} />;
}
