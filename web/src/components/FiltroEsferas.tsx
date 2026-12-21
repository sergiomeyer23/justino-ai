"use client";
import { ESFERAS, type Esfera } from "@/lib/types";

export function FiltroEsferas({ valor, onChange, nome }: { valor: Esfera[]; onChange: (v: Esfera[]) => void; nome: string }) {
  const alternar = (id: Esfera) => onChange(valor.includes(id) ? valor.filter((x) => x !== id) : [...valor, id]);
  return (
    <fieldset>
      <legend>Onde procurar</legend>
      <div className="opcoes">
        {ESFERAS.map((e) => (
          <label className="opcao" key={e.id}>
            <input type="checkbox" name={nome} checked={valor.includes(e.id)} onChange={() => alternar(e.id)} />
            {e.rotulo}
          </label>
        ))}
      </div>
      <p className="muted pequeno" style={{ margin: 0 }}>
        {valor.length === 0 ? "Nenhuma marcada: procura em todo o acervo." : "Só as esferas marcadas entram na busca."}
      </p>
    </fieldset>
  );
}
