import type { Metadata } from "next";
import { Historico } from "@/components/Historico";

export const metadata: Metadata = { title: "Histórico" };
export default function Page() {
  return <Historico />;
}
