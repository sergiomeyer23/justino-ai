"""Treino LoRA da personalidade do JUSTINO (roda onde houver GPU; não roda no servidor do produto).

Uso:
  python scripts/treino_lora.py --modelo-base <checkpoint> --licenca-base apache-2.0 \
      --exemplos treino/exemplos-revisados.jsonl --saida treino/adapter-justino

Travas (não são opcionais):
- a licença do modelo-base precisa permitir uso comercial (ver treino.LICENCAS_COMERCIAIS);
  confira a licença do checkpoint EXATO antes de baixar — o mesmo nome de família
  pode ter tamanhos com licenças diferentes;
- o dataset passa pelo validador inteiro antes de qualquer treino;
- o resultado é um adaptador LoRA + manifesto (hashes, licenças, contagens),
  nunca um modelo 'que decorou as leis': a lei continua vindo do acervo citado.

Dependências de treino (fora do requirements do produto, instalar só na máquina de treino):
  pip install torch transformers peft trl datasets accelerate
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from justino.treino import gerar_dataset, licenca_ok  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--modelo-base", required=True, help="checkpoint do modelo-base (conferir a licença dele)")
    ap.add_argument("--licenca-base", required=True, help="licença do checkpoint exato, ex.: apache-2.0")
    ap.add_argument("--exemplos", required=True, help="exemplos revisados em .jsonl (ver treino/exemplos-semente.jsonl)")
    ap.add_argument("--saida", required=True, help="pasta do adaptador LoRA e do manifesto")
    ap.add_argument("--epocas", type=float, default=3.0)
    args = ap.parse_args()

    if not licenca_ok(args.licenca_base):
        print(f"RECUSADO: licença '{args.licenca_base}' não está entre as que permitem uso comercial. "
              "O JUSTINO é produto do dono; modelo-base research/non-commercial não entra.")
        return 2

    saida = Path(args.saida)
    manifesto = gerar_dataset(Path(args.exemplos), saida / "dataset.jsonl")
    manifesto |= {"modelo_base": args.modelo_base, "licenca_base": args.licenca_base, "epocas": args.epocas}
    print(f"dataset válido: {manifesto['exemplos']} exemplos ({manifesto['abstencoes']} abstenções), sha256 {manifesto['sha256'][:12]}")

    try:
        import torch
        from datasets import load_dataset
        from peft import LoraConfig
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from trl import SFTConfig, SFTTrainer
    except ImportError as e:
        print(f"Dependência de treino ausente ({e.name}). Instale na máquina de treino: "
              "pip install torch transformers peft trl datasets accelerate")
        return 3
    if not torch.cuda.is_available():
        print("Sem GPU CUDA aqui: treino LoRA em CPU de modelo útil leva dias. Rode no Colab ou numa máquina com GPU; "
              "o dataset já ficou validado em", saida / "dataset.jsonl")
        return 3

    tok = AutoTokenizer.from_pretrained(args.modelo_base)
    modelo = AutoModelForCausalLM.from_pretrained(args.modelo_base, torch_dtype=torch.bfloat16, device_map="auto")
    dados = load_dataset("json", data_files=str(saida / "dataset.jsonl"), split="train")
    treinador = SFTTrainer(
        model=modelo, processing_class=tok, train_dataset=dados,
        peft_config=LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                               target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]),
        args=SFTConfig(output_dir=str(saida / "checkpoints"), num_train_epochs=args.epocas,
                       per_device_train_batch_size=2, gradient_accumulation_steps=8,
                       learning_rate=1e-4, logging_steps=10, save_strategy="epoch", report_to=[]))
    treinador.train()
    treinador.save_model(str(saida / "adapter"))
    (saida / "manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf8")
    print("adaptador salvo em", saida / "adapter", "— avalie antes de usar (docs/treinamento-personalidade.md).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
