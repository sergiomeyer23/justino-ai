"""Fase 5.4: remissões internas entre dispositivos da mesma norma.

Resolve, de forma determinística e sem chute:
- "artigo anterior" / "artigo seguinte" -> artigo vizinho na ordem do acervo;
- "parágrafo/inciso/alínea anterior", "§ N", "deste/neste artigo", "caput"
  -> a própria unidade (a âncora é interna ao artigo);
- "art. N" / "artigo N" / "arts. N e M" / "arts. N a M" sem qualificador de
  outra norma, ou qualificado com a própria norma ("desta Lei", número ou
  nome que bate com a norma da unidade) -> unidade do artigo N na mesma norma.

Não resolve (marca `resolvida=False` com motivo, nunca chuta):
- remissão a outra norma ("art. 5º da Constituição", "art. 10 da Lei nº X"
  com X diferente da norma da unidade) — motivo `outra_norma`;
- artigo destino ausente no acervo — `destino_ausente`;
- artigo destino duplicado na norma (ids com `#2`) — `destino_ambiguo`;
- anterior/seguinte sem vizinho — `sem_vizinho`.

A menção inicial do próprio artigo ("Art. 1º ..." no começo do texto) não é
remissão. Anotações de alteração entre parênteses ("redação dada pela Lei
nº ...") não geram remissão por si; "vide art. N" gera.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class Remissao:
    unit_id: str
    tipo: str            # anterior|seguinte|interna|expressa
    mencao: str          # texto da menção como aparece
    destino_unit_id: str | None
    resolvida: bool
    motivo: str = ""     # vazio quando resolvida


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


# apelidos frequentes de normas citadas por nome -> trecho do título da norma dona
_APELIDOS = {
    "constituicao federal": "constituição", "constituicao": "constituição",
    "codigo civil": "código civil", "codigo penal": "código penal",
    "codigo de processo civil": "processo civil",
    "codigo de processo penal": "processo penal",
    "codigo de defesa do consumidor": "defesa do consumidor",
    "codigo de transito brasileiro": "trânsito", "codigo tributario nacional": "tributário",
    "consolidacao das leis do trabalho": "trabalho", "clt": "trabalho",
    "estatuto da crianca e do adolescente": "criança", "eca": "criança",
    "codigo eleitoral": "eleitoral", "codigo florestal": "florestal",
}

_RE_ANTERIOR = re.compile(r"\b(artigo|parágrafo|paragrafo|inciso|alínea|alinea)\s+anterior\b", re.I)
_RE_SEGUINTE = re.compile(r"\b(artigo|parágrafo|paragrafo)\s+seguinte\b", re.I)
_RE_INTERNA = re.compile(
    r"\b(?:deste|neste|do presente|no presente)\s+(?:artigo|parágrafo|paragrafo|inciso)\b"
    r"|\bcaput\b|\bparágrafo\s+único\b|\b§\s*\d+\s*[º°]?(?!\s*(?:do|da|de)\s+art)", re.I)
_RE_ARTS = re.compile(
    r"\barts?\.\s*(\d+(?:\.\d{3})*)\s*[º°]?(?:\s*-\s*([A-Z]))?"
    r"(?:\s*(?:,|e|a|ao|à)\s*(?:arts?\.\s*)?(\d+(?:\.\d{3})*)\s*[º°]?(?:\s*-\s*([A-Z]))?)?"
    r"|\bartigos?\s+(\d+(?:\.\d{3})*)\s*[º°]?(?:\s*-\s*([A-Z]))?"
    r"(?:\s*(?:,|e|a|ao|à)\s*(?:artigos?\s*)?(\d+(?:\.\d{3})*)\s*[º°]?(?:\s*-\s*([A-Z]))?)?", re.I)
_RE_QUALIFICADOR = re.compile(
    r"^\s*(?:,?\s*(?:§|parágrafo|inciso|alínea|caput)[^,.;:)]{0,30})?\s*"
    r"(?:desta|deste|dessa|desse|da presente|do presente|desta mesma)\s+(?:lei|norma|código|constituicao|constituição|consolidação|estatuto)\b"
    r"|^\s*(?:,?\s*(?:§|parágrafo|inciso|alínea|caput)[^,.;:)]{0,30})?\s*"
    r"(?:da|do|de)\s+(Lei(?:\s+Complementar)?|Decreto-Lei|Decreto|Medida Provisória|Emenda Constitucional)"
    r"\s+n[º°o.]*\s*([\d.]+)"
    r"|^\s*(?:,?\s*(?:§|parágrafo|inciso|alínea|caput)[^,.;:)]{0,30})?\s*"
    r"(?:da|do|de)\s+([A-ZÀ-Ú][A-Za-zÀ-ÿ]+(?:\s+(?:de|da|do|das|dos|e)\s+[A-Za-zÀ-ÿ]+|\s+[A-ZÀ-Ú][A-Za-zÀ-ÿ]+){0,4})",
    re.I)


def _num(s: str, letra: str | None) -> str:
    return s.replace(".", "") + (letra or "")


def resolver_remissoes(units, normas_por_id: dict) -> list[Remissao]:
    """units: objetos com unit_id/norm_id/kind/text (segment.Unit), na ordem do acervo.
    normas_por_id: norm_id -> objeto com titulo/numero (segment.Norm)."""
    por_norma: dict[str, list] = {}
    for u in units:
        por_norma.setdefault(u.norm_id, []).append(u)
    # índice artigo -> unidades (p/ detectar duplicado)
    artigos: dict[tuple[str, str], list[str]] = {}
    for u in units:
        m = re.search(r":art\.(\d+[A-Z]?)(?:#\d+)?$", u.unit_id)
        if m:
            artigos.setdefault((u.norm_id, m.group(1)), []).append(u.unit_id)

    out: list[Remissao] = []
    for u in units:
        if u.kind != "artigo":
            continue
        texto = u.text
        norma = normas_por_id.get(u.norm_id)
        vizinhos = [x for x in por_norma[u.norm_id] if x.kind == "artigo"]
        pos = next((i for i, x in enumerate(vizinhos) if x.unit_id == u.unit_id), None)
        consumidos: list[tuple[int, int]] = []

        def livre(ini: int, fim: int) -> bool:
            return all(fim <= a or ini >= b for a, b in consumidos)

        for m in _RE_ANTERIOR.finditer(texto):
            consumidos.append(m.span())
            if m.group(1).lower().startswith("artigo"):
                destino = vizinhos[pos - 1].unit_id if pos else None
                out.append(Remissao(u.unit_id, "anterior", m.group(0), destino,
                                    destino is not None, "" if destino else "sem_vizinho"))
            else:
                out.append(Remissao(u.unit_id, "anterior", m.group(0), u.unit_id, True))
        for m in _RE_SEGUINTE.finditer(texto):
            if not livre(*m.span()):
                continue
            consumidos.append(m.span())
            if m.group(1).lower().startswith("artigo"):
                destino = vizinhos[pos + 1].unit_id if pos is not None and pos + 1 < len(vizinhos) else None
                out.append(Remissao(u.unit_id, "seguinte", m.group(0), destino,
                                    destino is not None, "" if destino else "sem_vizinho"))
            else:
                out.append(Remissao(u.unit_id, "seguinte", m.group(0), u.unit_id, True))
        for m in _RE_ARTS.finditer(texto):
            if not livre(*m.span()) or m.start() == 0:
                continue  # menção inicial é o próprio artigo, não remissão
            consumidos.append(m.span())
            g = m.groups()
            primeiro = _num(g[0] or g[4], g[1] or g[5])
            segundo = _num(g[2] or g[6], g[3] or g[7]) if (g[2] or g[6]) else None
            # qualificador logo depois: outra norma ou a própria?
            resto = texto[m.end():m.end() + 90]
            outra = False
            qm = _RE_QUALIFICADOR.match(resto)
            if qm:
                if qm.group(2):  # Lei/Decreto nº X
                    numero_citado = qm.group(2).replace(".", "")
                    numero_proprio = re.sub(r"\D", "", getattr(norma, "numero", "") or "")
                    outra = numero_citado != numero_proprio
                elif qm.group(3):  # nome (Constituição, Código Civil...)
                    nome = _sem_acento(qm.group(3).strip())
                    titulo = _sem_acento(getattr(norma, "titulo", "") or "")
                    chave = next((v for k, v in _APELIDOS.items() if nome.startswith(k)), None)
                    if chave is not None:
                        outra = _sem_acento(chave) not in titulo
                    elif nome not in ("lei", "norma") and nome.split()[0] not in titulo:
                        outra = True
            # lista ou faixa: "arts. 10 e 12" / "arts. 10 a 12"
            alvos = [primeiro]
            if segundo:
                separador = texto[m.start():m.end()]
                if re.search(r"\d\s+a\s+(?:arts?\.\s*)?\d", separador) and \
                        primeiro.isdigit() and segundo.isdigit() and 0 < int(segundo) - int(primeiro) <= 50:
                    alvos = [str(n) for n in range(int(primeiro), int(segundo) + 1)]
                else:
                    alvos.append(segundo)
            for alvo in alvos:
                if outra:
                    out.append(Remissao(u.unit_id, "expressa", m.group(0), None, False, "outra_norma"))
                    continue
                destinos = artigos.get((u.norm_id, alvo), [])
                if len(destinos) == 1:
                    out.append(Remissao(u.unit_id, "expressa", m.group(0), destinos[0], True))
                elif len(destinos) > 1:
                    out.append(Remissao(u.unit_id, "expressa", m.group(0), None, False, "destino_ambiguo"))
                else:
                    out.append(Remissao(u.unit_id, "expressa", m.group(0), None, False, "destino_ausente"))
        for m in _RE_INTERNA.finditer(texto):
            if not livre(*m.span()):
                continue
            consumidos.append(m.span())
            out.append(Remissao(u.unit_id, "interna", m.group(0), u.unit_id, True))
    return out


def contexto_busca(unit, remissoes_da_unidade: list[Remissao], unidades_por_id: dict,
                   normas_por_id: dict) -> str:
    """Cópia indexável de contexto (Fase 5.4): trilha + destino das remissões
    resolvidas (rótulo, trilha e início do texto do destino). Nunca exibida;
    o texto oficial continua sendo units.text/chunks.text."""
    partes = [unit.heading or ""]
    vistos = set()
    for r in remissoes_da_unidade:
        if not r.resolvida or not r.destino_unit_id or r.destino_unit_id == unit.unit_id:
            continue
        if r.destino_unit_id in vistos:
            continue
        vistos.add(r.destino_unit_id)
        d = unidades_por_id.get(r.destino_unit_id)
        if d is None:
            continue
        norma = normas_por_id.get(d.norm_id)
        partes.append(f"{getattr(norma, 'titulo', '')} {d.label} {d.heading} {d.text[:300]}")
    return " ".join(p for p in partes if p).strip()
