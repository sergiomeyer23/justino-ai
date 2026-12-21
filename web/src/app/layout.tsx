import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "./globals.css";
import { Logo } from "@/components/Logo";
import { Nav } from "@/components/Nav";
import { publico } from "@/lib/publico";

export const metadata: Metadata = {
  title: { default: "JUSTINO (experimental)", template: "%s · JUSTINO" },
  description: "Consulta a um acervo jurídico, com fontes. Projeto experimental, sem validação jurídica.",
  robots: { index: false, follow: false },
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0B1F3A" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <a className="pular" href="#conteudo">Ir para o conteúdo</a>
        <div className="aviso-exp" role="note">
          <strong>Projeto experimental.</strong> O JUSTINO ainda não foi validado juridicamente e não substitui um advogado habilitado.{" "}
          {publico() && "Vigência consultada em fonte oficial para 20 normas federais (por norma, não artigo por artigo). Súmulas do STJ: situação conforme PDF de 05/12/2025, pode ter mudado. "}
          <Link href="/sobre">Entenda os limites</Link>.
        </div>
        <header className="topo">
          <div className="topo-in">
            <Link href="/" className="marca" aria-label="JUSTINO, página inicial">
              <Logo /> JUSTINO
            </Link>
            <Nav />
          </div>
        </header>
        <main id="conteudo" tabIndex={-1}>{children}</main>
        <footer className="rodape">
          {publico()
            ? "Versão de teste só com trechos do acervo, para convidados. A pergunta é enviada ao servidor do JUSTINO para a busca; o servidor não grava o texto dela. "
            : "Uso local. Nada que você digita sai deste computador. "}
          Respostas podem estar erradas ou desatualizadas: confira sempre a fonte oficial e, em caso real, procure um profissional habilitado.
        </footer>
      </body>
    </html>
  );
}
