"use client";
import { useState } from "react";
import { api, mensagemDeErro } from "@/lib/api";
import * as hist from "@/lib/history";
import type { Busca, Esfera } from "@/lib/types";
import { FiltroEsferas } from "./FiltroEsferas";
import { FonteCard } from "./FonteCard";
import { Referencias } from "./RespostaView";

export function Pesquisar({ inicial = "" }: { inicial?: string }) {
  const [q, setQ] = useState(inicial);
  const [esferas, setEsferas] = useState<Esfera[]>([]);
  const [k, setK] = useState(10);
  const [carregando, setCarregando] = useState(false);
  const [res, setRes] = useState<Busca | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  async function enviar(e: React.FormEvent) {
    e.preventDefault();
    const consulta = q.trim();
    if (consulta.length < 2 || carregando) return;
    setCarregando(true);
    setErro(null);
    try {
      const r = await api.buscar(consulta, esferas, k);
      setRes(r);
      hist.adicionar({ tipo: "busca", consulta, esferas, fontes: r.resultados.slice(0, 5).map((f) => ({ unit_id: f.unit_id, rotulo: f.rotulo, norma: f.norma })) });
    } catch (err) {
      setErro(mensagemDeErro(err));
      setRes(null);
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div>
      <h1>Pesquisar no acervo</h1>
      <p className="muted">Busca direta, sem IA: mostra os trechos do acervo que combinam com os termos ou com a referência (ex.: “art. 5 da Constituição Federal”, “Súmula 528 do STJ”).</p>
      <form onSubmit={enviar} className="cartao" role="search">
        <label htmlFor="busca">Termos ou referência</label>
        <input id="busca" type="search" value={q} onChange={(e) => setQ(e.target.value)} maxLength={500} required />
        <div style={{ height: "1rem" }} />
        <FiltroEsferas nome="esferas-busca" valor={esferas} onChange={setEsferas} />
        <label htmlFor="k">Quantidade de resultados</label>
        <select id="k" value={k} onChange={(e) => setK(Number(e.target.value))} style={{ maxWidth: "10rem", marginBottom: "1rem" }}>
          {[5, 10, 20].map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
        <div className="acoes">
          <button type="submit" disabled={carregando || q.trim().length < 2}>{carregando ? "Buscando…" : "Pesquisar"}</button>
        </div>
      </form>

      <div aria-live="polite">
        {erro && <p role="alert" className="caixa critico">{erro}</p>}
        {res && (
          <section aria-label="Resultados">
            {res.aproximados && res.motivo_abstencao && (
              <div className="caixa atencao" role="status">
                <strong>Resultados aproximados.</strong> {res.motivo_abstencao} Os trechos abaixo só combinam por palavras parecidas e <strong>não respondem</strong> sobre o que você citou.
              </div>
            )}
            <Referencias refs={res.referencias} />
            <p role="status" className="muted">
              {res.resultados.length} resultado(s)
              {res.removidos_por_filtro > 0 ? `; ${res.removidos_por_filtro} ocultado(s) pelo filtro de esfera` : ""}.
            </p>
            {res.resultados.length === 0 && <p>Nada encontrado. Tente outros termos ou remova os filtros.</p>}
            {res.resultados.map((f) => <FonteCard key={f.unit_id} f={f} />)}
          </section>
        )}
      </div>
    </div>
  );
}
