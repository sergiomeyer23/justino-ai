"use client";
import { useState } from "react";

export function AcessoForm() {
  const [codigo, setCodigo] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [espera, setEspera] = useState(false);

  async function entrar(e: React.FormEvent) {
    e.preventDefault();
    if (!codigo.trim() || espera) return;
    setErro(null);
    setEspera(true);
    try {
      const r = await fetch("/api/acesso", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ codigo: codigo.trim() }), cache: "no-store" });
      if (r.ok) {
        window.location.assign("/");
        return;
      }
      const j = (await r.json().catch(() => null)) as { erro?: { codigo?: string; mensagem?: string } } | null;
      setErro(j?.erro?.mensagem ?? "Não foi possível entrar agora. Tente de novo.");
    } catch {
      setErro("Sem conexão com o servidor. Verifique a internet e tente de novo.");
    } finally {
      setEspera(false);
    }
  }

  return (
    <form onSubmit={entrar} className="cartao">
      <label htmlFor="codigo">Seu código</label>
      <input id="codigo" name="codigo" type="password" autoComplete="off" autoCapitalize="none" autoCorrect="off" spellCheck={false} maxLength={128}
        value={codigo} onChange={(e) => setCodigo(e.target.value)} aria-describedby="ajuda-codigo" required />
      <p id="ajuda-codigo" className="muted pequeno">
        {espera ? "Conferindo… o servidor gratuito pode levar até 1 minuto para acordar na primeira vez." : "O código fica guardado só neste aparelho, por 30 dias."}
      </p>
      <div aria-live="polite">{erro && <p role="alert" className="caixa critico">{erro}</p>}</div>
      <div className="acoes">
        <button type="submit" disabled={espera || !codigo.trim()}>{espera ? "Conferindo…" : "Entrar"}</button>
      </div>
    </form>
  );
}
