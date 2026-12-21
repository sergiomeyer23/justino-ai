"""Métricas de recuperação (relevância binária, nível de unidade citável)."""
from __future__ import annotations

import math


def precision_at_k(ranked: list[str], rel: set[str], k: int) -> float:
    return sum(1 for u in ranked[:k] if u in rel) / k


def recall_at_k(ranked: list[str], rel: set[str], k: int) -> float:
    return sum(1 for u in set(ranked[:k]) if u in rel) / len(rel) if rel else 0.0


def mrr(ranked: list[str], rel: set[str], k: int = 10) -> float:
    for i, u in enumerate(ranked[:k], 1):
        if u in rel:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: list[str], rel: set[str], k: int) -> float:
    dcg = sum(1.0 / math.log2(i + 1) for i, u in enumerate(ranked[:k], 1) if u in rel)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(rel), k) + 1))
    return dcg / ideal if ideal else 0.0


def percentile(xs: list[float], p: float) -> float:
    if not xs:
        return float("nan")
    s = sorted(xs)
    i = (len(s) - 1) * p / 100
    lo, hi = math.floor(i), math.ceil(i)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)
