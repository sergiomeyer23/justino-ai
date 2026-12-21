""""Constituição" sem qualificador é a federal de 1988 (erro da 0.5.0: caía no Código Civil)."""
import pytest

from justino import refs as R

APELIDOS = R.load_aliases()


def _normas(q):
    return [n.norm_id for n in R.parse(q, APELIDOS).normas]


@pytest.mark.parametrize("q", [
    "O que diz o art. 5º da Constituição?", "o que diz o art. 5 da constituição?", "Constituição, art. 5º", "art. 5º da Constituição de 1988",
    "O que a Constituição diz sobre saúde?", "o que a constituição garante ao trabalhador", "o que tem na constituição sobre moradia",
    "art. 6º da Constituição do Brasil", "art. 5º da Constituição Federal",
])
def test_constituicao_sem_qualificador_e_a_federal(q):
    assert _normas(q) == ["BR-CF1988"]


@pytest.mark.parametrize("q", [
    "art. 1º da Constituição Estadual", "art. 1º da Constituição do Paraná", "art. 1º da Constituição do Estado do Paraná",
    "art. 1º da constituição estadual do Paraná",
])
def test_estadual_nao_vira_federal(q):
    assert _normas(q) == ["PR-CE-1989"]


@pytest.mark.parametrize("q", [
    "art. 5º da Constituição de 1967", "art. 5º da Constituição de 1969", "art. 5º da Constituição de 1946",
    "art. 5º da Constituição do Estado de São Paulo", "o que diz a Constituição portuguesa?", "prazo para constituição do crédito tributário",
    "constituição de sociedade limitada", "constituição em mora do devedor", "qual o prazo de constituição?",
])
def test_outra_constituicao_ou_outro_sentido_nao_vira_referencia(q):
    assert "BR-CF1988" not in _normas(q)
