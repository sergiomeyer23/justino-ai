import Link from "next/link";
import { dividirCitacoes, linkNorma, linkUnidade } from "@/lib/refs";
import type { CategoriaAbstencao, Referencia, Resposta } from "@/lib/types";
import { FonteCard } from "./FonteCard";

const TITULO_ABST: Record<CategoriaAbstencao, string> = {
  apenas_mencionada: "A norma citada não está no acervo como documento",
  ausente: "Não encontrei o que foi citado no acervo",
  evidencia_insuficiente: "O acervo não traz evidência suficiente",
  pedido_recusado: "Pedido não atendido",
  validacao: "A resposta gerada foi descartada pelas verificações",
  vazia: "Nada foi encontrado",
};
const AJUDA_ABST: Record<CategoriaAbstencao, string> = {
  apenas_mencionada: "Ela aparece citada em outros textos, mas o texto dela não está aqui. Por isso o JUSTINO não diz o que ela estabelece. Consulte a fonte oficial.",
  ausente: "Nem como documento nem como citação em outros textos. Confira o número ou consulte a fonte oficial.",
  evidencia_insuficiente: "Tente reformular com termos mais específicos ou use a pesquisa direta no acervo.",
  pedido_recusado: "O JUSTINO só consulta o acervo jurídico.",
  validacao: "Em vez de arriscar um texto sem apoio, o JUSTINO mostra os trechos consultados. Leia-os diretamente.",
  vazia: "Tente outros termos ou a pesquisa direta no acervo.",
};

export function RotuloPresenca({ r }: { r: Referencia }) {
  const t: Record<string, string> = { integral: "No acervo (texto integral)", parcial: "No acervo (parcial)", apenas_mencionada: "Só citada por outros textos", ausente: "Não consta do acervo" };
  const cls = r.presenca === "integral" ? "info" : r.presenca === "parcial" ? "atencao" : r.presenca === "apenas_mencionada" ? "atencao" : "critico";
  return <span className={`selo ${cls}`}>{t[r.presenca] ?? r.presenca}</span>;
}

export function Referencias({ refs }: { refs: Referencia[] }) {
  if (!refs.length) return null;
  return (
    <section className="cartao" aria-labelledby="refs-t">
      <h3 id="refs-t">Referências que você citou</h3>
      <ul className="lista">
        {refs.map((r) => (
          <li key={r.referencia} style={{ marginBottom: ".6rem" }}>
            <strong>{r.referencia}</strong> <RotuloPresenca r={r} />
            {r.norm_ids.length > 0 && (
              <span>
                {" "}
                {r.norm_ids.map((id) => (
                  <Link key={id} href={id.includes(":") ? linkUnidade(id) : linkNorma(id)} style={{ marginRight: ".5rem" }}>
                    abrir {id}
                  </Link>
                ))}
              </span>
            )}
            {r.observacao && <div className="muted pequeno">{r.observacao}</div>}
            {r.presenca === "apenas_mencionada" && r.mencoes.length > 0 && (
              <div className="pequeno">
                Citada em {r.n_mencoes} trecho(s), por exemplo:{" "}
                {r.mencoes.slice(0, 3).map((m) => (
                  <Link key={m.unit_id} href={linkUnidade(m.unit_id)} style={{ marginRight: ".5rem" }}>
                    {m.norma_que_cita} ({m.unit_id})
                  </Link>
                ))}
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function RespostaView({ r }: { r: Resposta }) {
  const agente = r.modo === "agente";
  return (
    <div>
      {r.abstem ? (
        <section className="caixa atencao" role="status" aria-labelledby="abst-t">
          <h2 id="abst-t" style={{ marginTop: 0, fontSize: "1.15rem" }}>{r.categoria_abstencao ? TITULO_ABST[r.categoria_abstencao] : "O JUSTINO se absteve de responder"}</h2>
          {r.motivo_abstencao && <p>{r.motivo_abstencao}</p>}
          {r.categoria_abstencao && <p className="muted">{AJUDA_ABST[r.categoria_abstencao]}</p>}
        </section>
      ) : agente && r.resposta ? (
        <section className="cartao" aria-labelledby="resp-t">
          <h2 id="resp-t" style={{ marginTop: 0, fontSize: "1.15rem" }}>Resposta gerada por IA local</h2>
          <p className="muted pequeno">
            Texto produzido por um modelo pequeno ({r.modelo}), que pode errar. Cada frase deve apontar uma fonte [E#]; confira o trecho antes de usar.
          </p>
          <div className="resposta">
            {r.resposta.split(/\n{2,}/).map((p, i) => (
              <p key={i}>
                {dividirCitacoes(p, r.fontes).map((t, j) =>
                  t.tipo === "cit" ? (
                    <a key={j} className="cit" href={`#fonte-${t.id}`} aria-label={`Ir para a fonte ${t.id}`}>
                      {t.texto}
                    </a>
                  ) : (
                    <span key={j}>{t.texto}</span>
                  ),
                )}
              </p>
            ))}
          </div>
        </section>
      ) : (
        <section className="caixa info" role="status">
          <strong>Modo “só trechos”:</strong> abaixo estão os trechos literais do acervo que mais combinam com a pergunta. Não há texto gerado por IA. Parecidos nas palavras não quer dizer que se apliquem ao seu caso. Isto não é orientação jurídica.
        </section>
      )}

      {r.avisos.length > 0 && (
        <section className="caixa critico" aria-label="Avisos de vigência">
          <strong>Atenção:</strong>
          <ul>{r.avisos.map((a) => <li key={a}>{a}</li>)}</ul>
        </section>
      )}

      <Referencias refs={r.referencias_consultadas.filter((x) => x.presenca !== "integral" || r.abstem)} />

      {r.fontes.length > 0 && (
        <section aria-labelledby="fontes-t">
          <h2 id="fontes-t">{r.abstem ? "Trechos consultados (não sustentam uma resposta)" : agente ? "Fontes" : "Trechos do acervo mais parecidos com a pergunta"}</h2>
          {r.fontes.map((f) => (
            <FonteCard key={f.unit_id} f={f} rotuloId={agente} />
          ))}
        </section>
      )}

      {r.validacao && (
        <details className="cartao">
          <summary>Verificações automáticas (não medem correção jurídica)</summary>
          <p className="muted pequeno">Checam só a forma: se as citações [E#] existem, se as normas citadas constam das fontes e se a frase tem apoio no trecho citado.</p>
          <ul>
            <li>Aprovada nas verificações: {r.validacao.aprovada ? "sim" : "não"}</li>
            <li>Citações válidas: {r.validacao.citacoes_validas.join(", ") || "nenhuma"}</li>
            {r.validacao.citacoes_invalidas.length > 0 && <li>Citações inexistentes: {r.validacao.citacoes_invalidas.join(", ")}</li>}
            {r.validacao.referencias_sem_suporte.length > 0 && <li>Referências sem suporte nas fontes: {r.validacao.referencias_sem_suporte.join(", ")}</li>}
            {r.validacao.citacao_sem_apoio_na_evidencia.length > 0 && <li>Frase sem apoio no trecho citado: {r.validacao.citacao_sem_apoio_na_evidencia.join(", ")}</li>}
            {r.validacao.nao_cita_unidade_pedida && <li>A resposta não usou o dispositivo pedido na pergunta.</li>}
            {r.validacao.copia_do_exemplo && <li>A resposta copiou o exemplo do roteiro interno.</li>}
          </ul>
        </details>
      )}

      <div className="caixa">
        {r.limitacoes.map((l) => <p key={l} className="pequeno">{l}</p>)}
        <p className="pequeno muted">
          Tempo: {r.tempo_s.toFixed(1)} s{r.latencia_llm_s != null ? ` (modelo: ${r.latencia_llm_s.toFixed(1)} s)` : ""}.
        </p>
      </div>
    </div>
  );
}
