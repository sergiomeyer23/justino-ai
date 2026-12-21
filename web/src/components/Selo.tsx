import type { Gravidade, StatusJuridico } from "@/lib/types";

const ICONE: Record<Gravidade, string> = { critico: "⛔", atencao: "⚠", info: "✓", neutro: "ⓘ" };

export function Selo({ status }: { status: StatusJuridico | null }) {
  if (!status) {
    return (
      <span className="selo neutro" title="O banco não traz informação de vigência para esta unidade.">
        <span aria-hidden="true">ⓘ</span> Status não registrado
      </span>
    );
  }
  const dica = status.verificado_em ? `Verificado em ${status.verificado_em}` : "Sem verificação em fonte oficial";
  return (
    <span className={`selo ${status.gravidade}`} title={dica}>
      <span aria-hidden="true">{ICONE[status.gravidade]}</span> {status.rotulo}
    </span>
  );
}
