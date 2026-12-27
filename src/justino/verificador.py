"""Verificador de afirmações por frase (Fase 5, tarefa 5.7) — EXPERIMENTAL, atrás de flag desligada.

Só trechos continua o padrão. Quando ligado (JUSTINO_VERIFICADOR=1), cada frase da
resposta escrita precisa apontar para uma evidência recuperada e passar em checagens
determinísticas contra o trecho CITADO (não contra o conjunto todo):

  1. citação presente e existente entre as recuperadas;
  2. números com unidade, datas e valores existem no trecho citado ou na pergunta
     (inclui número por extenso e o caso real "dias úteis" que a evidência não diz);
  3. mesmo número+unidade repetido na frase sem repetir no trecho (multa duplicada);
  4. verbo modal compatível: proibição/obrigação/permissão/direito da frase não pode
     contradizer nem inventar força que o trecho não tem;
  5. sustentação lexical: fração mínima das palavras de conteúdo da frase aparece no
     trecho citado (com expansão pelo léxico de sinônimos da 5.2) ou na pergunta.

Frase que falha é removida; se sobrar pouco, o agente cai para só trechos.
Não há modelo de sustentação: nenhum leve com licença comercial verificada foi
confirmado neste ambiente para português jurídico; o determinístico é o que existe
e a medição em docs/phase5-5.7-verificador.md mostra onde ele erra.
Nada aqui é validação jurídica.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .agent import MIN_ANCORAGEM, Evidence, _FUNC, _n, _stems

FLAG_ENV = "JUSTINO_VERIFICADOR"
MIN_FRASES_RESTANTES = 1

_EXTENSO = {"um": "1", "dois": "2", "três": "3", "tres": "3", "quatro": "4", "cinco": "5", "seis": "6",
            "sete": "7", "oito": "8", "nove": "9", "dez": "10", "quinze": "15", "vinte": "20",
            "trinta": "30", "quarenta": "40", "sessenta": "60", "noventa": "90", "cem": "100"}
_RE_NUM_UNIDADE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(dias?|meses|mês|anos?|%|por\s+cento|horas?|salários?(?:\s+mínimos?)?)")
_RE_DATA = re.compile(r"\b(\d{1,2}/\d{1,2}(?:/\d{2,4})?)\b")
_RE_VALOR = re.compile(r"r\$\s*([\d.,]+)")

# Modalidade: ordem importa (proibição antes de permissão, pois "não pode" contém "pode").
_MODAIS = [
    ("proibicao", re.compile(r"é proibid|proibid[oa]|vedad[oa]|não pode|não podem|não deve|não é permitid|impedid[oa] de|não será|não serão|é infração|constitui infração", re.I)),
    ("obrigacao", re.compile(r"\bdeve\b|\bdevem\b|\bdeverá\b|\bdeverão\b|é obrigatóri|obrigad[oa] a|é obrigad|fica obrigad|tem que|têm que|será devid|é devid", re.I)),
    ("direito", re.compile(r"tem direito|têm direito|é direito|faz jus|é a garantia|é assegurad|fica assegurad", re.I)),
    ("permissao", re.compile(r"\bpode\b|\bpodem\b|é permitid|facultad[oa]|é facultativ", re.I)),
]
_RE_NEGA_DIREITO = re.compile(r"não tem direito|não têm direito|sem direito|não faz jus", re.I)


def ligado() -> bool:
    return os.environ.get(FLAG_ENV) == "1"


def _modalidades(texto: str) -> set[str]:
    t = texto.lower()
    mods = {nome for nome, rx in _MODAIS if rx.search(t)}
    if _RE_NEGA_DIREITO.search(t):
        mods.discard("direito")
        mods.add("nega_direito")
    if "proibicao" in mods:
        mods.discard("permissao")
    return mods


def _fonte_numeros(texto: str) -> str:
    t = texto.lower()
    for palavra, digito in _EXTENSO.items():
        t = re.sub(rf"\b{palavra}\b", digito, t)
    return t


_sinonimos_cache: list[tuple[str, set[str]]] | None = None


def _sinonimos() -> list[tuple[str, set[str]]]:
    """(frase leiga normalizada, stems dos termos legais) do léxico revisável da 5.2."""
    global _sinonimos_cache
    if _sinonimos_cache is None:
        _sinonimos_cache = []
        caminho = Path(__file__).resolve().parents[2] / "config" / "sinonimos.json"
        try:
            dados = json.loads(caminho.read_text(encoding="utf8"))
            for entrada in dados.get("entradas", []):
                termos = _stems(" ".join(entrada.get("termos", [])))
                for leigo in entrada.get("leigo", []):
                    _sinonimos_cache.append((" ".join(_n(leigo).split()), termos))
        except (OSError, ValueError):
            pass
    return _sinonimos_cache


def dividir_frases(resposta: str) -> list[str]:
    """Frases com suas citações [E#] grudadas; citação depois do ponto pertence à frase anterior."""
    partes = re.findall(r"[^.!?;\n]+(?:[.!?;]+)?(?:\s*\[E\d+\])*\s*", resposta.strip())
    return [p.strip() for p in partes if p.strip()]


def verificar_frase(frase: str, evs: list[Evidence], pergunta: str = "") -> dict:
    por_id = {e.eid: e for e in evs}
    citados = re.findall(r"\[(E\d+)\]", frase)
    motivos: list[str] = []
    if not citados:
        motivos.append("sem_citacao")
    invalidos = [c for c in citados if c not in por_id]
    if invalidos:
        motivos.append("citacao_inexistente:" + ",".join(sorted(set(invalidos))))
    citadas = [por_id[c] for c in dict.fromkeys(citados) if c in por_id]
    if not citadas:
        return {"frase": frase, "manter": False, "motivos": motivos, "ancoragem": 0.0}
    trecho = " ".join(e.texto + " " + e.norma + " " + e.rotulo for e in citadas)
    corpo = re.sub(r"\[E\d+\]", " ", frase)

    # Números, datas e valores precisam existir no trecho citado ou na pergunta.
    fonte = _fonte_numeros(trecho + " " + pergunta)
    vistos: dict[str, int] = {}
    for valor, unidade in _RE_NUM_UNIDADE.findall(corpo.lower()):
        chave = f"{valor} {unidade}"
        vistos[chave] = vistos.get(chave, 0) + 1
        if not re.search(rf"\b{re.escape(valor)}\b", fonte):
            motivos.append(f"numero_sem_suporte:{chave}")
    for chave, vezes in vistos.items():
        valor = chave.split()[0]
        if vezes > 1 and len(re.findall(rf"\b{re.escape(valor)}\b", fonte)) < vezes:
            motivos.append(f"numero_duplicado:{chave}")
    for palavra, unidade in re.findall(r"\b(um|dois|três|tres|quatro|cinco|seis|sete|oito|nove|dez|quinze|vinte|trinta|quarenta|sessenta|noventa|cem)\s+(dias?|meses|anos?|salários?|horas?)", corpo.lower()):
        if not re.search(rf"\b{_EXTENSO[palavra]}\b", fonte):
            motivos.append(f"numero_sem_suporte:{palavra} {unidade}")
    if re.search(r"dias?\s+úteis", corpo.lower()) and "úteis" not in trecho.lower():
        motivos.append("dias_uteis_sem_suporte")
    for data in _RE_DATA.findall(corpo):
        if data not in trecho and data not in pergunta:
            motivos.append(f"data_sem_suporte:{data}")
    for valor in _RE_VALOR.findall(corpo.lower()):
        if valor not in fonte:
            motivos.append(f"valor_sem_suporte:R${valor}")

    # Modalidade: frase não pode contradizer nem inventar força modal.
    mods_frase, mods_trecho = _modalidades(corpo), _modalidades(trecho)
    if "permissao" in mods_frase and "proibicao" in mods_trecho:
        motivos.append("modal_contradito:permissao_contra_proibicao")
    if "permissao" in mods_frase and "obrigacao" in mods_trecho and "permissao" not in mods_trecho:
        motivos.append("modal_contradito:permissao_contra_obrigacao")
    if "nega_direito" in mods_frase and "direito" in mods_trecho:
        motivos.append("modal_contradito:direito_negado_na_frase")
    if "proibicao" in mods_frase and "proibicao" not in mods_trecho:
        motivos.append("modal_sem_suporte:proibicao")
    if "obrigacao" in mods_frase and not (mods_trecho & {"obrigacao", "proibicao"}):
        motivos.append("modal_sem_suporte:obrigacao")
    if "direito" in mods_frase and "nega_direito" in mods_trecho:
        motivos.append("modal_contradito:direito_negado_no_trecho")
    if "direito" in mods_frase and not (mods_trecho & {"direito", "nega_direito"}):
        motivos.append("modal_sem_suporte:direito")

    # Negação inventada: "não/nunca/nada" na frase sem negação no trecho citado inverte o sentido.
    if re.search(r"\b(não|nunca|nada|nenhum\w*)\b", corpo.lower()) and not re.search(r"\b(não|nunca|nada|nenhum\w*)\b", trecho.lower()):
        motivos.append("negacao_sem_suporte")
    else:
        # "não é devida" contra trecho que afirma "será devida": negação mira termo afirmado.
        toks_f = [_n(t) for t in re.findall(r"[\wÀ-ÿ]+", corpo)]
        toks_t = [_n(t) for t in re.findall(r"[\wÀ-ÿ]+", trecho)]
        for i, tok in enumerate(toks_f):
            if tok in ("nao", "nunca", "sem") and i + 1 < len(toks_f):
                alvo = next((t for t in toks_f[i + 1:i + 4] if t not in ("e", "fica", "foi", "sera", "tem", "temos")), None)
                if alvo and len(alvo) > 3:
                    ocorr = [j for j, t in enumerate(toks_t) if t[:5] == alvo[:5]]
                    if ocorr and not any(any(x in ("nao", "nunca", "sem") for x in toks_t[max(0, j - 3):j]) for j in ocorr):
                        motivos.append("negacao_contra_trecho")
                        break

    # Sustentação lexical no trecho citado (sinônimo leigo conta se o termo legal está lá).
    palavras = {_n(t)[:5] for t in re.findall(r"[\wÀ-ÿ]+", corpo) if len(t) > 3 and _n(t) not in _FUNC}
    apoio = _stems(trecho) | _stems(pergunta)
    frase_norm = " ".join(_n(corpo).split())
    for leigo, termos in _sinonimos():
        if leigo and leigo in frase_norm and termos & apoio:
            apoio |= {p[:5] for p in leigo.split() if len(p) > 3}
    ancoragem = len(palavras & apoio) / len(palavras) if palavras else 1.0
    if palavras and ancoragem < MIN_ANCORAGEM:
        motivos.append(f"sustentacao_lexical_baixa:{ancoragem:.2f}")
    return {"frase": frase, "manter": not motivos, "motivos": motivos, "ancoragem": round(ancoragem, 2)}


def verificar_resposta(resposta: str, evs: list[Evidence], pergunta: str = "") -> dict:
    """Remove frases sem sustentação; sobrando pouco, sinaliza cair para só trechos."""
    if "NÃO HÁ EVIDÊNCIA SUFICIENTE" in resposta.upper():
        return {"texto": resposta.strip(), "frases": [], "removidas": 0, "cai_para_so_trechos": False}
    resultados = [verificar_frase(f, evs, pergunta) for f in dividir_frases(resposta)]
    mantidas = [r["frase"] for r in resultados if r["manter"]]
    return {"texto": " ".join(mantidas), "frases": resultados,
            "removidas": len(resultados) - len(mantidas),
            "cai_para_so_trechos": len(mantidas) < MIN_FRASES_RESTANTES}
