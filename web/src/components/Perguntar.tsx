"use client";
import { useEffect, useRef, useState } from "react";
import { api, mensagemDeErro } from "@/lib/api";
import * as hist from "@/lib/history";
import { publico } from "@/lib/publico";
import type { Esfera, Resposta, StatusApi } from "@/lib/types";
import { Feedback } from "./Feedback";
import { FiltroEsferas } from "./FiltroEsferas";
import { RespostaView } from "./RespostaView";

const EXEMPLOS = ["O que diz o art. 5º da Constituição Federal?", "Súmula 528 do STJ", "Direitos do consumidor no Código de Defesa do Consumidor"];

export function Perguntar({ inicial }: { inicial?: { consulta: string; esferas: Esfera[] } }) {
  const [texto, setTexto] = useState(inicial?.consulta ?? "");
  const [esferas, setEsferas] = useState<Esfera[]>(inicial?.esferas ?? []);
  const pub = publico(); // versão publicada: só trechos, sem opção de IA
  const [modo, setModo] = useState<"agente" | "trechos">("trechos") // a IA só é escolhida pela pessoa, e só se o servidor confirmar o modelo;
  const [aceiteExterno, setAceiteExterno] = useState(false);
  const [status, setStatus] = useState<StatusApi | null>(null);
  const [falhaStatus, setFalhaStatus] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [seg, setSeg] = useState(0);
  const [resp, setResp] = useState<Resposta | null>(null);
  const [consultaFeita, setConsultaFeita] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const ctl = useRef<AbortController | null>(null);
  const resultado = useRef<HTMLElement>(null);

  useEffect(() => {
    const c = new AbortController();
    api.status(c.signal).then(
      setStatus,
      (e) => !(e instanceof DOMException) && setFalhaStatus(mensagemDeErro(e)),
    );
    return () => c.abort();
  }, []);

  useEffect(() => {
    if (!carregando) return;
    const t = setInterval(() => setSeg((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [carregando]);

  // No celular o resultado nasce fora da tela: leva o foco e a rolagem até o começo dele, sem animar para quem pediu menos movimento.
  useEffect(() => {
    const el = resultado.current;
    if (!resp || !el) return;
    el.focus({ preventScroll: true });
    const calmo = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    el.scrollIntoView?.({ block: "start", behavior: calmo ? "auto" : "smooth" });
  }, [resp]);

  const externo = status?.modelo.externo === true;
  const modeloOk = externo ? status?.modelo.configurado === true : status?.modelo.disponivel === true;
  const mostrarModo = !pub || externo; // publicada: IA só aparece se o servidor ligou o modelo externo de propósito
  const etapa = modo === "agente" ? "Procurando as fontes e gerando a resposta" : "Procurando no acervo";
  const demora =
    modo === "agente" && seg > 20
      ? " (o modelo local é lento; ainda está trabalhando)"
      : pub && seg > 8
        ? " (o servidor gratuito dorme quando ninguém usa e pode levar até 1 minuto para acordar)"
        : "";
  // Leitor de tela: este texto só muda no começo, na espera longa e no fim. O contador de segundos fica só na tela.
  const anuncio = carregando ? etapa + demora : resp ? "Resultado pronto." : "";

  async function enviar(e: React.FormEvent) {
    e.preventDefault();
    const q = texto.trim();
    if (q.length < 2 || carregando) return;
    setErro(null);
    setResp(null);
    setSeg(0);
    setCarregando(true);
    setConsultaFeita(q);
    ctl.current = new AbortController();
    try {
      const r = await api.perguntar(q, esferas, modo, ctl.current.signal, aceiteExterno);
      setResp(r);
      hist.adicionar({
        tipo: "pergunta", consulta: q, esferas, modo: r.modo, abstem: r.abstem, resposta: r.resposta, motivo: r.motivo_abstencao,
        fontes: r.fontes.map((f) => ({ unit_id: f.unit_id, rotulo: f.rotulo, norma: f.norma })),
      });
    } catch (err) {
      setErro(mensagemDeErro(err));
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div>
      <h1>Pergunte ao acervo</h1>
      <p className="muted">
        {pub ? "Mostramos os trechos de leis, súmulas e normas do acervo que mais combinam com a pergunta, sempre com a fonte. Não é parecer jurídico." : "Respostas vêm de leis, súmulas e normas do acervo local, sempre com a fonte. Não é parecer jurídico."}
      </p>
      {falhaStatus && <p role="alert" className="caixa critico">{falhaStatus}</p>}
      {!pub && !externo && status && !modeloOk && (
        <p role="status" className="caixa atencao">
          O modelo de linguagem local não está disponível agora. Você ainda pode usar o modo “Só trechos do acervo”, que não precisa dele.
        </p>
      )}

      <form onSubmit={enviar} className="cartao" aria-describedby="ajuda-form">
        <label htmlFor="pergunta">Sua pergunta</label>
        <textarea id="pergunta" value={texto} onChange={(e) => setTexto(e.target.value)} maxLength={500} required aria-describedby="contador ajuda-form" />
        <div id="contador" className="contador" aria-live="off">{texto.length}/500</div>
        <p id="ajuda-form" className="muted pequeno">
          Não digite dados pessoais de terceiros nem documentos sigilosos. {pub ? "A pergunta é enviada ao servidor do JUSTINO só para a busca; o servidor não grava o texto dela." : "A consulta é processada neste computador."}
        </p>
        <div className="exemplos" aria-label="Exemplos">
          {EXEMPLOS.map((x) => (
            <button type="button" key={x} onClick={() => setTexto(x)}>{x}</button>
          ))}
        </div>
        <FiltroEsferas nome="esferas" valor={esferas} onChange={setEsferas} />
        {mostrarModo && <fieldset>
          <legend>Tipo de resposta</legend>
          <div className="opcoes">
            <label className="opcao">
              <input type="radio" name="modo" checked={modo === "agente"} onChange={() => setModo("agente")} disabled={!modeloOk} />
              {externo ? "Resposta escrita pela IA externa" : "Resposta escrita pela IA local (mais lenta)"}
            </label>
            <label className="opcao">
              <input type="radio" name="modo" checked={modo === "trechos"} onChange={() => setModo("trechos")} />
              Só trechos do acervo (rápido)
            </label>
          </div>
          {modo === "agente" && !externo && <p className="muted pequeno" style={{ margin: 0 }}>O modelo roda só no processador deste computador. Nos testes da Fase 3 levou de 18 s (mediana) a 58 s (máximo).</p>}
          {modo === "agente" && externo && (
            <label className="opcao">
              <input type="checkbox" checked={aceiteExterno} onChange={(e) => setAceiteExterno(e.target.checked)} />
              Entendo que a pergunta, limpa de identificadores (CPF, e-mail, telefone, processo), e os trechos citados saem para o provedor externo, que pode usá-los para treinar modelos. Se a limpeza não tiver certeza, a IA não é chamada.
            </label>
          )}
        </fieldset>}
        <div className="acoes">
          <button type="submit" disabled={carregando || texto.trim().length < 2 || (modo === "agente" && externo && !aceiteExterno)}>{carregando ? "Consultando…" : "Perguntar"}</button>
          {carregando && (
            <button type="button" className="secundario" onClick={() => ctl.current?.abort()}>Cancelar</button>
          )}
        </div>
      </form>

      <p className="sr-only" role="status">{anuncio}</p>
      {carregando && (
        <div className="cartao espera" aria-hidden="true">
          <span className="pulso" />
          <span>
            {etapa}… {seg} s{demora}
          </span>
        </div>
      )}
      {erro && <p role="alert" className="caixa critico">{erro}</p>}

      {resp && (
        <section ref={resultado} tabIndex={-1} aria-label="Resultado">
          <RespostaView r={resp} />
          {status?.feedback.gravavel && (
            <Feedback unitIds={resp.fontes.map((f) => f.unit_id)} abstem={resp.abstem} modo={resp.modo} consulta={consultaFeita} respostaId={resp.resposta_id} />
          )}
        </section>
      )}
    </div>
  );
}
