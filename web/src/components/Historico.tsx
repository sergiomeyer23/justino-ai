"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import * as hist from "@/lib/history";
import { linkUnidade } from "@/lib/refs";

function formatar(iso: string): string {
  try {
    return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  } catch {
    return iso;
  }
}

export function Historico() {
  const [itens, setItens] = useState<hist.ItemHistorico[] | null>(null);
  const [pausa, setPausa] = useState(false);
  const [confirmar, setConfirmar] = useState(false);

  useEffect(() => {
    setItens(hist.ler());
    setPausa(hist.pausado());
  }, []);

  const recarregar = () => setItens(hist.ler());
  const exportar = () => {
    const url = URL.createObjectURL(new Blob([hist.exportarJson()], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "justino-historico.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div>
      <h1>Histórico neste navegador</h1>
      <p className="muted">
        Suas consultas ficam salvas só neste navegador, neste computador. O servidor não guarda o texto das perguntas. Você pode apagar tudo quando quiser.
      </p>
      <div className="cartao">
        <label className="opcao">
          <input type="checkbox" checked={pausa} onChange={(e) => { hist.definirPausa(e.target.checked); setPausa(e.target.checked); }} />
          Pausar o histórico (novas consultas não são salvas)
        </label>
        <div className="acoes">
          <button type="button" className="secundario" onClick={exportar} disabled={!itens?.length}>Exportar em arquivo</button>
          {!confirmar ? (
            <button type="button" className="perigo" onClick={() => setConfirmar(true)} disabled={!itens?.length}>Apagar tudo</button>
          ) : (
            <>
              <span role="alert">Apagar todas as {itens?.length} consultas?</span>
              <button type="button" className="perigo" onClick={() => { hist.limpar(); recarregar(); setConfirmar(false); }}>Sim, apagar</button>
              <button type="button" className="secundario" onClick={() => setConfirmar(false)}>Não</button>
            </>
          )}
        </div>
      </div>

      {itens === null ? null : itens.length === 0 ? (
        <p>Nenhuma consulta salva. <Link href="/">Faça uma pergunta</Link> ou <Link href="/pesquisa">pesquise no acervo</Link>.</p>
      ) : (
        <ul className="lista">
          {itens.map((i) => (
            <li key={i.id} className="cartao">
              <div className="meta">
                <span>{formatar(i.quando)}</span>
                <span>{i.tipo === "pergunta" ? (i.modo === "agente" ? "Pergunta (IA local)" : "Pergunta (só trechos)") : "Pesquisa direta"}</span>
                {i.esferas.length > 0 && <span>Filtro: {i.esferas.join(", ")}</span>}
              </div>
              <h3 style={{ marginTop: ".4rem" }}>{i.consulta}</h3>
              {i.abstem ? <p className="muted">O JUSTINO se absteve. {i.motivo}</p> : i.resposta ? <p style={{ whiteSpace: "pre-wrap" }}>{i.resposta}</p> : null}
              {i.fontes.length > 0 && (
                <p className="pequeno">
                  Fontes:{" "}
                  {i.fontes.map((f) => (
                    <Link key={f.unit_id} href={linkUnidade(f.unit_id)} style={{ marginRight: ".6rem" }}>{f.norma}, {f.rotulo}</Link>
                  ))}
                </p>
              )}
              <div className="acoes">
                <Link className="botao secundario" href={`${i.tipo === "pergunta" ? "/" : "/pesquisa"}?q=${encodeURIComponent(i.consulta)}`}>Refazer</Link>
                <button type="button" className="perigo" onClick={() => { hist.remover(i.id); recarregar(); }} aria-label={`Apagar a consulta: ${i.consulta}`}>Apagar</button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
