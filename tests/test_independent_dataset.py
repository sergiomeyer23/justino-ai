import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parent.parent / "eval" / "independent" / "validate.py"
_s = importlib.util.spec_from_file_location("indep_validate", _p)
v = importlib.util.module_from_spec(_s)
_s.loader.exec_module(v)


def test_split_estavel_e_independente_de_conteudo():
    assert v.split_of("V001") == v.split_of("V001")
    ids = [f"V{i:03d}" for i in range(1, 401)]
    pct = sum(v.split_of(i) == "test" for i in ids) / len(ids)
    assert 0.5 < pct < 0.7


def test_validacao_aceita_e_rejeita():
    ok, err = v.validate([{"id": "V1", "perfil": "leigo", "tipo": "informal", "pergunta": "posso ser mandado embora estando grávida?"},
                          {"id": "V2", "perfil": "leigo", "tipo": "informal", "pergunta": ""}])
    assert len(ok) == 1 and not err and ok[0]["referencias"] == [] and ok[0]["anotado_por_jurista"] is False
    _, err = v.validate([{"id": "V3", "perfil": "alienigena", "tipo": "informal", "pergunta": "pergunta longa o bastante"},
                         {"id": "V4", "perfil": "leigo", "tipo": "informal", "pergunta": "meu cpf é " + "123.456.78" + "9-09, e agora?"}])
    assert len(err) == 2
