"""Conferência antes de lançar: não aprova sem comparar e não aceita banco sem hash em produção."""
import importlib.util
import sqlite3
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


def _modulo(caminho):
    spec = importlib.util.spec_from_file_location(Path(caminho).stem, RAIZ / caminho)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_auditoria_sem_amostras_nao_aprova(tmp_path, monkeypatch, capsys):
    a = _modulo("scripts/audit_repo.py")
    monkeypatch.setattr(a, "ROOT", tmp_path)
    monkeypatch.setattr(a, "files", lambda: [])
    assert a.main() == 2
    assert "APROVADO" not in capsys.readouterr().out
    (tmp_path / "data/raw/x").mkdir(parents=True)
    (tmp_path / "data/raw/x/t.md").write_text("linha fictícia de acervo, longa o bastante para virar amostra da auditoria. " * 2, encoding="utf8")
    assert a.main() == 0


def test_um_passo_com_falha_impede_o_lancamento(capsys):
    p = _modulo("scripts/pre_release.py")
    rodados = []
    passos = [("a", lambda: rodados.append("a") or False), ("b", lambda: rodados.append("b") or True)]
    assert p.main(passos) == 1 and rodados == ["a", "b"]
    assert "NÃO LANCE" in capsys.readouterr().out
    assert p.main(passos[1:]) == 0


def test_copia_do_banco_e_conferida_sem_tocar_no_original(tmp_path):
    p = _modulo("scripts/pre_release.py")
    origem = tmp_path / "o.db"
    con = sqlite3.connect(origem)
    con.executescript("CREATE TABLE units(x); INSERT INTO units VALUES(1);")
    con.commit()
    con.close()
    antes = origem.read_bytes()
    assert len(p.copiar_banco(origem, tmp_path / "dist/c.db")) == 64
    assert origem.read_bytes() == antes


def test_producao_nao_baixa_banco_sem_hash(tmp_path, monkeypatch):
    b = _modulo("deploy/baixar_banco.py")
    monkeypatch.setenv("JUSTINO_DB", str(tmp_path / "j.db"))
    monkeypatch.setenv("JUSTINO_DB_URL", "https://exemplo.invalid/j.db")
    monkeypatch.setenv("JUSTINO_PRODUCAO", "1")
    monkeypatch.delenv("JUSTINO_DB_SHA256", raising=False)
    monkeypatch.setattr(b, "baixar", lambda *a: pytest.fail("não deveria baixar"))
    with pytest.raises(SystemExit, match="SHA256"):
        b.main()
