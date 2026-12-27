"""Auditoria de ruído (OCR/conversão) e fila de revisão — Fase 5, tarefa 5.6.

O acervo federal novo é texto digital do normas.leg.br: quase não há OCR.
Os detectores abaixo procuram o ruído que de fato pode existir nesse tipo
de fonte (marcador de conversão, letra no lugar de dígito, artigo que o
segmentador não reconhece) e também o que o acervo original municipal/
estadual, feito com OCR de verdade, tende a ter (caractere de substituição,
mojibake, controle). Detector que não acha nada reporta zero — ruído não
se inventa.

Regras (plano, seção 10):
- nada aqui corrige texto oficial; correção é item de revisão humana com
  trilha (original, fonte/motor, data, revisor) e só entra aprovada;
- discordância entre texto armazenado e fonte vira sinal de revisão,
  nunca troca automática;
- a fila ordena por ruído, frequência em busca, importância da norma e
  presença de números/prazos/valores (onde erro é mais perigoso).
"""
from __future__ import annotations

import hashlib
import re

# nome -> (padrão, peso, descrição). Peso é severidade a priori, não ajustado
# em conjunto de teste: crítico impede citar o dispositivo; alto quebra a
# segmentação; médio pode trocar um número; baixo é cosmético.
DETECTORES: dict[str, tuple[re.Pattern, int, str]] = {
    "marcador_conversao": (re.compile(r"@@@|###[A-Z]"), 10,
                           "marcador do documento-fonte vazado no texto"),
    "caractere_substituicao": (re.compile(r"�"), 10,
                               "U+FFFD: byte que não decodificou"),
    "mojibake": (re.compile(r"Ã[\x80-\xbf]|â€"), 8,
                 "UTF-8 lido como latin-1/cp1252"),
    "controle": (re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]"), 8,
                 "caractere de controle no texto"),
    "artigo_letra_no_numero": (re.compile(r"\bArt\.?\s*[lIO]\d"), 10,
                               "'Art. l97': letra no lugar do dígito, artigo some da citação"),
    "digito_letra_misturado": (re.compile(r"\b\d+[lIO]\d*\b|\b[lIO]\d{2,}\b"), 6,
                               "número com letra misturada (ex.: ano 'l995')"),
    "artigo_espaco_ponto": (re.compile(r"\bArt\s+\."), 7,
                            "'Art . 1º': o segmentador não reconhece o artigo"),
    "aspas_duplicadas": (re.compile(r"[‘’]{2}|[“”]{2}"), 3,
                         "aspas curvas duplicadas, típico de OCR/conversão antiga"),
    "hifen_quebra_linha": (re.compile(r"\w-\n\w"), 2,
                           "palavra partida por hífen no fim da linha"),
    "espaco_antes_pontuacao": (re.compile(r"\s+[.,;:](?=\s|$)"), 1,
                               "espaço antes de pontuação (comum em tabela; cosmético)"),
}

# Número suspeito perto de prazo/valor: o erro que muda o direito. O token
# precisa misturar dígito e letra (ou ser ano com 'l'): 'o salário' não é
# número suspeito, 'l995' e '1O dias' são.
_RE_NUMERO_CONTEXTO = re.compile(
    r"(?:R\$\s*)?(?:\d[\dlIO.,]*[lIO][\dlIO.,]*|[lIO]\d{2,}[\dlIO.,]*)"
    r"(?:\s*(?:%|dias?|meses|anos?|horas?|salários?|vezes)\b)?",
    re.IGNORECASE,
)
_RE_PRAZO_VALOR = re.compile(
    r"\b\d[\d.,]*\s*(?:%|dias?|meses|anos?|horas?)\b|R\$\s*\d[\d.,]*", re.IGNORECASE)


def detectar(texto: str) -> list[dict]:
    """Achados de ruído num texto: [{detector, peso, ocorrencias, exemplos}]."""
    achados = []
    for nome, (padrao, peso, _desc) in DETECTORES.items():
        ms = list(padrao.finditer(texto))
        if ms:
            achados.append({
                "detector": nome, "peso": peso, "ocorrencias": len(ms),
                "exemplos": [texto[max(0, m.start() - 30):m.end() + 30].replace("\n", " ")
                             for m in ms[:2]],
            })
    return achados


def numeros_suspeitos(texto: str) -> list[str]:
    """Prazo/valor/percentual contendo letra onde devia haver dígito."""
    return [m.group(0) for m in _RE_NUMERO_CONTEXTO.finditer(texto)
            if re.search(r"[lIO]", m.group(0))]


def contar_prazos_valores(texto: str) -> int:
    return len(_RE_PRAZO_VALOR.findall(texto))


def pontuar(*, achados: list[dict], sem_artigos: bool, chars: int,
            aparicoes_busca: int, esperada_em_avaliacao: int, nivel: int,
            prazos_valores: int, numeros_suspeitos_qtd: int) -> dict:
    """Prioridade da fila, com a conta aberta (cada parcela registrada).

    ruido: soma peso × min(ocorrências, 20) por detector (teto p/ uma
    unidade gigante não dominar só por repetição) + 50 se a norma não tem
    nenhum artigo reconhecido + 5 se a unidade passa de 20 mil caracteres
    (citação longa demais p/ ser útil). busca: 3 por aparição no top-10
    das perguntas de avaliação. importancia: nível da norma (1=CF … 4=lei)
    invertido ×5 + 10 por pergunta em que a unidade é a esperada.
    numeros: 2 por número suspeito + min(prazos/valores, 20)/4.
    """
    parcelas = {
        "ruido": sum(a["peso"] * min(a["ocorrencias"], 20) for a in achados)
                 + (50 if sem_artigos else 0) + (5 if chars > 20_000 else 0),
        "busca": 3 * aparicoes_busca,
        "importancia": (5 - nivel) * 5 + 10 * esperada_em_avaliacao,
        "numeros": 2 * numeros_suspeitos_qtd + min(prazos_valores, 20) / 4,
    }
    return {"total": round(sum(parcelas.values()), 2),
            "parcelas": {k: round(v, 2) for k, v in parcelas.items()}}


def cer(referencia: str, hipotese: str) -> dict:
    """Erro por caractere (Levenshtein / len(referência)), espaços colapsados."""
    ref = re.sub(r"\s+", " ", referencia).strip()
    hip = re.sub(r"\s+", " ", hipotese).strip()
    if not ref:
        raise ValueError("referência vazia")
    anterior = list(range(len(hip) + 1))
    for i, cr in enumerate(ref, 1):
        atual = [i]
        for j, ch in enumerate(hip, 1):
            atual.append(min(anterior[j] + 1, atual[j - 1] + 1,
                             anterior[j - 1] + (cr != ch)))
        anterior = atual
    dist = anterior[-1]
    return {"distancia": dist, "chars_referencia": len(ref),
            "chars_hipotese": len(hip), "cer": round(dist / len(ref), 4)}


def hash_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf8")).hexdigest()


def registrar_correcao(item: dict, *, texto_corrigido: str, fonte: str,
                       motor: str, data: str, revisor: str,
                       aprovado: bool) -> dict:
    """Fecha um item da fila com trilha completa; sem trilha, recusa.

    Não altera banco nem arquivo: devolve o item atualizado para quem for
    aplicar a correção registrar de onde ela veio. Correção sem revisor ou
    sem aprovação explícita não existe — discordância é sinal de revisão,
    nunca troca automática de texto oficial.
    """
    if not aprovado:
        raise ValueError("correção sem aprovação do item de revisão")
    if not (fonte and motor and data and revisor):
        raise ValueError("trilha incompleta: fonte, motor, data e revisor são obrigatórios")
    if not texto_corrigido.strip():
        raise ValueError("texto corrigido vazio")
    return {**item, "estado": "corrigido", "trilha": {
        "hash_original": item.get("hash_texto"),
        "hash_corrigido": hash_texto(texto_corrigido),
        "fonte": fonte, "motor": motor, "data": data, "revisor": revisor,
    }}
