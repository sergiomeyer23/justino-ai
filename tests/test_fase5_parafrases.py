"""Tarefa 5.1: conjunto de paráfrases — schema, divisão e sobreposição.

Não exige o banco (data/justino-fase5.db não é versionado): a existência dos
unit_ids é verificada por scripts/avaliar_fase5.py ao medir. Aqui ficam as
invariantes do arquivo versionado.
"""
import json
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import avaliar_fase5 as av  # noqa: E402

ITENS = [json.loads(l) for l in open(RAIZ / "eval/dataset/fase5_parafrases.jsonl", encoding="utf8") if l.strip()]
CAMPOS = {"id", "pergunta", "categoria", "esfera_esperada", "unidades_esperadas",
          "unidades_aceitaveis", "unidades_proibidas", "deve_abster", "justificativa",
          "autor", "revisor", "divisao"}
CATEGORIAS = {"referencia_exata", "linguagem_comum", "sinonimo_juridico", "norma_ausente",
              "vigencia", "contexto_dependente", "esfera_confundivel", "ocr_ruidoso"}


def test_schema_e_categorias():
    assert len(ITENS) >= 80
    assert {i["categoria"] for i in ITENS} == CATEGORIAS
    for i in ITENS:
        assert CAMPOS <= set(i), i["id"]
        assert i["divisao"] in {"dev", "teste"}
        assert i["revisor"] == "pendente"  # revisão jurídica ainda não aconteceu
        if i["deve_abster"]:
            assert i["unidades_esperadas"] == []
        else:
            assert i["unidades_esperadas"], i["id"]


def test_ids_unicos_e_perguntas_separadas_dos_conjuntos_antigos():
    assert len({i["id"] for i in ITENS}) == len(ITENS)
    antigas = {json.loads(l)["pergunta"].strip().lower()
               for l in open(RAIZ / "eval/dataset/questions.jsonl", encoding="utf8") if l.strip()}
    fixas = {json.loads(l)["pergunta"].strip().lower()
             for l in open(RAIZ / "avaliacao/perguntas-fixas.jsonl", encoding="utf8") if l.strip()}
    novas = {i["pergunta"].strip().lower() for i in ITENS}
    assert not (novas & antigas) and not (novas & fixas)


def test_divisao_dev_teste_equilibrada_por_categoria():
    cont = Counter((i["categoria"], i["divisao"]) for i in ITENS)
    for cat in CATEGORIAS:
        assert cont[(cat, "dev")] >= 2 and cont[(cat, "teste")] >= 2, cat
        assert abs(cont[(cat, "dev")] - cont[(cat, "teste")]) <= 1, cat


def test_sobreposicao_regua():
    # pergunta que repete o trecho: sobreposição alta; paráfrase leiga: baixa
    trecho = "O consumidor pode desistir do contrato no prazo de sete dias"
    assert av.sobreposicao("consumidor desistir contrato prazo dias", [trecho]) == 1.0
    assert av.sobreposicao("comprei pela internet e me arrependi, devolvo?", [trecho]) < 0.3
    assert av.sobreposicao("pergunta qualquer", []) is None


def test_ndcg_graduado_prioriza_esperada():
    ganhos = {"a": 2, "b": 1}
    assert av.ndcg_graduado(["a", "b"], ganhos) == 1.0
    assert av.ndcg_graduado(["b", "a"], ganhos) < 1.0
    assert av.ndcg_graduado(["x"], ganhos) == 0.0
