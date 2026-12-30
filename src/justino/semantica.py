"""Busca local E5 por unidade citável. Somente a preparação usa a rede."""
import hashlib
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .retrieval import Corpus, Hit

ARQUIVOS = {
    "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}


def conferir(path, esperado):
    if hashlib.sha256(path.read_bytes()).hexdigest() != esperado:
        raise ValueError(f"SHA-256 inválido em {path}")


class Modelo:
    def __init__(self, pasta, threads=1):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for nome, sha in ARQUIVOS.items():
            conferir(pasta / Path(nome).name, sha)
        self.tokenizer = Tokenizer.from_file(str(pasta / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=192)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(pasta / "model_quantized.onnx"), opts,
                                            providers=["CPUExecutionProvider"])

    def vetores(self, textos):
        lote = self.tokenizer.encode_batch(textos)
        ids = np.array([t.ids for t in lote], dtype=np.int64)
        mask = np.array([t.attention_mask for t in lote], dtype=np.int64)
        tokens = self.session.run(None, {"input_ids": ids, "attention_mask": mask,
                                         "token_type_ids": np.zeros_like(ids)})[0]
        soma = (tokens * mask[:, :, None].astype(np.float32)).sum(axis=1)
        return soma / np.linalg.norm(soma, axis=1, keepdims=True)


def documentos(corpus):
    return [(uid, esfera, f"passage: {heading.split(' > ')[-1]}. {texto}")
            for uid, esfera, heading, texto in corpus.con.execute(
                "SELECT unit_id, esfera, coalesce(heading,''), text FROM units JOIN norms USING(norm_id) "
                "WHERE units.kind='artigo' ORDER BY unit_id")]


def assinatura(docs):
    return hashlib.sha256(repr(docs).encode()).hexdigest()


def preparar(db):
    from urllib.request import urlretrieve

    pasta = Path(db).parent / "e5"
    pasta.mkdir(exist_ok=True)
    for nome, sha in ARQUIVOS.items():
        path = pasta / Path(nome).name
        if not path.exists():
            tmp = path.with_suffix(".part")
            urlretrieve("https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/" + nome, tmp)
            conferir(tmp, sha)
            tmp.replace(path)
    modelo = Modelo(pasta, threads=4)
    docs = documentos(Corpus(db))
    ordem = sorted(range(len(docs)), key=lambda i: len(docs[i][2]))
    matriz = np.empty((len(docs), 384), dtype=np.float32)
    for inicio in range(0, len(docs), 16):
        if inicio % 1024 == 0:
            print(inicio, "/", len(docs), flush=True)
        lote = ordem[inicio:inicio+16]
        matriz[lote] = modelo.vetores([docs[i][2] for i in lote])
    with TemporaryDirectory(dir=pasta) as tmp:
        arquivo = Path(tmp) / "indice.npz"
        np.savez(arquivo, assinatura=assinatura(docs), matriz=matriz)
        arquivo.replace(pasta / "indice.npz")


class Indice:
    def __init__(self, db, corpus):
        pasta = Path(db).parent / "e5"
        with np.load(pasta / "indice.npz", allow_pickle=False) as dados:
            docs = documentos(corpus)
            self.matriz = dados["matriz"]
            if (dados["assinatura"].item() != assinatura(docs)
                    or self.matriz.shape != (len(docs), 384)
                    or not np.isfinite(self.matriz).all()):
                raise ValueError("Índice incompatível com o acervo")
        self.unidades = [(uid, esfera) for uid, esfera, _ in docs]
        self.modelo = Modelo(pasta)

    def buscar(self, q, esferas, k):
        vetor = self.modelo.vetores(["query: " + q])[0]
        scores = np.einsum("ij,j->i", self.matriz, vetor)
        hits = []
        for i in np.argsort(-scores):
            uid, esfera = self.unidades[i]
            if not esferas or esfera in esferas:
                hits.append(Hit(uid, float(scores[i])))
                if len(hits) == k:
                    break
        return hits


def carregar(db, corpus):
    try:
        return Indice(db, corpus)
    except Exception as exc:
        # ONNX e tokenizers usam exceções próprias. O índice é opcional.
        logging.getLogger(__name__).warning(
            "E5 indisponível (%s). Usando busca lexical. Refaça com python -m justino.semantica %s",
            exc, db)
        return None


if __name__ == "__main__":
    preparar(sys.argv[1])
