"use client";
import { useState } from "react";
import { api, mensagemDeErro } from "@/lib/api";
import { publico } from "@/lib/publico";

export function Feedback({ unitIds, abstem, modo, consulta, respostaId }: { unitIds: string[]; abstem: boolean; modo: string; consulta: string; respostaId: string }) {
  const [aval, setAval] = useState<"util" | "inutil" | "erro" | null>(null);
  const [coment, setComent] = useState("");
  const [incluir, setIncluir] = useState(false);
  const [estado, setEstado] = useState<"ocioso" | "enviando" | "ok" | "erro">("ocioso");
  const [msg, setMsg] = useState("");

  async function enviar(e: React.FormEvent) {
    e.preventDefault();
    if (!aval) return;
    setEstado("enviando");
    try {
      await api.feedback({ avaliacao: aval, comentario: coment.trim() || undefined, unit_ids: unitIds.slice(0, 12), abstencao: abstem, modo, consulta: incluir ? consulta : undefined, resposta_id: respostaId });
      setEstado("ok");
    } catch (err) {
      setMsg(mensagemDeErro(err));
      setEstado("erro");
    }
  }

  if (estado === "ok") return <p role="status" className="caixa info">Obrigado. O comentário foi gravado {publico() ? "no servidor do JUSTINO" : "só neste computador"}.</p>;
  return (
    <form onSubmit={enviar} className="cartao" aria-labelledby="fb-titulo">
      <h3 id="fb-titulo">Esta resposta ajudou?</h3>
      <p className="muted pequeno">Seu comentário fica gravado {publico() ? "no servidor do JUSTINO, sem identificar você," : "só neste computador,"} para melhorar o projeto. Não é uma avaliação jurídica.</p>
      <fieldset>
        <legend className="sr-only">Avaliação</legend>
        <div className="opcoes">
          {(
            [
              ["util", "Ajudou"],
              ["inutil", "Não ajudou"],
              ["erro", "Tem erro"],
            ] as const
          ).map(([v, r]) => (
            <label className="opcao" key={v}>
              <input type="radio" name="avaliacao" checked={aval === v} onChange={() => setAval(v)} /> {r}
            </label>
          ))}
        </div>
      </fieldset>
      <label htmlFor="fb-coment">Comentário (opcional, até 1000 caracteres)</label>
      <textarea id="fb-coment" maxLength={1000} value={coment} onChange={(e) => setComent(e.target.value)} style={{ minHeight: "4.5rem" }} />
      <label className="opcao">
        <input type="checkbox" checked={incluir} onChange={(e) => setIncluir(e.target.checked)} /> Gravar também o texto da minha pergunta
      </label>
      <div className="acoes">
        <button type="submit" disabled={!aval || estado === "enviando"}>{estado === "enviando" ? "Enviando…" : "Enviar comentário"}</button>
      </div>
      {estado === "erro" && <p role="alert" className="caixa critico" style={{ marginTop: ".75rem" }}>{msg}</p>}
    </form>
  );
}
