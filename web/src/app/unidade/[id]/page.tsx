import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Selo } from "@/components/Selo";
import { decodificar, linkExterno, linkNorma, linkUnidade } from "@/lib/refs";
import { buscarNoBackend } from "@/lib/server";
import type { Unidade } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Dispositivo" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const id = decodificar((await params).id);
  const r = await buscarNoBackend<Unidade>(`/api/unidade/${encodeURIComponent(id)}`);
  if (!r.ok && r.status === 404) notFound();
  if (!r.ok) {
    return (
      <div>
        <h1>Não foi possível abrir o dispositivo</h1>
        <p role="alert" className="caixa critico">{r.erro.mensagem}</p>
        <Link className="botao secundario" href="/pesquisa">Pesquisar no acervo</Link>
      </div>
    );
  }
  const u = r.dados;
  const oficial = linkExterno(u.link_oficial);
  return (
    <article>
      <p className="pequeno"><Link href={linkNorma(u.norm_id)}>← {u.norma}</Link></p>
      <h1>{u.rotulo}</h1>
      <div className="acoes" style={{ marginBottom: "1rem" }}>
        <Selo status={u.status} />
        <span className="muted pequeno">Esfera: {u.esfera}</span>
      </div>
      {u.trilha && u.trilha.length > 0 ? (
        <p className="muted pequeno" aria-label="Trilha hierárquica">{u.trilha.join(" › ")}</p>
      ) : (
        u.titulo && <p className="muted">{u.titulo}</p>
      )}
      {u.avisos.length > 0 && (
        <div className={`caixa ${u.status?.gravidade === "critico" ? "critico" : "atencao"}`} role="note">
          <ul>{u.avisos.map((a) => <li key={a}>{a}</li>)}</ul>
        </div>
      )}
      <div className="texto-legal cartao">{u.texto}</div>
      {u.remissoes && u.remissoes.length > 0 && (
        <section aria-label="Remissões" style={{ marginBottom: "1rem" }}>
          <h2>Remissões</h2>
          <ul>
            {u.remissoes.map((r, i) => (
              <li key={i}>
                {r.resolvida && r.destino_unit_id && r.destino_unit_id !== u.unit_id ? (
                  <Link href={linkUnidade(r.destino_unit_id)}>{r.mencao}</Link>
                ) : (
                  <span>{r.mencao}</span>
                )}
                {!r.resolvida && <span className="muted pequeno"> (não resolvida no acervo)</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
      <div className="meta" style={{ marginBottom: "1rem" }}>
        {u.baixado_em && <span>Texto obtido em {u.baixado_em}</span>}
        {oficial ? <a href={oficial} rel="noopener noreferrer nofollow" target="_blank">Fonte oficial (abre em nova aba)</a> : <span>Sem link oficial no acervo</span>}
      </div>
      <p className="muted pequeno">O texto vem do acervo do JUSTINO e pode estar desatualizado. Confira sempre a fonte oficial.</p>
      <nav className="paginacao" aria-label="Dispositivos vizinhos">
        {u.anterior ? <Link className="botao secundario" href={linkUnidade(u.anterior)}>← Anterior</Link> : <span />}
        {u.proxima ? <Link className="botao secundario" href={linkUnidade(u.proxima)}>Próximo →</Link> : <span />}
      </nav>
    </article>
  );
}
