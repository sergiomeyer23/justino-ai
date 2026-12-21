"""Verifica cada referência do dataset contra o banco: a unidade existe e contém a frase esperada.
Também checa as perguntas 'sem resposta' (nenhuma unidade/norma candidata existe no acervo)."""
import json
import re
import sqlite3
import sys
import unicodedata


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def main(db="data/justino.db", qpath="eval/dataset/questions.jsonl"):
    con = sqlite3.connect(db)
    bad = 0
    for line in open(qpath, encoding="utf8"):
        d = json.loads(line)
        for r in d["referencias"]:
            row = con.execute("select text from units where unit_id=?", (r["unit_id"],)).fetchone()
            if not row:
                print(d["id"], "UNIDADE INEXISTENTE", r["unit_id"]); bad += 1
            elif norm(r["contem"]) not in norm(row[0]):
                print(d["id"], "FRASE NÃO ENCONTRADA", r["unit_id"], "|", r["contem"]); bad += 1
        for c in d["checagens_ausencia"]:
            if "unit_id" in c:
                n = con.execute("select count(*) from units where unit_id=?", (c["unit_id"],)).fetchone()[0]
            elif "norma_titulo" in c:
                n = sum(1 for (t,) in con.execute("select titulo from norms") if re.search(c["norma_titulo"], t or "", re.I))
            else:
                n = con.execute("select count(*) from units u join norms n using(norm_id) where n.esfera=?", (c["esfera"],)).fetchone()[0] and sum(
                    1 for (t,) in con.execute("select u.text from units u join norms n using(norm_id) where n.esfera=?", (c["esfera"],)) if re.search(c["regex"], t, re.I))
            if n:
                print(d["id"], "AUSÊNCIA NÃO CONFIRMADA", c, n); bad += 1
    print("falhas:", bad)
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(*sys.argv[1:]) else 0)
