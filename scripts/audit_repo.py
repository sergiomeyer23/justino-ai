"""Auditoria antes de publicar: examina os arquivos que o git versionaria (rastreados + não ignorados).

  python scripts/audit_repo.py
Verifica: extensões/pastas proibidas, arquivos grandes, caminhos absolutos, e-mails, padrões de segredo, e
TRECHOS DO ACERVO (amostra de linhas dos arquivos brutos procuradas nos arquivos versionados).
Padrões pessoais ficam em `.audit_private.txt` (fora do git, um por linha). Sai com código 1 se achar algo e 2 se não
houver acervo para comparar (nesse caso nada é dado como aprovado).
"""
from __future__ import annotations

import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_EXT = (".db", ".sqlite", ".sqlite3", ".npy", ".npz", ".pdf", ".pkl", ".bin", ".onnx", ".env", ".key", ".pem")
FORBIDDEN_PARTS = ("data/", "config/personality", "conversations", ".venv/", "personality")
SECRET = [r"ghp_[A-Za-z0-9]{20,}", r"github_pat_[A-Za-z0-9_]{20,}", r"sk-[A-Za-z0-9]{20,}", r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
          r"(?i)(api[_-]?key|secret|token|passw(or)?d|senha)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]", r"xox[baprs]-[A-Za-z0-9-]{10,}"]
GENERIC = [(r"/home/[A-Za-z0-9_.-]+", "caminho absoluto Linux"), (r"/Users/[A-Za-z0-9_.-]+", "caminho absoluto macOS"), (r"[A-Za-z]:\\\\?(Users|Windows)", "caminho absoluto Windows"),
           (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}", "e-mail"), (r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b", "CPF"), (r"\(\d{2}\)\s?9?\d{4}-\d{4}", "telefone")]
MAXKB = 1500


def files() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    return [ROOT / f for f in out if (ROOT / f).is_file()]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s)).strip().lower()


def corpus_samples() -> list[str]:
    ss = []
    for p in sorted((ROOT / "data/raw").glob("*/*.md")):
        if "conversations" in str(p):
            continue
        lines = [norm(x) for x in p.read_text(encoding="utf8", errors="replace").splitlines()]
        lines = [x for x in lines if len(x) >= 90]
        ss += lines[:: max(1, len(lines) // 300)]
    return ss


def main() -> int:
    fs = files()
    problems: list[str] = []
    private = [x.strip() for x in (ROOT / ".audit_private.txt").read_text(encoding="utf8").splitlines() if x.strip()] if (ROOT / ".audit_private.txt").exists() else []
    allowed_email = {"noreply"}
    texts = {}
    for p in fs:
        rel = p.relative_to(ROOT).as_posix()
        if rel == "scripts/audit_repo.py":
            continue
        if rel.endswith(FORBIDDEN_EXT) or any(rel.startswith(x) or f"/{x}" in f"/{rel}" for x in FORBIDDEN_PARTS):
            problems.append(f"{rel}: arquivo/pasta proibido")
            continue
        if p.stat().st_size > MAXKB * 1024:
            problems.append(f"{rel}: {p.stat().st_size // 1024} KB (acima de {MAXKB} KB)")
        try:
            t = p.read_text(encoding="utf8")
        except UnicodeDecodeError:
            problems.append(f"{rel}: binário")
            continue
        texts[rel] = t
        for pat in SECRET:
            if re.search(pat, t):
                problems.append(f"{rel}: possível segredo ({pat[:25]}…)")
        for pat, why in GENERIC:
            for m in re.finditer(pat, t):
                if why == "e-mail" and any(a in m.group(0) for a in allowed_email):
                    continue
                problems.append(f"{rel}: {why}: {m.group(0)[:60]}")
        for pr in private:
            if pr.lower() in t.lower():
                problems.append(f"{rel}: padrão privado presente")
    samples = corpus_samples()
    blob = {rel: norm(t) for rel, t in texts.items()}
    hits = 0
    for s in samples:
        for rel, b in blob.items():
            if s in b:
                hits += 1
                problems.append(f"{rel}: contém trecho do acervo: {s[:60]}…")
                break
    print(f"arquivos examinados: {len(fs)}; amostras do acervo procuradas: {len(samples)}; trechos do acervo achados: {hits}")
    for pr in problems:
        print("PROBLEMA:", pr)
    if problems:
        print("RESULTADO: REPROVADO")
        return 1
    if not samples:
        print("RESULTADO: NÃO CONFERIDO (sem acervo em data/raw, nenhum trecho foi comparado). Rode na pasta que tem o acervo.")
        return 2
    print("RESULTADO: APROVADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
