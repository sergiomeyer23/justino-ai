"""Segmentação jurídica: transforma os arquivos brutos em normas e unidades citáveis.

Unidade citável = artigo (legislação) ou súmula (jurisprudência). Cada unidade
guarda o texto exatamente como veio da fonte (após limpeza de ícones de interface)
e o caminho norma -> unidade, para permitir citação rastreável.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
PUA = re.compile("[\ue000-\uf8ff]")  # ícones de interface (ex.: U+E907 no arquivo de súmulas do STF)
ART_RE = re.compile(r"^Art\.\s*(\d+(?:\.\d{3})*)(?:[º°]|o\b)?(?:-\s?)?([A-Z])?(?![\wÀ-ú])")
HEAD_RE = re.compile(r"^(PARTE|LIVRO|TÍTULO|CAPÍTULO|SEÇÃO|SUBSEÇÃO|DISPOSIÇÕES)\b", re.I)
KEYS = {
    "titulo", "uf", "tipo", "numero", "data", "ementa", "revogada", "versao_texto", "urn", "fonte",
    "baixado_em", "tribunal", "situacao", "id_bnp", "atualizacao_fonte", "data_limite",
}


@dataclass
class Norm:
    norm_id: str
    titulo: str
    tipo: str
    esfera: str  # federal | estadual | municipal | tribunal
    nivel: int  # 1 CF, 2 Constituição estadual/LOM, 3 LC, 4 lei/código/decreto-lei, 5 outros, 9 jurisprudência
    source_file: str
    numero: str = ""
    data: str = ""
    ementa: str = ""
    fonte: str = ""
    baixado_em: str = ""
    versao_texto: str = ""
    revogada: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class Unit:
    unit_id: str
    norm_id: str
    kind: str  # artigo | sumula | cabecalho | ementa
    label: str
    heading: str
    text: str
    meta: dict = field(default_factory=dict)


def clean(text: str) -> str:
    text = PUA.sub("", text)
    for a, b in LIGATURES.items():  # ligaduras tipográficas dos PDFs (ﬁ, ﬂ...) quebrariam a busca por "fiscalização"
        text = text.replace(a, b)
    return text.replace("\u00a0", " ").replace("\ufeff", "")


def parse_frontmatter(line: str) -> dict:
    """Lê `chave: "valor" chave2: valor2 chave3: ` (valores vazios permitidos)."""
    out: dict[str, str] = {}
    i, n = 0, len(line)
    while i < n:
        m = re.compile(r"\s*([a-z_]+):\s?").match(line, i)
        if not m or m.group(1) not in KEYS:
            break
        key = m.group(1)
        i = m.end()
        if i < n and line[i] == '"':
            j = i + 1
            buf = []
            while j < n and line[j] != '"':
                if line[j] == "\\" and j + 1 < n:
                    j += 1
                buf.append(line[j])
                j += 1
            out[key] = "".join(buf)
            i = j + 1
        else:
            nxt = re.compile(r"([a-z_]+): ").match(line, i)
            if nxt and nxt.group(1) in KEYS:
                out[key] = ""
            else:
                j = i
                while j < n and not line[j].isspace():
                    j += 1
                out[key] = line[i:j]
                i = j
    return out


TIPO_SLUG = {
    "Lei Ordinária": "LEI", "Lei Complementar": "LC", "Decreto-Lei": "DL", "Decreto": "DEC",
    "Medida Provisória": "MPV", "Emenda Constitucional": "EC", "Constituição Estadual": "CE",
}


def _nivel(tipo: str) -> int:
    t = tipo.lower()
    if "constitui" in t or "emenda constitucional" in t:
        return 2
    if "complementar" in t:
        return 3
    return 4


def _slug_numero(numero: str) -> str:
    return re.sub(r"\D", "", numero)


_NIVEL_HEADING = {"PARTE": 0, "LIVRO": 1, "TÍTULO": 2, "CAPÍTULO": 3,
                  "SEÇÃO": 4, "SUBSEÇÃO": 5, "DISPOSIÇÕES": 3}


def _heading_descritivo(s: str) -> bool:
    """A linha de heading já traz nome além do número? ('TÍTULO I DAS PESSOAS')"""
    resto = re.sub(r"^(PARTE|LIVRO|TÍTULO|CAPÍTULO|SEÇÃO|SUBSEÇÃO|DISPOSIÇÕES)\b"
                   r"[\s\-–—]*(GERAIS|FINAIS|PRELIMINARES|TRANSITÓRIAS|ESPECIAL|GERAL|ÚNICO|"
                   r"[IVXLCDM]+|\d+|E)*", "", s, flags=re.I)
    return len(re.findall(r"[A-Za-zÀ-ÿ]{3,}", resto)) > 0


def _eh_subtitulo(s: str) -> bool:
    """Linha logo após um heading que é o nome dele ('DA AUSÊNCIA', 'Da Curadoria...').

    Conservador: curta, sem ponto final de frase, caixa alta ou título
    começando por preposição. A linha continua também no corpo/cabeçalho
    (texto oficial exibido não muda); aqui ela só entra na trilha.
    """
    if not (3 <= len(s) < 120) or ART_RE.match(s) or s.endswith((".", ";", ":", ",")):
        return False
    letras = [c for c in s if c.isalpha()]
    if len(letras) < 3:
        return False
    if sum(c.isupper() for c in letras) / len(letras) > 0.7:
        return True
    return bool(re.match(r"^(Da|Do|Das|Dos|De|Disposições)\s+[A-ZÀ-Ú]", s)) and \
        not re.search(r"\b(é|são|fica|deverá|poderá|será)\b", s, re.I)


def split_articles(lines: list[str]) -> tuple[list[str], list[tuple[str, str, list[str], str]]]:
    """Divide linhas em (cabeçalho, [(art_id, rótulo, linhas, trilha)]).

    Fase 5.4: a trilha é a pilha hierárquica completa (PARTE > LIVRO >
    TÍTULO > CAPÍTULO > SEÇÃO > SUBSEÇÃO), com o subtítulo descritivo
    quando ele vem na linha seguinte ao heading. Antes guardava só os
    dois últimos headings, o que gerava trilhas erradas do tipo
    'CAPÍTULO II > CAPÍTULO III' (anterior + atual, sem nome nenhum).
    """
    header: list[str] = []
    arts: list[tuple[str, str, list[str], str]] = []
    pilha: list[tuple[int, str]] = []  # (nível, texto do heading)
    pendente_subtitulo = False
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        m = ART_RE.match(s)
        if m:
            pendente_subtitulo = False
            num = m.group(1).replace(".", "") + (m.group(2) or "")
            arts.append((num, f"Art. {num}", [s], " > ".join(t for _, t in pilha)))
            continue
        hm = HEAD_RE.match(s)
        if hm and len(s) < 160:
            nivel = _NIVEL_HEADING[hm.group(1).upper()]
            while pilha and pilha[-1][0] >= nivel:
                pilha.pop()
            pilha.append((nivel, s))
            pendente_subtitulo = not _heading_descritivo(s)
            if not arts:
                header.append(s)
            continue
        if pendente_subtitulo:
            pendente_subtitulo = False
            if _eh_subtitulo(s) and pilha:
                nivel, texto = pilha[-1]
                pilha[-1] = (nivel, f"{texto} {s}")
                # sem `continue`: a linha segue para cabeçalho/corpo como antes
        if not arts:
            header.append(s)
        else:
            arts[-1][2].append(s)
    return header, arts


def _unique_art_ids(arts):
    seen: dict[str, int] = {}
    out = []
    for num, label, body, head in arts:
        seen[num] = seen.get(num, 0) + 1
        uid = num if seen[num] == 1 else f"{num}#{seen[num]}"
        out.append((uid, label, body, head))
    return out


def units_from_lines(norm_id: str, lines: list[str], header_label: str = "Cabeçalho") -> list[Unit]:
    header, arts = split_articles(lines)
    units: list[Unit] = []
    if header:
        units.append(Unit(f"{norm_id}:cab", norm_id, "cabecalho", header_label, "", clean("\n".join(header))))
    for uid, label, body, head in _unique_art_ids(arts):
        units.append(Unit(f"{norm_id}:art.{uid}", norm_id, "artigo", label, head, clean("\n".join(body))))
    return units


# ---------------------------------------------------------------- arquivos de legislação


def segment_frontmatter_file(path: str, text: str, esfera: str, uf_default: str = "") -> tuple[list[Norm], list[Unit]]:
    """Arquivos com linhas `titulo: "..." tipo: ...` (federal, CE-PR)."""
    lines = text.split("\n")
    idx = [i for i, ln in enumerate(lines) if ln.startswith('titulo: "')]
    norms: list[Norm] = []
    units: list[Unit] = []
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        body = lines[i + 1 : end]
        if k + 1 < len(idx) and body and len(body[-1]) < 140 and not ART_RE.match(body[-1]):
            body = body[:-1]  # rótulo de seção do próximo item
        fm = parse_frontmatter(lines[i])
        tipo = fm.get("tipo", "")
        num = _slug_numero(fm.get("numero", ""))
        slug = TIPO_SLUG.get(tipo, re.sub(r"\W", "", tipo)[:4].upper())
        year = fm.get("data", "")[:4]
        if esfera == "estadual":
            nid = f"PR-{slug}-{num}-{year}" if num else f"PR-{slug}-{year}"
        else:
            nid = f"BR-{slug}-{num}" if num else f"BR-{slug}-{year}"
        norm = Norm(nid, fm.get("titulo", ""), tipo, esfera, _nivel(tipo), path, fm.get("numero", ""), fm.get("data", ""),
                    fm.get("ementa", ""), fm.get("fonte", ""), fm.get("baixado_em", ""), fm.get("versao_texto", ""), fm.get("revogada", ""))
        norms.append(norm)
        units += units_from_lines(nid, body)
    return norms, units


def segment_cf(path: str, text: str) -> tuple[list[Norm], list[Unit]]:
    lines = text.split("\n")
    if lines and lines[0].strip() == "Tab 1":
        lines = lines[1:]
    split = next((i for i, ln in enumerate(lines) if ln.strip().startswith("ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS")), None)
    main, adct = (lines[:split], lines[split + 1 :]) if split else (lines, [])
    src = "texto compilado do Planalto, obtido em 2026-10-20 (conforme cabeçalho do arquivo)"
    norms = [Norm("BR-CF1988", "Constituição da República Federativa do Brasil de 1988", "Constituição", "federal", 1, path, "", "1988-10-05", "", "", "2026-10-20", src)]
    units = units_from_lines("BR-CF1988", main[3:] if len(main) > 3 else main, "Preâmbulo e avisos")
    if adct:
        norms.append(Norm("BR-CF1988-ADCT", "Ato das Disposições Constitucionais Transitórias", "Constituição", "federal", 1, path, "", "1988-10-05", "", "", "2026-10-20", src))
        units += units_from_lines("BR-CF1988-ADCT", adct, "ADCT")
    return norms, units


_LAW_PR = re.compile(r"^Lei\s+([\d.]+)\s+-\s+(\d{1,2}) de (\w+) de (\d{4})\s*$")
MESES = {m: i + 1 for i, m in enumerate("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split())}


def segment_pr_laws(path: str, text: str) -> tuple[list[Norm], list[Unit]]:
    lines = text.split("\n")
    heads = [i for i, ln in enumerate(lines) if _LAW_PR.match(ln) and i + 1 < len(lines) and lines[i + 1].startswith("Fonte oficial:")]
    norms, units = [], []
    for k, i in enumerate(heads):
        end = heads[k + 1] if k + 1 < len(heads) else len(lines)
        m = _LAW_PR.match(lines[i])
        num = m.group(1).replace(".", "")
        data = f"{m.group(4)}-{MESES.get(m.group(3).lower(), 0):02d}-{int(m.group(2)):02d}"
        body = lines[i + 2 : end]
        ementa = ""
        for j, ln in enumerate(body):
            if ln.strip() == "Súmula:" and j + 1 < len(body):
                ementa = body[j + 1].strip()
                break
        nid = f"PR-LEI-{num}-{m.group(4)}"
        norms.append(Norm(nid, f"Lei Estadual (PR) nº {m.group(1)}/{m.group(4)}", "Lei Ordinária", "estadual", 4, path, num, data, ementa,
                          lines[i + 1].replace("Fonte oficial:", "").strip(), "2026-12-20", "texto do sistema Legislação PR (coleta 20/12/2026)"))
        units += units_from_lines(nid, body)
    return norms, units


_LAW_CAS = re.compile(r"^Lei Ordinária nº ([\d.]+), de (.+)$")


def segment_cascavel_laws(path: str, text: str) -> tuple[list[Norm], list[Unit]]:
    lines = text.split("\n")
    heads = [i for i, ln in enumerate(lines) if _LAW_CAS.match(ln) and i + 1 < len(lines) and lines[i + 1].startswith("Número:")]
    norms, units = [], []
    for k, i in enumerate(heads):
        end = heads[k + 1] if k + 1 < len(heads) else len(lines)
        m = _LAW_CAS.match(lines[i])
        num = m.group(1).replace(".", "")
        blk = lines[i + 1 : end]
        meta = {}
        body_start = 0
        for j, ln in enumerate(blk[:8]):
            for key in ("Número", "Data", "Ementa", "Fonte oficial (SAPL)", "PDF oficial"):
                if ln.startswith(key + ":"):
                    meta[key] = ln.split(":", 1)[1].strip()
                    body_start = j + 1
        nid = f"CAS-LEI-{num}-2026"
        ementa = meta.get("Ementa", "")
        norms.append(Norm(nid, f"Lei Ordinária Municipal (Cascavel/PR) nº {m.group(1)}/2026", "Lei Ordinária", "municipal", 4, path, num, meta.get("Data", ""),
                          ementa, meta.get("Fonte oficial (SAPL)", ""), "2026-12-20", "texto OCR do PDF oficial (SAPL), qualidade variável",
                          extra={"pdf": meta.get("PDF oficial", ""), "ocr": True}))
        body = blk[body_start:]
        us = units_from_lines(nid, body, "Texto (OCR)")
        # a ementa vira unidade própria (texto limpo, vem do cadastro oficial)
        units.append(Unit(f"{nid}:ementa", nid, "ementa", "Ementa", "", clean(ementa) or norms[-1].titulo))
        for u in us:
            if u.kind == "cabecalho":
                u.label = "Texto integral (OCR)"
        units += us
    return norms, units


def segment_lom(path: str, text: str) -> tuple[list[Norm], list[Unit]]:
    """Lei Orgânica de Cascavel: texto corrido; separa por 'Art. N' maiúsculo após ponto."""
    body = clean(" ".join(ln.strip() for ln in text.split("\n")[3:]))
    body = re.sub(r"\s+\d+/74\s+", " ", body)
    norm = Norm("CAS-LOM-1990", "Lei Orgânica do Município de Cascavel/PR (consolidada)", "Lei Orgânica", "municipal", 2, path, "1/1990", "1990-04-05", "",
                "https://www.camaracascavel.pr.gov.br/download/arquivo/52375/artigo/", "", "PDF consolidado da Câmara (impresso em 26/10/2023)")
    parts = re.split(r"(?=(?<=[.;:\)\"”]) Art\. \d+[º°]?[\s.-])", body)
    units = []
    seen: dict[str, int] = {}
    for p in parts:
        p = p.strip()
        m = ART_RE.match(p)
        if not m:
            if p:
                units.append(Unit("CAS-LOM-1990:cab", norm.norm_id, "cabecalho", "Preâmbulo e disposições iniciais", "", p))
            continue
        num = m.group(1).replace(".", "") + (m.group(2) or "")
        seen[num] = seen.get(num, 0) + 1
        uid = num if seen[num] == 1 else f"{num}#{seen[num]}"
        units.append(Unit(f"CAS-LOM-1990:art.{uid}", norm.norm_id, "artigo", f"Art. {num}", "", p))
    return [norm], units


def segment_lom_official(path: str, text: str) -> tuple[list[Norm], list[Unit]]:
    """LOM a partir do texto do PDF oficial consolidado (pdftotext), muito mais estruturado que o texto do acervo antigo.

    O PDF compilado exibe redações antigas e novas lado a lado (ex.: art. 67-A, § 1º duas vezes); isso é preservado
    e sinalizado, não resolvido.
    """
    lines = []
    for ln in clean(text).replace("\f", "\n").split("\n"):
        if re.search(r"LeisMunicipais\.com\.br - Lei Org", ln) or re.fullmatch(r"\s*\d+/74\s*", ln):
            continue
        lines.append(ln.rstrip())
    norm = Norm("CAS-LOM-1990", "Lei Orgânica do Município de Cascavel/PR (consolidada)", "Lei Orgânica", "municipal", 2, path, "1/1990", "1990-04-05", "",
                "https://www.camaracascavel.pr.gov.br/download/arquivo/52375/artigo/", "2026-12-21", "PDF consolidado da Câmara (gerado em 26/10/2023; cita emendas até a ELO 30/2023)",
                extra={"base": "pdf_oficial_baixado_2026-12-21", "compilado_com_redacoes_sobrepostas": True,
                       "emendas_posteriores_nao_integradas": ["ELO 31/2023 (06/11/2023)", "ELO 32/2023 (22/12/2023)"]})
    return [norm], units_from_lines(norm.norm_id, lines, "Preâmbulo e disposições iniciais")


# ---------------------------------------------------------------- jurisprudência


def segment_stf_sv(path: str, text: str) -> tuple[list[Norm], list[Unit]]:
    lines = text.split("\n")
    idx = [i for i, ln in enumerate(lines) if ln.startswith('titulo: "')]
    norm = Norm("STF-SV", "Súmulas Vinculantes do STF", "Súmula vinculante", "tribunal", 9, path, "", "", "", "Banco Nacional de Precedentes (CNJ), via ctresb/leis", "2026-10-15", "BNP/CNJ, atualização 22/05/2025")
    units = []
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        fm = parse_frontmatter(lines[i])
        body = lines[i + 1 : end]
        q = ""
        for j, ln in enumerate(body):
            if ln.strip() == "Questão" and j + 1 < len(body):
                q = body[j + 1].strip()
                break
        n = fm.get("numero", "")
        units.append(Unit(f"STF-SV:{n}", "STF-SV", "sumula", f"Súmula Vinculante {n}", "", clean(q),
                          {"numero": int(n), "vinculante": True, "situacao": fm.get("situacao", ""), "tribunal": "STF"}))
    return [norm], units


_SUM_HEAD = re.compile(r"^Súmula nº (\d+) do STJ$")


def segment_stj_sumulas(path: str, text: str) -> tuple[list[Norm], list[Unit]]:
    lines = text.split("\n")
    idx = [i for i, ln in enumerate(lines) if _SUM_HEAD.match(ln)]
    units = []
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        n = int(_SUM_HEAD.match(lines[i]).group(1))
        blk = lines[i + 1 : end]
        enun, area, orgao, data = "", "", "", ""
        for ln in blk:
            if ln.startswith("Enunciado "):
                enun = ln[len("Enunciado "):].strip()
            elif ln.startswith("Órgão Julgador "):
                orgao = ln[len("Órgão Julgador "):].strip()
            elif ln.startswith("Data da Decisão "):
                data = ln[len("Data da Decisão "):].strip()
        area = blk[1].strip() if len(blk) > 1 else ""
        units.append(Unit(f"STJ-SUM:{n}", "STJ-SUM", "sumula", f"Súmula {n} do STJ", area, clean(enun),
                          {"numero": n, "vinculante": False, "tribunal": "STJ", "orgao": orgao, "data_decisao": data, "origem": "acervo_notebook"}))
    return [], units


STJ_NORM = Norm("STJ-SUM", "Súmulas do STJ", "Súmula", "tribunal", 9, "", "", "", "", "https://scon.stj.jus.br/SCON/sumstj/", "2026-12-21", "PDF oficial 'Enunciados' (STJ, 05/12/2025) e acervo do notebook")


def parse_stj_official(text: str) -> dict[int, dict]:
    """Lê o PDF oficial 'Enunciados das Súmulas do STJ' (pdftotext -layout).

    status: '' (sem marca), CANCELADA, REVOGADA ou ALTERADA, conforme o cabeçalho do PDF.
    """
    out: dict[int, dict] = {}
    parts = re.split(r"^\f?● SÚMULA (\d+)(?:\s*\(SÚMULA (CANCELADA|REVOGADA|ALTERADA)\))?\s+VEJA MAIS\s*$", text, flags=re.M)
    for k in range(1, len(parts), 3):
        n = int(parts[k])
        status = parts[k + 1] or ""
        body = parts[k + 2]
        body = re.sub(r"scon\.stj\.jus\.br/SCON/sumstj/\s+\d+\s*", " ", body)
        body = re.sub(r"\s+", " ", body).strip()
        out[n] = {"texto": body, "status": status, "cancelada": status in ("CANCELADA", "REVOGADA")}
    return out
