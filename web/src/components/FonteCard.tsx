import Link from "next/link";
import { linkExterno, linkNorma, linkUnidade } from "@/lib/refs";
import type { Fonte } from "@/lib/types";
import { Selo } from "./Selo";

export function FonteCard({ f, rotuloId }: { f: Fonte; rotuloId?: boolean }) {
  const oficial = linkExterno(f.link_oficial);
  return (
    <article className="cartao fonte" id={f.id ? `fonte-${f.id}` : undefined} aria-label={`${f.norma}, ${f.rotulo}`}>
      <div className="fonte-topo">
        {rotuloId && f.id ? <span className="fonte-id">[{f.id}]</span> : null}
        <Link className="fonte-titulo" href={linkUnidade(f.unit_id)}>
          {f.rotulo}
        </Link>
        <span className="muted">·</span>
        <Link href={linkNorma(f.norm_id)}>{f.norma}</Link>
        <Selo status={f.status} />
        {f.direto ? <span className="selo info"><span aria-hidden="true">✓</span> Citado na consulta</span> : null}
      </div>
      {f.avisos.length > 0 && (
        <div className={`caixa ${f.status?.gravidade === "critico" ? "critico" : "atencao"}`} role="note">
          <ul>
            {f.avisos.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </div>
      )}
      <blockquote className="trecho" style={{ margin: ".5rem 0" }}>
        {f.trecho}
        {f.trecho_truncado ? "…" : ""}
      </blockquote>
      {f.trecho_truncado && <p className="muted pequeno">Trecho cortado: exceções e condições podem estar no restante.</p>}
      <div className="meta">
        <span>Esfera: {f.esfera}</span>
        <Link href={linkUnidade(f.unit_id)}>{f.trecho_truncado ? "Ler texto completo" : "Abrir dispositivo"}</Link>
        {oficial ? (
          <a href={oficial} rel="noopener noreferrer nofollow" target="_blank">
            Fonte oficial (abre em nova aba)
          </a>
        ) : (
          <span>Sem link oficial no acervo</span>
        )}
      </div>
    </article>
  );
}
