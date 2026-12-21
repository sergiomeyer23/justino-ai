"""Leitura e normalização de referências legislativas em texto livre.

O que faz (e só isso): encontrar, em uma pergunta ou em um trecho, menções a
  - normas por número ("Lei 11.340/2006", "Lei Municipal de Cascavel 7.919", "LC 139");
  - normas por nome popular ou sigla ("Maria da Penha", "CDC", "CLT") - só as da tabela de apelidos;
  - súmulas ("Súmula 297", "Súmula Vinculante 13", "SV 11", "súmulas 5 e 7 do STJ");
  - dispositivos ("art. 5º, § 2º, inciso III, alínea b", "parágrafo único");
e ligar o dispositivo à norma citada logo depois ("art. 7º da Lei 11.340").

O que NÃO faz: não diz se a norma existe no acervo, nem se está em vigor. Isso é papel de
`presenca.py`/`norm_status`. Aqui só se lê o que a pessoa escreveu.

Os apelidos oficiais vêm de `config/verificacao_federal.json` (API de Dados Abertos do Senado).
Poucas entradas extras (CF, CE-PR, LOM) são nomes oficiais óbvios e ficam marcadas `fonte="autor"`.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import replace, dataclass, field
from pathlib import Path

ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
MESES = "janeiro fevereiro março marco abril maio junho julho agosto setembro outubro novembro dezembro".split()


def roman_to_int(s: str) -> int | None:
    s = s.upper()
    if not s or any(ch not in ROMANOS for ch in s):
        return None
    tot = 0
    for i, ch in enumerate(s):
        v = ROMANOS[ch]
        tot += -v if i + 1 < len(s) and ROMANOS[s[i + 1]] > v else v
    return tot


def fold(s: str) -> str:
    """minúsculas e sem acento, mantendo o MESMO comprimento (as posições continuam valendo)."""
    out = []
    for ch in s:
        d = unicodedata.normalize("NFKD", ch)
        out.append(d[0].lower() if d else ch.lower())
    return "".join(out)


# --- tipos -----------------------------------------------------------------------------------

@dataclass(frozen=True)
class NormRef:
    tipo: str                      # lei | lc | dl | decreto | mp | ec | cf | ce | lom | outra
    numero: str | None             # só dígitos, sem pontos ("11340"); None para nome popular sem número
    ano: int | None = None
    esfera: str | None = None      # federal | estadual | municipal | None (não dito)
    municipio: str | None = None
    norm_id: str | None = None     # preenchido quando veio de apelido/sigla da tabela
    apelido: str | None = None     # texto que a pessoa usou ("Maria da Penha")
    origem: str = "numero"         # numero | apelido | sigla
    bruto: str = ""
    span: tuple[int, int] = (0, 0)

    def rotulo(self) -> str:
        nome = {"lei": "Lei", "lc": "Lei Complementar", "dl": "Decreto-Lei", "decreto": "Decreto",
                "mp": "Medida Provisória", "ec": "Emenda Constitucional"}.get(self.tipo, self.tipo.upper())
        if self.numero:
            n = f"{int(self.numero):,}".replace(",", ".") if self.numero.isdigit() else self.numero
            ano = f"/{self.ano}" if self.ano else ""
            esf = {"municipal": " (municipal)", "estadual": " (estadual)"}.get(self.esfera or "", "")
            mun = f" de {self.municipio}" if self.municipio else ""
            return f"{nome}{esf}{mun} nº {n}{ano}"
        return self.apelido or nome


@dataclass(frozen=True)
class SumRef:
    numero: int
    vinculante: bool = False
    orgao: str | None = None       # STF | STJ | TST | TSE | None
    bruto: str = ""
    span: tuple[int, int] = (0, 0)


@dataclass(frozen=True)
class ArtRef:
    artigo: str                    # "5", "1.048", "121-A"
    paragrafo: str | None = None   # "2" ou "unico"
    inciso: int | None = None
    alinea: str | None = None
    norma: NormRef | None = None   # norma a que o artigo foi ligado, se houver
    bruto: str = ""
    span: tuple[int, int] = (0, 0)


@dataclass
class Parsed:
    normas: list[NormRef] = field(default_factory=list)
    sumulas: list[SumRef] = field(default_factory=list)
    artigos: list[ArtRef] = field(default_factory=list)

    def vazio(self) -> bool:
        return not (self.normas or self.sumulas or self.artigos)


# --- apelidos --------------------------------------------------------------------------------

# Nomes oficiais óbvios que não passam pela API do Senado (CF/CE/LOM). Marcados "autor".
EXTRAS = [
    ("BR-CF1988", "Constituição", "solta", "cf"),   # sem qualificador; ver _constituicao_e_a_federal
    ("BR-CF1988", "Constituição Federal", "nome", "cf"), ("BR-CF1988", "Constituição da República", "nome", "cf"),
    ("BR-CF1988", "CF/88", "nome", "cf"), ("BR-CF1988", "CF/1988", "nome", "cf"), ("BR-CF1988", "CRFB", "sigla", "cf"),
    ("BR-CF1988", "CF", "sigla", "cf"),
    ("BR-CF1988-ADCT", "ADCT", "sigla", "cf"),
    ("PR-CE-1989", "Constituição Estadual", "nome", "ce"), ("PR-CE-1989", "Constituição do Paraná", "nome", "ce"),
    ("PR-CE-1989", "Constituição do Estado do Paraná", "nome", "ce"),
    ("CAS-LOM-1990", "Lei Orgânica do Município", "nome", "lom"), ("CAS-LOM-1990", "Lei Orgânica de Cascavel", "nome", "lom"),
    ("CAS-LOM-1990", "LOM", "sigla", "lom"),
]


@dataclass(frozen=True)
class Alias:
    norm_id: str
    texto: str
    tipo_alias: str   # nome | sigla | solta
    fonte: str        # "senado" | "autor"
    tipo_norma: str


def _tipo_de_id(norm_id: str) -> str:
    return {"DL": "dl", "LC": "lc", "LEI": "lei"}.get(norm_id.split("-")[1], "outra") if norm_id.startswith("BR-") else "outra"


def load_aliases(path: str | Path | None = None) -> list[Alias]:
    """Apelidos oficiais (Senado) + extras do autor. Sem o arquivo, só os extras."""
    out: list[Alias] = [Alias(n, t, k, "autor", tp) for n, t, k, tp in EXTRAS]
    cfg = Path(__file__).resolve().parents[2] / "config"
    paths = [Path(path)] if path else [cfg / "verificacao_federal.json", cfg / "normas_citadas.json"]
    for p in paths:
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf8"))
        for nid, v in d.get("normas", {}).items():
            tp = _tipo_de_id(nid)
            for ap in v.get("apelidos_oficiais", []):
                nome = re.sub(r"\s*\(\d{4}\)\s*$", "", ap).strip()
                m_sig = re.search(r"\(([A-Z]{2,8})\)\s*$", nome)
                if m_sig:
                    out.append(Alias(nid, m_sig.group(1), "sigla", "senado", tp))
                    nome = nome[: m_sig.start()].strip()
                nome = re.sub(r"\s*\(\d{4}\)\s*$", "", nome).strip()
                if nome:
                    out.append(Alias(nid, nome, "nome", "senado", tp))
                    # "Lei Maria da Penha" -> também "Maria da Penha" (3+ palavras, para não pegar termos genéricos)
                    m = re.match(r"Lei\s+(?:d[aeo]s?\s+)?(.+)$", nome, re.I)
                    if m and len(m.group(1).split()) >= 3:
                        out.append(Alias(nid, m.group(1), "nome", "senado", tp))
    return out


# --- expressões ------------------------------------------------------------------------------

_NUM = r"(?P<num>\d{1,3}(?:\.\d{3})+|\d+)"
_MUN = r"(?:\s+d[eo]\s+(?P<mun>[A-ZÀ-Ú][\wà-ú]+(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ú][\wà-ú]+){0,3}))?(?P<uf>\s*/\s*[A-Z]{2})?"
RE_NORMA = re.compile(
    r"(?P<tipo>Lei\s+Complementar|Lei\s+Ordin[áa]ria|Lei\s+Federal|Lei\s+Estadual|Lei\s+Municipal|Lei|LC|Decreto[-\s]Lei|"
    r"DL|Decreto|Medida\s+Provis[óo]ria|MP|Emenda\s+Constitucional|EC)"
    r"(?:\s+(?P<esfp>municipal|estadual|federal)\b)?"
    r"(?:\s*\((?P<par>[^)]{2,30})\))?" + _MUN +
    r"(?:\s*,?\s*(?P<marca>n[ºo°]\.?|n\.\s?[ºo°]|n[úu]mero)\s*|\s+)" + _NUM +
    r"(?:\s*/\s*(?P<ano>\d{4})|\s*,?\s+de\s+(?:\d{1,2}\s*[º°o]?\s+de\s+(?:" + "|".join(MESES) + r")\s+de\s+)?(?P<ano2>\d{4}))?",
    re.I,
)
# Municípios com normas no acervo. Sem "Municipal", "Município de" ou "/UF", só eles valem como cidade:
# "Lei de Licitações" e "Lei de Drogas" são nomes de lei, não municípios.
MUNICIPIOS = ("Cascavel",)
# cidade escrita depois do número: "Lei 8.050/2026 de Cascavel", "... (Cascavel/PR)", "... de Curitiba/PR"
RE_MUN_DEPOIS = re.compile(
    r"\s*,?\s*(?:\(\s*(?P<par>[^()/]{3,30}?)\s*(?:/\s*[A-Za-z]{2}\s*)?\)"
    r"|(?i:d[oe])\s+(?P<marca>(?i:munic[íi]pio\s+de)\s+)?"
    r"(?P<mun>[A-Za-zÀ-ú]+(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ú][\wà-ú]+){0,3})(?P<uf>\s*/\s*[A-Za-z]{2}\b)?)"
)
RE_SUMULA = re.compile(
    r"(?P<tipo>S[úu]mulas?\s+Vinculantes?|S[úu]mulas?|SV|S[úu]m\.)\s*(?:n[ºo°]\.?\s*)?(?P<n1>\d{1,4})"
    r"(?P<resto>(?:\s*(?:,|e|ou)\s*(?:n[ºo°]\.?\s*)?\d{1,4})*)(?:\s*(?:d[oa]|/)\s*(?P<org>STF|STJ|TST|TSE))?",
    re.I,
)
RE_ARTIGO = re.compile(r"\b(?P<kw>arts?\.?|artigos?)\s*(?P<n>\d{1,4}(?:\.\d{3})*)\s*(?:[º°o]\b|\.?º)?(?:\s*-\s*(?P<suf>[A-Z])\b|(?<=\d)(?P<suf2>(?-i:[A-Z]))\b)?", re.I)
RE_PARAG = re.compile(r"(?:§\s*(?P<p>\d+)\s*[º°o]?|par[áa]grafo\s+(?P<u>[úu]nico)|par[áa]grafo\s+(?P<p2>\d+))", re.I)
RE_INCISO = re.compile(r"inciso\s+(?P<r>[IVXLC]{1,6})\b", re.I)
RE_ALINEA = re.compile(r"al[íi]nea\s+[\"“'‘]?(?P<a>[a-z])\b", re.I)

_TIPOS = {"lei": ("lei", None), "lei ordinaria": ("lei", None), "lei federal": ("lei", "federal"),
          "lei estadual": ("lei", "estadual"), "lei municipal": ("lei", "municipal"),
          "lei complementar": ("lc", None), "lc": ("lc", None), "decreto-lei": ("dl", "federal"),
          "decreto lei": ("dl", "federal"), "dl": ("dl", "federal"), "decreto": ("decreto", None),
          "medida provisoria": ("mp", "federal"), "mp": ("mp", "federal"),
          "emenda constitucional": ("ec", None), "ec": ("ec", None)}


def _digits(n: str) -> str:
    return n.replace(".", "")


def _esfera_par(par: str | None) -> str | None:
    if not par:
        return None
    f = fold(par)
    if f.startswith("pr") or "parana" in f:
        return "estadual"
    return None


def _cidade(nome: str) -> str | None:
    n = fold(nome)
    return next((c for c in MUNICIPIOS if n == fold(c) or n.startswith(fold(c) + " ")), None)


def _municipio(nome: str | None, explicito: bool) -> str | None:
    """Cidade conhecida do acervo ou, quando o texto diz que é cidade, o nome escrito."""
    if not nome:
        return None
    limpo = re.sub(r"(?i)^munic[íi]pio\s+d[eo]\s+", "", nome.strip())
    return _cidade(limpo) or (limpo if explicito or limpo != nome.strip() else None)


def parse_normas(text: str) -> list[NormRef]:
    out: list[NormRef] = []
    for m in RE_NORMA.finditer(text):
        tkey = fold(re.sub(r"\s+", " ", m.group("tipo")).strip())
        tipo, esf = _TIPOS.get(tkey, ("outra", None))
        par = m.group("par")
        if esf is None and m.group("esfp"):
            esf = m.group("esfp").lower()
        mun = _municipio(m.group("mun"), bool(m.group("uf")) or esf == "municipal")
        if mun and esf is None:
            esf = "municipal"
        if par and esf is None:
            esf = _esfera_par(par) or ("municipal" if re.search(r"/\s*PR", par) else None)
        digits = _digits(m.group("num"))
        ano = m.group("ano") or m.group("ano2")
        # "Lei 5 anos" não é lei: sem "nº", sem ano e com menos de 3 dígitos, ignora
        if not m.group("marca") and not ano and len(digits) < 3:
            continue
        if tipo in ("lei", "lc") and tkey in ("mp", "ec", "dl", "lc") and len(m.group("tipo")) <= 2 and not m.group("marca") and not ano and len(digits) < 3:
            continue
        fim = m.end()
        depois = RE_MUN_DEPOIS.match(text, fim) if not mun and esf in (None, "municipal") else None
        if depois:
            if depois.group("par"):
                mun = _cidade(depois.group("par"))
            else:
                mun = _municipio(depois.group("mun"), bool(depois.group("marca") or depois.group("uf")))
            if mun:
                esf, fim = "municipal", depois.end()
        out.append(NormRef(tipo=tipo, numero=digits, ano=int(ano) if ano else None, esfera=esf, municipio=mun,
                           bruto=text[m.start():fim].strip(), span=(m.start(), fim)))
    return out


def _constituicao_e_a_federal(text: str, f: str, m: re.Match) -> bool:
    """"Constituição" sozinha é a federal de 1988; com outro qualificador, ou no sentido de "formação", não é."""
    depois = f[m.end():]
    if re.match(r"\s+(?:de\s+(?:19)?88(?!\d)|do\s+brasil\b|brasileira\b|cidada\b)", depois):
        return True
    if re.match(r"\s+(?:d[aeo]s?\b|em\b|estadual|municipal|paranaense|paulista|gaucha|mineira|catarinense|portuguesa|americana|"
                r"argentina|francesa|alema|espanhola|italiana|anterior|antiga|revogada|outorgada|definitiv)", depois):
        return False
    if text[m.start()].isupper():
        return True
    # em minúscula também é o substantivo comum ("prazo de constituição"): só com artigo antes ou verbo depois
    return bool(re.search(r"\b(?:d?a|na|pela)\s+$", f[: m.start()]) and re.match(r"\s*(?:[?.!,;:)]|sobre\b|$)", depois)
                or re.match(r"\s+(?:diz|garante|fala|preve|assegura|determina|estabelece|permite|proibe)\b", depois))


def parse_aliases(text: str, aliases: list[Alias]) -> list[NormRef]:
    out: list[NormRef] = []
    f = fold(text)
    for a in sorted(aliases, key=lambda x: -len(x.texto)):
        if a.tipo_alias == "sigla":
            pat = re.compile(rf"(?<![\wÀ-ÿ]){re.escape(a.texto)}(?![\wÀ-ÿ])")   # sigla: caixa alta exata
            hay = text
        else:
            pat = re.compile(rf"(?<![\wÀ-ÿ]){re.escape(fold(a.texto))}(?![\wÀ-ÿ])")
            hay = f
        for m in pat.finditer(hay):
            if a.tipo_alias == "solta" and not _constituicao_e_a_federal(text, f, m):
                continue
            mesmo = [o for o in out if o.span == m.span()]
            if mesmo and all(o.norm_id != a.norm_id for o in mesmo):
                # o mesmo nome vale para mais de uma norma (ex.: "Lei de Licitações e Contratos"): não escolhe uma
                out[:] = [replace(o, origem="apelido_ambiguo") if o in mesmo else o for o in out]
                out.append(NormRef(tipo=a.tipo_norma, numero=None, norm_id=a.norm_id, apelido=text[m.start():m.end()],
                                   origem="apelido_ambiguo", bruto=text[m.start():m.end()], span=m.span()))
                continue
            if any(o.span[0] <= m.start() < o.span[1] or m.start() <= o.span[0] < m.end() for o in out):
                continue   # já coberto por um apelido mais longo
            out.append(NormRef(tipo=a.tipo_norma, numero=None, norm_id=a.norm_id, apelido=text[m.start():m.end()],
                               origem="sigla" if a.tipo_alias == "sigla" else "apelido", bruto=text[m.start():m.end()],
                               span=m.span()))
    return out


def parse_sumulas(text: str) -> list[SumRef]:
    out: list[SumRef] = []
    for m in RE_SUMULA.finditer(text):
        t = fold(m.group("tipo"))
        vinc = t.startswith("sv") or "vinculante" in t
        orgao = m.group("org").upper() if m.group("org") else ("STF" if vinc else None)
        nums = [int(m.group("n1"))] + [int(x) for x in re.findall(r"\d{1,4}", m.group("resto") or "")]
        for n in nums:
            out.append(SumRef(numero=n, vinculante=vinc, orgao=orgao, bruto=m.group(0).strip(), span=m.span()))
    return out


def parse_artigos(text: str) -> list[ArtRef]:
    out: list[ArtRef] = []
    for m in RE_ARTIGO.finditer(text):
        sf = m.group("suf") or m.group("suf2")
        art = _digits(m.group("n")) + (f"-{sf.upper()}" if sf else "")
        tail = text[m.end(): m.end() + 70]
        # corta no próximo artigo/norma para não pegar o § de outro dispositivo
        cut = re.search(r"\b(?:arts?\.?|artigos?)\s*\d", tail, re.I)
        if cut:
            tail = tail[: cut.start()]
        mp = RE_PARAG.search(tail)
        par = None
        if mp:
            par = "unico" if mp.group("u") else (mp.group("p") or mp.group("p2"))
        mi = RE_INCISO.search(tail)
        ma = RE_ALINEA.search(tail)
        # detalhe ANTES do artigo: "parágrafo único do art. 5º", "inciso III do art. 7º", "alínea b do inciso II do art. 9º"
        head = text[max(0, m.start() - 60): m.start()]
        mh = re.search(r"((?:al[íi]nea\s+\S+\s+d[oa]\s+)?(?:inciso\s+[IVXLC]+\s+d[oa]\s+)?(?:(?:§\s*\d+\s*[º°o]?|par[áa]grafo\s+(?:[úu]nico|\d+))\s+d[oa]\s+)?)$", head, re.I)
        if mh and mh.group(1).strip():
            hd = mh.group(1)
            if par is None:
                mp2 = RE_PARAG.search(hd)
                if mp2:
                    par = "unico" if mp2.group("u") else (mp2.group("p") or mp2.group("p2"))
            if mi is None:
                mi = RE_INCISO.search(hd)
            if ma is None:
                ma = RE_ALINEA.search(hd)
        out.append(ArtRef(artigo=art, paragrafo=par, inciso=roman_to_int(mi.group("r")) if mi else None,
                          alinea=ma.group("a").lower() if ma else None, bruto=m.group(0).strip(), span=m.span()))
        # "arts. 5º e 6º": artigos seguintes na mesma lista
        for mm in re.finditer(r"^\s*(?:,|e)\s*(\d{1,4}(?:\.\d{3})*)\s*[º°o]?", text[m.end():]):
            out.append(ArtRef(artigo=_digits(mm.group(1)), bruto=m.group(0).strip(), span=m.span()))
    return out


_DETALHE = re.compile(r"§\s*\d+\s*[º°o]?|par[áa]grafo\s+(?:[úu]nico|\d+)|incisos?\s+[IVXLC]+|al[íi]neas?\s+\S+|\bcaput\b|\be\b|[\d]+\s*[º°o]?|[,;]", re.I)
_LIGACAO = re.compile(r"\s*(?:d[aeo]s?|n[ao]s?)?\s*(?:presente\s+|referid[ao]\s+)?", re.I)


def _ligar(art: ArtRef, normas: list[NormRef], text: str) -> NormRef | None:
    """Liga o artigo à PRIMEIRA norma que vem depois, se só houver detalhes (§, inciso) e 'da/do' no meio."""
    for n in sorted(normas, key=lambda x: x.span[0]):
        if n.span[0] >= art.span[1]:
            gap = text[art.span[1]: n.span[0]]
            resto = _DETALHE.sub(" ", gap)
            if len(gap) <= 70 and _LIGACAO.fullmatch(resto.strip().join([" ", " "]) if resto.strip() else " "):
                return n
            break
    # norma logo ANTES do artigo ("CF art. 5º", "Lei 11.340, art. 7º"): só se for colada (vírgula/espaço)
    ante = [n for n in normas if n.span[1] <= art.span[0] and re.fullmatch(r"[\s,;:]{0,3}", text[n.span[1]: art.span[0]])]
    return max(ante, key=lambda x: x.span[1]) if ante else None


def parse(text: str, aliases: list[Alias] | None = None) -> Parsed:
    normas = parse_normas(text)
    if aliases:
        # um apelido dentro de "Lei Maria da Penha" não deve duplicar a lei numerada
        ap = [a for a in parse_aliases(text, aliases)
              if not any(n.span[0] <= a.span[0] < n.span[1] for n in normas)]
        normas = sorted(normas + ap, key=lambda n: n.span[0])
    arts = []
    for a in parse_artigos(text):
        arts.append(ArtRef(a.artigo, a.paragrafo, a.inciso, a.alinea, _ligar(a, normas, text), a.bruto, a.span))
    return Parsed(normas=normas, sumulas=parse_sumulas(text), artigos=arts)
