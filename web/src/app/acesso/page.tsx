import type { Metadata } from "next";
import { AcessoForm } from "@/components/AcessoForm";

export const metadata: Metadata = { title: "Código de acesso" };

export default function Acesso() {
  return (
    <div>
      <h1>Código de acesso</h1>
      <p>
        O JUSTINO está aberto apenas para algumas pessoas convidadas. Digite o código que você recebeu para continuar.
      </p>
      <AcessoForm />
      <div className="caixa atencao" role="note">
        <strong>Projeto experimental.</strong> O JUSTINO <strong>não foi validado juridicamente</strong> e <strong>não substitui um advogado</strong>. Esta versão só mostra
        trechos do acervo, com a fonte de cada um. A vigência foi conferida em fonte oficial para apenas 20 normas federais; nas demais, aparece “vigência não verificada”.
        Confira sempre a fonte oficial.
      </div>
    </div>
  );
}
