"""Embeddings locais (ONNX via fastembed). Nada é enviado a APIs externas; o modelo é baixado uma vez do Hugging Face."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import psutil

MODELS = {
    "minilm": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "potion": "minishlab/potion-multilingual-128M",
    "mpnet": "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
}


class Embedder:
    def __init__(self, model_name: str):
        from fastembed import TextEmbedding

        self.model_name = model_name
        self.m = TextEmbedding(model_name=model_name)

    def encode(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        v = np.array(list(self.m.embed(texts, batch_size=batch_size)), dtype=np.float32)
        n = np.linalg.norm(v, axis=1, keepdims=True)
        return v / np.clip(n, 1e-9, None)


def build_embeddings(corpus, tag: str, out_dir: str) -> dict:
    """Gera a matriz de embeddings dos trechos; registra tempo, memória de pico e versões."""
    import fastembed
    import onnxruntime

    proc = psutil.Process()
    rss0 = proc.memory_info().rss
    t0 = time.time()
    emb = Embedder(MODELS[tag])
    t_load = time.time() - t0
    rows = corpus.chunk_texts()
    texts = [t for _, t in rows]
    peak = rss0
    parts = []
    t1 = time.time()
    for i in range(0, len(texts), 512):
        parts.append(emb.encode(texts[i : i + 512]))
        peak = max(peak, proc.memory_info().rss)
    mat = np.vstack(parts)
    dt = time.time() - t1
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    np.save(f"{out_dir}/emb_{tag}.npy", mat)
    info = {
        "tag": tag, "modelo": MODELS[tag], "trechos": len(texts), "dim": int(mat.shape[1]),
        "segundos_carga_modelo": round(t_load, 1), "segundos_embedding": round(dt, 1),
        "trechos_por_segundo": round(len(texts) / dt, 1), "rss_pico_mb": round(peak / 2**20),
        "arquivo_mb": round(mat.nbytes / 2**20, 1), "fastembed": fastembed.__version__ if hasattr(fastembed, "__version__") else "0.10.0",
        "onnxruntime": onnxruntime.__version__, "numpy": np.__version__,
    }
    Path(f"{out_dir}/emb_{tag}.json").write_text(json.dumps(info, indent=1, ensure_ascii=False))
    return info


if __name__ == "__main__":
    import sys

    from .retrieval import Corpus

    print(json.dumps(build_embeddings(Corpus(sys.argv[2] if len(sys.argv) > 2 else "data/justino.db"), sys.argv[1], "data/index"), indent=1, ensure_ascii=False))
