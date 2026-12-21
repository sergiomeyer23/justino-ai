import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Selo } from "@/components/Selo";
import { decodificar, linkExterno, linkUnidade } from "@/lib/refs";
import { buscarNoBackend } from "@/lib/server";
import type { Norma } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Norma" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const id = decodificar((await params).id);
  const r = await buscarNoBackend<Norma>(`/api/norma/${encodeURIComponent(id)}`);
  if (!r.ok && r.status === 404) notFound();
  if (!r.ok) {
    return (
      <div>
        <h1>Não foi possível abrir a norma</h1>
        <p role="alert" className="caixa critico">{r.erro.mensagem}</p>
        <Link className="botao secundario" href="/pesquisa">Pesquisar no acervo</Link>
      </div>
    );
  }
  const n = r.dados;
  const oficial = linkExterno(n.link_oficial);
  return (
    <article>
      <h1>{n.titulo}</h1>
      <div className="acoes" style={{ marginBottom: "1rem" }}>
        <Selo status={n.status} />
        <span className="muted pequeno">{n.tipo} · esfera {n.esfera}{n.data ? ` · ${n.data}` : ""}</span>
      </div>
      {n.avisos.length > 0 && (
        <div className="caixa atencao" role="note"><ul>{n.avisos.map((a) => <li key={a}>{a}</li>)}</ul></div>
      )}
      {n.status?.observacao && <p className="muted">{n.status.observacao}</p>}
      {n.ementa && <p className="texto-legal">{n.ementa}</p>}
      <div className="meta" style={{ marginBottom: "1rem" }}>
        {n.baixado_em && <span>Texto obtido em {n.baixado_em}</span>}
        {oficial ? <a href={oficial} rel="noopener noreferrer nofollow" target="_blank">Fonte oficial (abre em nova aba)</a> : <span>Sem link oficial no acervo</span>}
      </div>
      <h2>Dispositivos ({n.total_unidades})</h2>
      {n.total_unidades > n.unidades.length && <p className="muted pequeno">Mostrando os primeiros {n.unidades.length}.</p>}
      <ul className="lista" style={{ columns: "12rem", gap: "1rem" }}>
        {n.unidades.map((u) => (
          <li key={u.unit_id} style={{ minHeight: "2rem" }}><Link href={linkUnidade(u.unit_id)}>{u.rotulo}</Link></li>
        ))}
      </ul>
    </article>
  );
}
