"""Reproduz os três grupos de /tmp/jdiag/medir.py do diagnóstico de 30/12/2026."""
import argparse
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from justino.api import create_app

ROOT = Path(__file__).resolve().parents[1]
# artigo esperado (campo evidencias de avaliacao/perguntas-fixas.jsonl); None = sem resposta possível
ESP = {"01": ("LEI-8078", 18), "02": ("LEI-8078", 42), "03": ("LEI-8078", 49), "04": ("LEI-8078", 43), "05": ("LEI-8078", 35), "06": ("LEI-8078", 20),
       "07": None, "08": ("DL-5452", 477), "09": ("DL-5452", 487), "11": ("DL-5452", 137), "13": ("DL-5452", 73),
       "14": ("LEI-10406", 1699), "15": ("LEI-10406", 1589), "16": ("LEI-10406", 1660), "17": None, "19": ("LEI-8245", 4),
       "20": ("LEI-8213", 126), "21": ("LEI-8742", 20), "22": ("LEI-8213", 16), "23": None, "24": ("LEI-8078", 14), "25": ("LEI-8213", 115),
       "26": ("LEI-8078", 39), "27": ("LEI-8078", 43), "29": ("LEI-11340", 22), "30": None}
SEM = ["Qual a alíquota do IPTU em Cascavel?", "O que diz a Lei 99.999/2030?", "O que diz a Súmula 385 do STJ?",
       "O que diz o art. 9999 do Código Civil?", "Como faço um bolo de cenoura?", "Qual a pena para fraude fiscal na lei alemã?",
       "Qual o prazo para recorrer de multa de trânsito em Portugal?", "Quem ganhou a Copa do Mundo de 2022?",
       "O que diz a Lei Municipal 7.919 de Cascavel?", "O que decidiu o STJ no Tema Repetitivo 1000?"]
REF = [("art. 121 do Código Penal", "DL-2848", 121), ("art. 5º da Constituição", "CF1988", 5), ("artigo 49 do CDC", "LEI-8078", 49),
       ("art. 75 da Lei 14.133/2021", "LEI-14133", 75), ("art. 477 da CLT", "DL-5452", 477)]


def bate(uid, alvo):
    norma, artigo = alvo
    return bool(re.search(rf"BR-{norma}(:|$)", uid) and re.search(rf"art\.?{artigo}(\D|$)", uid))


def avaliar(client, grupo, casos, total):
    if len(casos) != total:
        raise ValueError(f"{grupo} esperava {total} casos")
    acertos = 0
    for pergunta, alvo in casos:
        resposta = client.post("/api/perguntar", json={"pergunta": pergunta, "modo": "trechos"})
        resposta.raise_for_status()
        dados = resposta.json()
        ids = [f["unit_id"] for f in dados["fontes"]]
        if alvo is None:
            ok = dados["abstem"]
        else:
            fontes = ids[:1] if grupo == "Artigo" else ids
            ok = not dados["abstem"] and any(bate(uid, alvo) for uid in fontes)
        acertos += ok
        print("OK" if ok else "ERRO", pergunta, alvo, "recusa" if dados["abstem"] else ids)
    return f"{grupo} {acertos}/{total}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "data/justino.db")
    args = parser.parse_args()
    perguntas = (ROOT / "avaliacao/perguntas-fixas.jsonl").read_text(encoding="utf8")
    por_id = {p["id"][-2:]: p["pergunta"] for p in map(json.loads, perguntas.splitlines())}
    comuns = [(por_id[k], alvo) for k, alvo in ESP.items() if alvo]
    os.environ.pop("JUSTINO_RETRIEVAL", None)
    os.environ["JUSTINO_PRODUCAO"] = "0"
    with TemporaryDirectory() as tmp:
        app = create_app(db=str(args.db), provider=None, feedback_db=str(Path(tmp) / "fb.db"))
        with TestClient(app, base_url="http://127.0.0.1:8000") as client:
            resultados = [
                avaliar(client, "Linguagem comum", comuns, 22),
                avaliar(client, "Artigo", [(q, (n, a)) for q, n, a in REF], 5),
                avaliar(client, "Recusa", [(q, None) for q in SEM], 10),
            ]
            print(*resultados, sep=" | ")


if __name__ == "__main__":
    main()
