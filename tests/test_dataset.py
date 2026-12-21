"""Verifica o dataset de avaliação contra o banco local (pulado se o acervo não estiver presente, como em um clone limpo)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "justino.db"


def test_dataset_structure():
    qs = [json.loads(x) for x in open(ROOT / "eval/dataset/questions.jsonl", encoding="utf8")]
    assert len(qs) == 100 and len({q["id"] for q in qs}) == 100
    cats = {q["categoria"] for q in qs}
    assert {"legislacao_municipal", "legislacao_estadual", "legislacao_federal", "sumulas_precedentes", "multiplas_jurisdicoes", "sem_resposta_no_acervo", "premissa_incorreta", "alteracoes_legislativas"} <= cats
    assert all(q["split"] in ("dev", "test") for q in qs)
    assert all(q["revisao_juridica_humana"] == "pendente" for q in qs)


@pytest.mark.skipif(not DB.exists(), reason="acervo local ausente (não versionado)")
def test_references_exist_in_corpus():
    r = subprocess.run([sys.executable, str(ROOT / "eval/verify_dataset.py")], capture_output=True, text=True, cwd=ROOT)
    assert "falhas: 0" in r.stdout, r.stdout[-800:]
