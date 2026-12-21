"""A imagem publicada leva só os dois arquivos de apelidos de config/. A personalidade nunca entra."""
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LIBERADOS = {"config/verificacao_federal.json", "config/normas_citadas.json"}


def _origens_copiadas():
    for linha in (RAIZ / "Dockerfile").read_text(encoding="utf8").splitlines():
        partes = linha.split()
        if partes and partes[0].upper() in ("COPY", "ADD"):
            yield from partes[1:-1]


def test_dockerfile_copia_de_config_so_os_dois_arquivos():
    origens = set(_origens_copiadas())
    assert {o for o in origens if "config" in o} == LIBERADOS
    assert not {".", "./", "*"} & origens


def test_dockerignore_libera_so_os_dois_arquivos():
    linhas = (RAIZ / ".dockerignore").read_text(encoding="utf8").splitlines()
    regras = [r.strip() for r in linhas if r.strip() and not r.startswith("#")]
    assert "config/*" in regras
    assert {r for r in regras if r.startswith("!")} == {"!" + f for f in LIBERADOS}
    assert all(regras.index("config/*") < regras.index("!" + f) for f in LIBERADOS)


def test_apelidos_sao_reconhecidos_so_com_os_arquivos_da_imagem(tmp_path):
    shutil.copytree(RAIZ / "src", tmp_path / "src", ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "config").mkdir()
    for f in LIBERADOS:
        shutil.copy(RAIZ / f, tmp_path / f)
    codigo = (
        "import justino.refs as r; assert r.__file__.startswith(%r); nomes = {a.texto for a in r.load_aliases()}; "
        "print(sorted({'CDC', 'CLT', 'LGPD', 'ECA', 'Código Civil', 'Código Penal', 'Lei Maria da Penha'} - nomes))" % str(tmp_path)
    )
    p = subprocess.run([sys.executable, "-B", "-c", codigo], cwd=tmp_path, env={"PYTHONPATH": str(tmp_path / "src"), "PYTHONIOENCODING": "utf8"},
                       capture_output=True, text=True, encoding="utf8")
    assert p.returncode == 0, p.stderr
    assert p.stdout.strip() == "[]"
