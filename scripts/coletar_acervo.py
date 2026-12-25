"""Coleta o acervo jurídico de fontes oficiais públicas (normas.leg.br/Congresso, STF, STJ).

O Planalto derruba cliente automatizado, então a legislação federal vem do
normas.leg.br (Congresso Nacional), pela API pública e URN Lex de cada norma,
preferindo a "Compilação Monovigente" (texto vigente consolidado).

Uso:
  python scripts/coletar_acervo.py --out data/supplementary/legislation/federal-planalto
  python scripts/coletar_acervo.py --out data/... --limit 5     # teste rápido
  python scripts/coletar_acervo.py --out data/... --forcar      # rebaixa mesmo se já existe

Regras: só URLs do catálogo config/acervo_fontes.json (fonte oficial), um pedido
por vez com pausa, sem contornar login nem proteção anti-robô; se o servidor
recusar, registra o erro e segue para a próxima norma. Cada arquivo sai em
formato frontmatter compatível com o segmentador (titulo/tipo/numero/data/
fonte/baixado_em) e o manifesto registra URL, data, bytes, SHA-256 e quantos
artigos foram reconhecidos. Textos baixados ficam em data/ e NÃO são
versionados. DataJud/CNJ fica fora: o termo de uso veda exploração comercial.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "justino-ai/0.8 (coleta de textos oficiais publicos; contato pelo repositorio)"}
PAUSA = 1.0


def html_para_texto(bruto: bytes) -> str:
    """HTML do Planalto -> texto limpo, um dispositivo por linha."""
    texto = bruto.decode("utf-8", errors="replace")
    if texto.count("�") > 50:   # páginas antigas do Planalto são windows-1252
        texto = bruto.decode("cp1252", errors="replace")
    texto = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", texto)
    texto = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", texto)
    texto = re.sub(r"(?s)<[^>]+>", " ", texto)
    texto = html.unescape(texto)
    linhas = [re.sub(r"\s+", " ", ln).strip() for ln in texto.split("\n")]
    return "\n".join(ln for ln in linhas if ln)


TIPO_URN = {"Lei Ordinária": "lei", "Lei Complementar": "lei.complementar",
            "Decreto-Lei": "decreto.lei", "Constituição": "constituicao"}


def urn_lex(norma: dict) -> str:
    tipo = TIPO_URN[norma["tipo"]]
    numero = norma["numero"] or "1988"
    return f"urn:lex:br:federal:{tipo}:{norma['data']};{numero}"


def escolher_encoding(encodings) -> dict | None:
    """Texto vigente primeiro: Compilação Monovigente; senão, a última publicação."""
    if isinstance(encodings, dict):
        encodings = [encodings]
    encodings = [e for e in encodings or [] if isinstance(e, dict)]
    for e in encodings:
        if "compila" in (e.get("name") or "").lower() and e.get("contentUrl"):
            return e
    for e in encodings:   # sem compilação: texto original, nunca veto/retificação soltos
        if "publicação original" in (e.get("name") or "").lower() and e.get("contentUrl"):
            return e
    com_url = [e for e in encodings if e.get("contentUrl")]
    return com_url[0] if com_url else None


def frontmatter(norma: dict, baixado_em: str) -> str:
    esc = lambda v: str(v).replace('"', "'")
    return (f'titulo: "{esc(norma["titulo"])}" tipo: {norma["tipo"]} numero: "{norma["numero"]}" '
            f'data: {norma["data"]} fonte: {norma["url"]} baixado_em: {baixado_em} '
            f'versao_texto: texto oficial do normas.leg.br (Congresso) coletado em {baixado_em}')


def coletar(catalogo: Path, out: Path, limit: int = 0, forcar: bool = False, pausa: float = PAUSA,
            somente: set[str] | None = None) -> dict:
    normas = json.loads(catalogo.read_text(encoding="utf8"))["normas"]
    if somente:
        normas = [n for n in normas if n["numero"] in somente]
    if limit:
        normas = normas[:limit]
    out.mkdir(parents=True, exist_ok=True)
    for var in ("NO_PROXY", "no_proxy"):   # alguns ambientes trazem [::1], que o httpx não aceita
        if var in os.environ:
            os.environ[var] = ",".join(x for x in os.environ[var].split(",") if "[" not in x)
    manifesto, hoje = [], date.today().isoformat()
    with httpx.Client(headers=UA, follow_redirects=True, timeout=60) as c:
        for norma in normas:
            slug = re.sub(r"\W+", "-", norma["titulo"].lower()).strip("-")[:70]
            dest = out / f"{slug}.md"
            if dest.exists() and not forcar:
                manifesto.append({"titulo": norma["titulo"], "arquivo": dest.name, "status": "ja_existia"})
                continue
            urn = urn_lex(norma)
            try:
                meta = c.get(f"https://normas.leg.br/api/public/normas?urn={urn}&&tipo_documento=maior-detalhe")
                meta.raise_for_status()
                dados = meta.json()
                enc = escolher_encoding(dados.get("encoding") or [])
                if not enc:
                    raise ValueError("norma sem texto publicado no normas.leg.br")
                url_texto = enc["contentUrl"].replace("/api/binario/", "/api/public/binario/")
                r = c.get(url_texto)
                r.raise_for_status()
            except (httpx.HTTPError, ValueError) as e:
                manifesto.append({"titulo": norma["titulo"], "urn": urn, "status": "erro", "erro": str(e)})
                print(f"ERRO {norma['titulo']}: {e}")
                time.sleep(pausa)
                continue
            corpo = html_para_texto(r.content)
            artigos = len(re.findall(r"(?m)^Art\.?\s*\d+", corpo))
            dest.write_text(frontmatter(norma, hoje) + "\n" + corpo + "\n", encoding="utf8")
            manifesto.append({"titulo": norma["titulo"], "urn": urn, "url": f"https://normas.leg.br/?urn={urn}",
                              "versao_texto": enc.get("name"), "licenca_fonte": dados.get("license") or dados.get("sdLicense"),
                              "arquivo": dest.name,
                              "status": "coletado", "bytes_html": len(r.content), "chars_texto": len(corpo),
                              "artigos_reconhecidos": artigos,
                              "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
                              "coletado_em": datetime.now().astimezone().isoformat(timespec="seconds")})
            print(f"OK {norma['titulo']}: {artigos} artigos, {len(corpo)} chars")
            time.sleep(pausa)
    resumo = {"total_catalogo": len(normas),
              "coletados": sum(m["status"] == "coletado" for m in manifesto),
              "ja_existiam": sum(m["status"] == "ja_existia" for m in manifesto),
              "erros": [m for m in manifesto if m["status"] == "erro"],
              "artigos_total": sum(m.get("artigos_reconhecidos", 0) for m in manifesto)}
    (out / "manifesto-coleta.json").write_text(
        json.dumps({"resumo": resumo, "itens": manifesto}, ensure_ascii=False, indent=1), encoding="utf8")
    return resumo


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalogo", default=str(RAIZ / "config" / "acervo_fontes.json"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--forcar", action="store_true")
    ap.add_argument("--somente", default="", help="números separados por vírgula, ex.: 14133,12010")
    a = ap.parse_args()
    resumo = coletar(Path(a.catalogo), Path(a.out), a.limit, a.forcar, somente={x.strip() for x in a.somente.split(",") if x.strip()} or None)
    print(json.dumps(resumo, ensure_ascii=False, indent=1))
    return 0 if not resumo["erros"] else 1


if __name__ == "__main__":
    sys.exit(main())
