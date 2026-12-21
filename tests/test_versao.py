"""A versão é uma só: pacote, API, interface e CHANGELOG precisam dizer o mesmo número."""
import json
import re
import tomllib
from pathlib import Path

from justino import __version__
from justino.api import VERSION

RAIZ = Path(__file__).resolve().parent.parent


def test_versao_igual_em_todo_lugar():
    ler = lambda p: (RAIZ / p).read_text(encoding="utf8")
    trava = json.loads(ler("web/package-lock.json"))
    achadas = {
        "api": VERSION,
        "pyproject.toml": tomllib.loads(ler("pyproject.toml"))["project"]["version"],
        "web/package.json": json.loads(ler("web/package.json"))["version"],
        "web/package-lock.json": trava["version"],
        "web/package-lock.json (pacote raiz)": trava["packages"][""]["version"],
        "CHANGELOG.md (topo)": re.search(r"^## \[(\d+\.\d+\.\d+)\]", ler("CHANGELOG.md"), re.M).group(1),
    }
    assert achadas == dict.fromkeys(achadas, __version__)
