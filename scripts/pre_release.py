"""Conferência única antes de lançar uma versão. Falhou um passo, não lança. Não envia, não publica e não cria tag.

  .venv/bin/python scripts/pre_release.py

Rode na pasta que tem o acervo (data/) e com `npm ci` já feito em web/. Passos: auditoria de vazamento, testes Python,
checagem de tipos, testes e `npm audit` da interface e, sobre uma CÓPIA do banco em dist/, `quick_check`, SHA-256 e
relatório de integridade. O banco original é aberto só para leitura.
"""
from __future__ import annotations

import hashlib
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def comando(*args: str, pasta: str = ".") -> bool:
    try:
        return subprocess.run(args, cwd=ROOT / pasta).returncode == 0
    except FileNotFoundError:
        print(f"comando não encontrado: {args[0]}")
        return False


def copiar_banco(origem: Path, destino: Path) -> str:
    """Cópia compacta e consistente (VACUUM INTO), conferida. Devolve o SHA-256 da cópia."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    con = sqlite3.connect(f"file:{origem.resolve()}?mode=ro", uri=True)
    try:
        con.execute("VACUUM INTO ?", (str(destino),))
    finally:
        con.close()
    con = sqlite3.connect(f"file:{destino.resolve()}?mode=ro&immutable=1", uri=True)
    try:
        if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("quick_check falhou na cópia do banco")
        if not con.execute("SELECT COUNT(*) FROM units").fetchone()[0]:
            raise ValueError("o banco não tem nenhuma unidade")
    finally:
        con.close()
    return hashlib.sha256(destino.read_bytes()).hexdigest()


def banco() -> bool:
    origem, copia = ROOT / "data/justino.db", ROOT / "dist/justino-pub.db"
    if not origem.exists():
        print("NÃO CONFERIDO: não há data/justino.db nesta pasta.")
        return False
    try:
        sha = copiar_banco(origem, copia)
    except (sqlite3.Error, ValueError) as e:
        print("erro no banco:", e)
        return False
    print(f"cópia: {copia.relative_to(ROOT)}\nSHA-256: {sha}")
    # o relatório vai para dist/: a conferência não altera arquivo versionado
    return comando(sys.executable, "scripts/integrity_report.py", "--db", str(copia), "--out", "dist/integrity-report.md")


PASSOS = [
    ("auditoria de vazamento", lambda: comando(sys.executable, "scripts/audit_repo.py")),
    ("testes Python", lambda: comando(sys.executable, "-m", "pytest", "-q")),
    ("tipos da interface", lambda: comando("npm", "run", "typecheck", pasta="web")),
    ("testes da interface", lambda: comando("npm", "test", pasta="web")),
    ("dependências da interface", lambda: comando("npm", "audit", "--omit=dev", pasta="web")),
    ("banco para publicação", banco),
]


def main(passos=PASSOS) -> int:
    resultado = []
    for nome, passo in passos:
        print(f"\n== {nome}", flush=True)
        resultado.append((nome, passo()))
    print("\n== resumo")
    for nome, ok in resultado:
        print("OK    " if ok else "FALHOU", nome)
    falhou = not all(ok for _, ok in resultado)
    print("NÃO LANCE." if falhou else "Pode pedir a aprovação para lançar.")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
