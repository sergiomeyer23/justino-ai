import math

from justino.metrics import mrr, ndcg_at_k, percentile, precision_at_k, recall_at_k


def test_precision_recall():
    ranked, rel = ["a", "b", "c", "d"], {"b", "d", "z"}
    assert precision_at_k(ranked, rel, 2) == 0.5
    assert recall_at_k(ranked, rel, 4) == 2 / 3


def test_mrr():
    assert mrr(["x", "y", "a"], {"a"}) == 1 / 3
    assert mrr(["x"], {"a"}) == 0.0


def test_ndcg_perfect_and_zero():
    assert math.isclose(ndcg_at_k(["a", "b"], {"a", "b"}, 5), 1.0)
    assert ndcg_at_k(["x"], {"a"}, 5) == 0.0


def test_percentile():
    xs = [1, 2, 3, 4, 5]
    assert percentile(xs, 50) == 3 and percentile(xs, 100) == 5
