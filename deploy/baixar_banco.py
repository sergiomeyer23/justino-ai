"""Baixa o banco do acervo (somente leitura) para o servidor, na hora de ligar. O banco NUNCA está no GitHub nem na imagem.

Variáveis: JUSTINO_DB_URL (endereço privado), JUSTINO_DB_TOKEN (opcional; segredo da plataforma), JUSTINO_DB_SHA256 (obrigatório com JUSTINO_PRODUCAO=1),
JUSTINO_DB (destino). Se algo falhar, sai com erro: sem banco, o serviço não sobe. Nada do conteúdo é impresso.
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request


class _SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: ANN002
        return None


def _abrir(url: str, token: str | None, limite: int = 5):
    """Segue redirecionamentos à mão: o token só vai ao endereço original, nunca a outro servidor (ex.: CDN)."""
    origem = urllib.parse.urlparse(url).netloc
    opener = urllib.request.build_opener(_SemRedirect)
    for _ in range(limite):
        h = {"User-Agent": "justino-deploy"}
        if token and urllib.parse.urlparse(url).netloc == origem:
            h["Authorization"] = f"Bearer {token}"
        try:
            return opener.open(urllib.request.Request(url, headers=h), timeout=120)
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers["Location"])
                continue
            raise
    raise RuntimeError("redirecionamentos demais")


def baixar(url: str, destino: str, token: str | None = None, sha256: str | None = None) -> None:
    if not url.startswith("https://") and os.environ.get("JUSTINO_DB_PERMITE_HTTP") != "1":
        raise SystemExit("JUSTINO_DB_URL deve ser https.")
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    tmp = destino + ".parte"
    h = hashlib.sha256()
    with _abrir(url, token) as r, open(tmp, "wb") as f:
        while bloco := r.read(1 << 20):
            f.write(bloco)
            h.update(bloco)
    if sha256 and h.hexdigest().lower() != sha256.strip().lower():
        os.remove(tmp)
        raise SystemExit("O banco baixado não confere com o SHA-256 esperado.")
    con = sqlite3.connect(f"file:{tmp}?mode=ro&immutable=1", uri=True)   # imutável: não cria -wal/-shm ao conferir
    try:
        if con.execute("PRAGMA quick_check").fetchone()[0] != "ok" or not con.execute("SELECT COUNT(*) FROM units").fetchone()[0]:
            raise SystemExit("O arquivo baixado não é um banco do JUSTINO válido.")
    finally:
        con.close()
    os.chmod(tmp, 0o444)
    os.replace(tmp, destino)


def main() -> None:
    destino = os.environ.get("JUSTINO_DB", "/tmp/justino/justino.db")
    if os.path.exists(destino) and os.environ.get("JUSTINO_DB_REBAIXAR") != "1":
        print("banco já presente; nada a baixar")
        return
    url = os.environ.get("JUSTINO_DB_URL")
    if not url:
        raise SystemExit("Defina JUSTINO_DB_URL (endereço privado do banco).")
    sha = os.environ.get("JUSTINO_DB_SHA256", "").strip()
    if not sha and os.environ.get("JUSTINO_PRODUCAO") == "1":
        raise SystemExit("Defina JUSTINO_DB_SHA256: em produção o banco só é aceito com o hash conferido.")
    try:
        baixar(url, destino, os.environ.get("JUSTINO_DB_TOKEN") or None, sha or None)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001  não mostra o endereço nem o token
        print(f"falha ao baixar o banco ({type(e).__name__})", file=sys.stderr)
        raise SystemExit(1) from None
    print("banco baixado e conferido")


if __name__ == "__main__":
    main()
