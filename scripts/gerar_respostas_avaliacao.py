#!/usr/bin/env python3
"""Gera respostas do adaptador nos casos fixos, no MESMO formato do treino.

Formato do treino (justino.treino.para_chat): system com a personalidade
pública, evidências em <evidencia id="E#"> e "PERGUNTA: ...". Avaliar em
formato diferente mede o formato, não o modelo — foi o erro da primeira
medição da v3 (1/30, quase tudo por falta de [E1]).

Uso no Colab: python scripts/gerar_respostas_avaliacao.py treino/adapter-justino-v3/adapter respostas-v3.jsonl
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from justino.treino import para_chat  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def main() -> int:
    adaptador, saida = sys.argv[1], pathlib.Path(sys.argv[2])
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    base = AutoModelForCausalLM.from_pretrained("Qwen/Qwen3-14B", torch_dtype=torch.bfloat16, device_map="auto")
    tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-14B")
    modelo = PeftModel.from_pretrained(base, adaptador)
    casos = [json.loads(l) for l in (RAIZ / "avaliacao" / "perguntas-fixas.jsonl").read_text(encoding="utf8").splitlines() if l.strip()]
    with saida.open("w", encoding="utf8") as fh:
        for caso in casos:
            msgs = para_chat({**caso, "resposta": "", "fonte": "avaliacao", "licenca": "propria-sintetica"})["messages"][:2]
            ids = tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False,
                                          return_dict=True, return_tensors="pt").to(modelo.device)
            gerado = modelo.generate(**ids, max_new_tokens=250, do_sample=False)
            texto = tok.decode(gerado[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
            fh.write(json.dumps({"id": caso["id"], "resposta": texto}, ensure_ascii=False) + "\n")
            fh.flush()
            print(caso["id"], "ok", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
