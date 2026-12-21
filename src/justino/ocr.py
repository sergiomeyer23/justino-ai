"""Pipeline de OCR página a página para PDFs oficiais.

Princípios (Fase 3):
- texto nativo (pdftotext) primeiro; OCR só nas páginas sem texto utilizável;
- o PDF original nunca é alterado (só leitura; hash SHA-256 registrado);
- cada trecho conserva a página de origem e o método (nativo ou OCR);
- a confiança vem do próprio Tesseract (confiança por palavra, 0-100);
- NENHUMA correção automática do texto (nem por modelo generativo): trechos de
  confiança baixa apenas são sinalizados para revisão humana;
- consumo de memória controlado: uma página por vez, renderizada em disco
  temporário e removida logo após o reconhecimento.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

# --- limiares (documentados em docs/ocr-pipeline.md; escolhidos a priori, não ajustados em teste) ---
REGRA_CLASSIFICACAO = 4        # v3 (v2 + revisão só se ambíguo): imagem de página inteira + pouco texto nativo
FULLPAGE_PIXELS = 1_500_000    # imagem com pelo menos isto cobre a página (digitalização)
SHORT_NATIVE_WITH_IMAGE = 1000 # texto nativo curto + imagem de página inteira = suspeito
MIN_NATIVE_CHARS = 120        # abaixo disso a página é tratada como digitalizada
SUSPECT_STOPWORD_RATIO = 0.18  # texto nativo com poucas palavras-função do português é suspeito
LOW_CONF_WORD = 60            # palavra com confiança < 60 é "duvidosa"
LOW_CONF_LINE = 70            # linha com confiança média < 70 vai para revisão
LOW_CONF_PAGE = 80            # página com confiança média < 80 é sinalizada
DPI = 300

STOPWORDS = frozenset(
    "de da do das dos a o as os e em no na nos nas que para por com um uma ao aos à se ou é lei art "
    "municipal fica ficam será sua seu poder executivo município".split()
)
_WORD = re.compile(r"[A-Za-zÀ-ÿ]+")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def stopword_ratio(text: str) -> float:
    words = [w.lower() for w in _WORD.findall(text)]
    if len(words) < 8:
        return 0.0
    return sum(w in STOPWORDS for w in words) / len(words)


def classify_native(text: str) -> dict:
    """Classifica o texto nativo de UMA página. Não toca em arquivos."""
    stripped = re.sub(r"\s+", "", text)
    n = len(stripped)
    ratio = stopword_ratio(text)
    if n < MIN_NATIVE_CHARS:
        kind = "digitalizada"          # sem camada de texto útil -> OCR
    elif ratio < SUSPECT_STOPWORD_RATIO:
        kind = "nativo_suspeito"       # há texto, mas parece ruído -> OCR também e comparar
    else:
        kind = "nativo_ok"
    return {"chars": n, "stopword_ratio": round(ratio, 3), "tipo": kind}


# --- Tesseract -------------------------------------------------------------------------------

def tesseract_env() -> tuple[str | None, dict]:
    """Localiza o tesseract (PATH ou instalação em espaço de usuário). Devolve (binário, env)."""
    env = dict(os.environ)
    prefix = Path(os.environ.get("JUSTINO_TESSERACT_PREFIX", str(Path.home() / ".local/opt/tesseract")))
    binp = prefix / "usr/bin/tesseract"
    if binp.exists():
        lib = prefix / "usr/lib/x86_64-linux-gnu"
        env["LD_LIBRARY_PATH"] = f"{lib}:{env.get('LD_LIBRARY_PATH', '')}".rstrip(":")
        env["TESSDATA_PREFIX"] = str(prefix / "usr/share/tesseract-ocr/5/tessdata")
        return str(binp), env
    sys_bin = shutil.which("tesseract")
    return (sys_bin, env) if sys_bin else (None, env)


def tesseract_version() -> str | None:
    binp, env = tesseract_env()
    if not binp:
        return None
    r = subprocess.run([binp, "--version"], capture_output=True, text=True, env=env)
    return (r.stdout or r.stderr).splitlines()[0].strip()


@dataclass
class OcrLine:
    text: str
    conf: float
    n_words: int
    block: int = 0


@dataclass
class OcrPage:
    lines: list[OcrLine] = field(default_factory=list)

    @property
    def text(self) -> str:
        out, last_block = [], None
        for ln in self.lines:
            if last_block is not None and ln.block != last_block:
                out.append("")
            out.append(ln.text)
            last_block = ln.block
        return "\n".join(out)

    @property
    def words(self) -> int:
        return sum(ln.n_words for ln in self.lines)

    @property
    def conf_mean(self) -> float:
        tot = sum(ln.n_words for ln in self.lines)
        return round(sum(ln.conf * ln.n_words for ln in self.lines) / tot, 1) if tot else 0.0


def parse_tsv(tsv: str) -> OcrPage:
    """Converte a saída TSV do Tesseract em linhas com confiança média por linha."""
    page = OcrPage()
    cur_key, words, confs = None, [], []

    def flush():
        if words:
            page.lines.append(OcrLine(" ".join(words), round(sum(confs) / len(confs), 1), len(words), cur_key[0] if cur_key else 0))

    for row in tsv.splitlines()[1:]:
        c = row.split("\t")
        if len(c) < 12 or c[0] != "5":  # nível 5 = palavra
            continue
        text = c[11].strip()
        try:
            conf = float(c[10])
        except ValueError:
            continue
        if not text or conf < 0:
            continue
        key = (int(c[2]), int(c[3]), int(c[4]))
        if key != cur_key:
            flush()
            cur_key, words, confs = key, [], []
        words.append(text)
        confs.append(conf)
    flush()
    return page


def ocr_image(img: Path, lang: str = "por", psm: int = 3, timeout: int = 180) -> OcrPage:
    binp, env = tesseract_env()
    if not binp:
        raise RuntimeError("tesseract não encontrado")
    env["OMP_THREAD_LIMIT"] = "1"  # memória e CPU previsíveis; o paralelismo é por página
    r = subprocess.run(
        [binp, str(img), "stdout", "-l", lang, "--oem", "1", "--psm", str(psm), "tsv"],
        capture_output=True, text=True, env=env, timeout=timeout,
    )
    if r.returncode != 0:
        raise RuntimeError(f"tesseract falhou: {r.stderr.strip()[:300]}")
    return parse_tsv(r.stdout)


ROTATE_BELOW_CONF = 60.0


def detect_rotation(img: Path, timeout: int = 120) -> int:
    """Rotação horária (0/90/180/270) que o OSD do Tesseract indica para endireitar a página; 0 se não souber."""
    binp, env = tesseract_env()
    if not binp:
        return 0
    env["OMP_THREAD_LIMIT"] = "1"
    try:
        r = subprocess.run([binp, str(img), "stdout", "--psm", "0"], capture_output=True, text=True, env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 0
    m = re.search(r"Rotate:\s+(\d+)", r.stdout)
    return int(m.group(1)) if r.returncode == 0 and m and int(m.group(1)) in (90, 180, 270) else 0


def ocr_image_oriented(img: Path, **kw) -> tuple[OcrPage, int]:
    """OCR; se a confiança sai baixa, testa a rotação indicada pelo OSD e fica com a melhor. Devolve (página, graus aplicados)."""
    pg = ocr_image(img, **kw)
    if pg.conf_mean is not None and pg.conf_mean >= ROTATE_BELOW_CONF:
        return pg, 0
    rot = detect_rotation(img)
    if not rot:
        return pg, 0
    from PIL import Image  # só aqui: a dependência é opcional
    rimg = img.with_name(img.stem + f".r{rot}.png")
    try:
        with Image.open(img) as im:
            im.rotate(-rot, expand=True).save(rimg)   # PIL gira no sentido anti-horário
        pg2 = ocr_image(rimg, **kw)
    finally:
        rimg.unlink(missing_ok=True)
    if (pg2.conf_mean or 0) > (pg.conf_mean or 0):
        return pg2, rot
    return pg, 0


# --- PDF -------------------------------------------------------------------------------------

def pdf_pages(pdf: Path) -> int:
    r = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
    m = re.search(r"^Pages:\s+(\d+)", r.stdout, re.M)
    if not m:
        raise RuntimeError(f"pdfinfo não leu o número de páginas: {r.stderr.strip()[:200]}")
    return int(m.group(1))


def fullpage_image_pages(pdf: Path) -> set[int]:
    """Páginas que contêm uma imagem grande (digitalização). Usa `pdfimages -list`."""
    r = subprocess.run(["pdfimages", "-list", str(pdf)], capture_output=True, text=True, errors="replace")
    out: set[int] = set()
    for ln in r.stdout.splitlines()[2:]:
        parts = ln.split()
        if len(parts) > 4 and parts[0].isdigit() and parts[3].isdigit() and parts[4].isdigit():
            if int(parts[3]) * int(parts[4]) >= FULLPAGE_PIXELS:
                out.add(int(parts[0]))
    return out


def native_text(pdf: Path, page: int) -> str:
    r = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(pdf), "-"],
                       capture_output=True, text=True, errors="replace")
    return r.stdout


def render_page(pdf: Path, page: int, workdir: Path, dpi: int = DPI) -> Path:
    prefix = workdir / f"p{page}"
    subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-gray", "-png", str(pdf), str(prefix)],
                   check=True, capture_output=True)
    cands = sorted(workdir.glob(f"p{page}-*.png"))
    if not cands:
        raise RuntimeError(f"pdftoppm não gerou imagem da página {page}")
    return cands[0]


def process_pdf(pdf: Path, out_dir: Path, doc_id: str | None = None, force: bool = False) -> dict:
    """Processa um PDF inteiro; grava texto por página + manifesto; devolve o manifesto.

    Idempotente: se o manifesto existe e o SHA-256 do PDF não mudou, reaproveita.
    """
    import json

    doc_id = doc_id or pdf.stem
    ddir = out_dir / doc_id
    mpath = ddir / "manifest.json"
    digest = sha256_file(pdf)
    if mpath.exists() and not force:
        old = json.loads(mpath.read_text(encoding="utf8"))
        if old.get("sha256") == digest and old.get("concluido") and old.get("regra_classificacao") == REGRA_CLASSIFICACAO:
            return old
    ddir.mkdir(parents=True, exist_ok=True)
    man = {"doc_id": doc_id, "arquivo": pdf.name, "sha256": digest, "bytes": pdf.stat().st_size,
           "motor_ocr": tesseract_version(), "regra_classificacao": REGRA_CLASSIFICACAO, "idioma": "por", "dpi": DPI, "psm": 3,
           "limiares": {"min_chars_nativo": MIN_NATIVE_CHARS, "stopword_suspeito": SUSPECT_STOPWORD_RATIO,
                        "palavra_baixa": LOW_CONF_WORD, "linha_baixa": LOW_CONF_LINE, "pagina_baixa": LOW_CONF_PAGE},
           "paginas": [], "erros": [], "concluido": False}
    try:
        npages = pdf_pages(pdf)
    except Exception as e:  # noqa: BLE001 - registrar e seguir
        man["erros"].append({"etapa": "pdfinfo", "erro": str(e)})
        mpath.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf8")
        return man
    man["n_paginas"] = npages
    doubtful = []
    img_pages = fullpage_image_pages(pdf)
    with tempfile.TemporaryDirectory(prefix="justino-ocr-") as tmp:
        for p in range(1, npages + 1):
            entry = {"pagina": p}
            try:
                nat = native_text(pdf, p)
                cls = classify_native(nat)
                if cls["tipo"] == "nativo_ok" and p in img_pages and cls["chars"] < SHORT_NATIVE_WITH_IMAGE:
                    cls["tipo"] = "nativo_curto_com_imagem"   # só cabeçalho/rodapé sobre uma digitalização?
                entry.update(cls)
                chosen_text, method, conf = nat, "nativo", None
                if cls["tipo"] != "nativo_ok":
                    img = render_page(pdf, p, Path(tmp))
                    try:
                        pg, rot = ocr_image_oriented(img)
                    finally:
                        img.unlink(missing_ok=True)
                    entry.update({"ocr_chars": len(re.sub(r"\s+", "", pg.text)), "ocr_palavras": pg.words, "ocr_confianca": pg.conf_mean})
                    if rot:
                        entry["rotacao_aplicada"] = rot
                    ocr_text = pg.text
                    (ddir / f"page-{p:03d}.ocr.txt").write_text(ocr_text, encoding="utf8")
                    if cls["tipo"] == "digitalizada":
                        chosen_text, method, conf = ocr_text, "ocr", pg.conf_mean
                    elif cls["tipo"] == "nativo_curto_com_imagem":
                        o_chars = entry["ocr_chars"]
                        if o_chars > 1.5 * cls["chars"]:
                            chosen_text, method, conf = ocr_text, "ocr", pg.conf_mean
                        entry["escolha_heuristica"] = {"chars_nativo": cls["chars"], "chars_ocr": o_chars}
                        if o_chars <= 1.5 * cls["chars"]:      # OCR não trouxe claramente mais texto: escolha ambígua
                            entry["revisar"] = True
                    else:  # nativo_suspeito: mantém ambos; escolha pelo critério documentado, sinalizada para revisão
                        o_ratio = stopword_ratio(ocr_text)
                        if o_ratio > cls["stopword_ratio"]:
                            chosen_text, method, conf = ocr_text, "ocr", pg.conf_mean
                        entry["escolha_heuristica"] = {"stopword_nativo": cls["stopword_ratio"], "stopword_ocr": round(o_ratio, 3)}
                        entry["revisar"] = True
                    if conf is not None and conf < LOW_CONF_PAGE:
                        entry["revisar"] = True
                    for ln in pg.lines:
                        if ln.conf < LOW_CONF_LINE and method == "ocr":
                            doubtful.append({"doc_id": doc_id, "pagina": p, "confianca": ln.conf, "texto": ln.text})
                    n_low = sum(1 for ln in pg.lines if ln.conf < LOW_CONF_LINE)
                    entry["linhas_duvidosas"] = n_low
                entry["metodo"] = method
                entry["confianca"] = conf
                (ddir / f"page-{p:03d}.txt").write_text(chosen_text, encoding="utf8")
            except Exception as e:  # noqa: BLE001
                entry["erro"] = str(e)[:300]
                man["erros"].append({"pagina": p, "erro": str(e)[:300]})
            man["paginas"].append(entry)
    ok_pages = [e for e in man["paginas"] if "erro" not in e]
    man["paginas_ok"] = len(ok_pages)
    man["completo"] = len(ok_pages) == npages
    man["n_ocr"] = sum(1 for e in ok_pages if e.get("metodo") == "ocr")
    man["n_nativo"] = sum(1 for e in ok_pages if e.get("metodo") == "nativo")
    confs = [e["confianca"] for e in ok_pages if e.get("confianca") is not None]
    man["confianca_media_ocr"] = round(sum(confs) / len(confs), 1) if confs else None
    man["revisar_paginas"] = [e["pagina"] for e in ok_pages if e.get("revisar")]
    man["concluido"] = True
    full = []
    for e in man["paginas"]:
        f = ddir / f"page-{e['pagina']:03d}.txt"
        if f.exists():
            full.append(f"\n\f[[pagina {e['pagina']}]]\n" + f.read_text(encoding="utf8"))
    (ddir / "texto.txt").write_text("".join(full), encoding="utf8")
    (ddir / "duvidosos.json").write_text(json.dumps(doubtful, ensure_ascii=False, indent=1), encoding="utf8")
    mpath.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf8")
    return man
