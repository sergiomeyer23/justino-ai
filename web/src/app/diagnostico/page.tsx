import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { publico } from "@/lib/publico";
import { buscarNoBackend } from "@/lib/server";
import type { StatusApi } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Diagnóstico" };

const CLASSE: Record<string, string> = {
  vigente_confirmada: "Vigência consultada (por norma)", vigencia_nao_verificada: "Vigência não verificada", alterada: "Alterada", parcialmente_revogada: "Parcialmente revogada",
  revogada: "Revogada", documento_incompleto: "Documento incompleto", sumula_cancelada: "Súmula cancelada",
};

function Tabela({ titulo, dados, rotulos }: { titulo: string; dados: Record<string, number> | null; rotulos?: Record<string, string> }) {
  return (
    <div className="cartao">
      <h3>{titulo}</h3>
      {dados ? (
        <table>
          <tbody>
            {Object.entries(dados).map(([k, v]) => (
              <tr key={k}><th scope="row">{rotulos?.[k] ?? k}</th><td>{v}</td></tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="muted">Este banco não traz essa informação.</p>
      )}
    </div>
  );
}

export default async function Page() {
  if (publico()) notFound(); // fechado na versão publicada
  const r = await buscarNoBackend<StatusApi>("/api/status");
  if (!r.ok) {
    return (
      <div>
        <h1>Diagnóstico</h1>
        <p role="alert" className="caixa critico">{r.erro.mensagem}</p>
        <p>Para iniciar o backend, siga o README (<span className="mono">scripts/run_local.sh</span>).</p>
      </div>
    );
  }
  const s = r.dados;
  return (
    <div>
      <h1>Diagnóstico técnico</h1>
      <p className="muted">Painel de desenvolvimento: mostra o estado real do backend. Nada aqui é simulado.</p>
      <div className="grade">
        <div className="cartao">
          <h3>Sistema</h3>
          <table><tbody>
            <tr><th scope="row">Versão da API</th><td>{s.versao}</td></tr>
            <tr><th scope="row">Recuperação</th><td>{s.recuperacao === "A" ? "Léxica (SQLite FTS5)" : s.recuperacao}</td></tr>
            <tr><th scope="row">Modo de depuração</th><td>{s.depuracao ? "ligado" : "desligado"}</td></tr>
            <tr><th scope="row">Gravação de feedback</th><td>{s.feedback.gravavel ? "possível" : "indisponível"}</td></tr>
          </tbody></table>
        </div>
        <div className="cartao">
          <h3>Modelo de linguagem</h3>
          <table><tbody>
            <tr><th scope="row">Configurado</th><td>{s.modelo.configurado ? "sim" : "não"}</td></tr>
            <tr><th scope="row">Nome</th><td className="mono">{s.modelo.nome ?? "—"}</td></tr>
            <tr><th scope="row">Respondendo agora</th><td>{s.modelo.disponivel === null ? "não se aplica" : s.modelo.disponivel ? "sim" : "não"}</td></tr>
          </tbody></table>
        </div>
        <div className="cartao">
          <h3>Acervo</h3>
          <table><tbody>
            <tr><th scope="row">Normas</th><td>{s.acervo.normas}</td></tr>
            <tr><th scope="row">Dispositivos</th><td>{s.acervo.unidades}</td></tr>
            <tr><th scope="row">Texto mais recente obtido em</th><td>{s.acervo.baixado_ate ?? "—"}</td></tr>
          </tbody></table>
          <p className="muted pequeno">{s.nota_atualidade}</p>
        </div>
      </div>
      <div className="grade">
        <Tabela titulo="Normas por esfera" dados={s.acervo.por_esfera} />
        <Tabela titulo="Normas por status jurídico" dados={s.acervo.por_classe} rotulos={CLASSE} />
        <p className="muted pequeno">
          O status jurídico acima é por norma, não artigo por artigo. Súmulas do STJ não entram como consultadas: a situação é de cada súmula, conforme o PDF de 05/12/2025, e pode ter mudado.
        </p>
        <Tabela titulo="Presença do texto" dados={s.acervo.por_presenca} />
      </div>
    </div>
  );
}
