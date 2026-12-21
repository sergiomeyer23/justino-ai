"""Pipeline de OCR: funções puras (classificação de página, TSV, hash, página de origem, recorte do Diário)."""
import json
import subprocess
import shutil

import pytest

from justino import ocr, ocr_ingest as oi


def test_classifica_pagina_sem_texto_como_digitalizada():
    assert ocr.classify_native("")["tipo"] == "digitalizada"
    assert ocr.classify_native("PREFEITURA\n 12 \n")["tipo"] == "digitalizada"


def test_classifica_texto_juridico_como_nativo_ok_e_ruido_como_suspeito():
    texto = ("Art. 1º Fica instituído o programa de coleta seletiva no Município de Cascavel, que será executado pelo "
             "Poder Executivo, nos termos desta Lei, e de acordo com o que dispõe a legislação em vigor para a matéria. ") * 2
    assert ocr.classify_native(texto)["tipo"] == "nativo_ok"
    ruido = "xqz kjh wvb nmr tpl zzq hgf dsa " * 12
    assert ocr.classify_native(ruido)["tipo"] == "nativo_suspeito"


def test_parse_tsv_confianca_por_linha_ignora_palavras_sem_confianca():
    head = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
    rows = [head,
            "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t95.0\tArt.",
            "5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t55.0\t1º",
            "5\t1\t1\t1\t2\t1\t0\t0\t10\t10\t-1\t",
            "5\t1\t1\t1\t2\t2\t0\t0\t10\t10\t30.0\tlixo"]
    pg = ocr.parse_tsv("\n".join(rows))
    assert [ln.text for ln in pg.lines] == ["Art. 1º", "lixo"]
    assert pg.lines[0].conf == 75.0 and pg.lines[1].conf == 30.0


def test_sha256_estavel(tmp_path):
    f = tmp_path / "a.pdf"
    f.write_bytes(b"conteudo")
    assert ocr.sha256_file(f) == ocr.sha256_file(f) and len(ocr.sha256_file(f)) == 64


def _doc(pages):
    man = {"concluido": True, "n_paginas": len(pages), "sha256": "x", "paginas": [], "erros": []}
    return oi.OcrDoc("d", man, [{"pagina": i + 1, "texto": t, "metodo": "ocr", "confianca": c, "revisar": c < 80}
                                for i, (t, c) in enumerate(pages)])


LEI = ("Art. 1º Fica instituído o Dia do Animal Abandonado no calendário oficial do Município.\n"
       "Art. 2º O dia terá por objetivo conscientizar a população sobre a guarda responsável.\n")


def test_pagina_de_origem_da_unidade_atravessando_paginas():
    d = _doc([("LEI Nº 10, DE 1 DE JANEIRO DE 2026\nArt. 1º Fica instituído o Dia do Animal Abandonado no calendário", 92.0),
              ("oficial do Município.\nArt. 2º O dia terá por objetivo conscientizar a população sobre a guarda responsável.", 60.0)])
    us = oi.units_from_ocr("X-1", d)
    byid = {u.unit_id: u for u in us}
    assert byid["X-1:art.1"].meta["pagina_inicio"] == 1 and byid["X-1:art.1"].meta["pagina_fim"] == 2
    assert byid["X-1:art.2"].meta["pagina_inicio"] == 2
    assert oi.unit_needs_review(byid["X-1:art.2"].meta)          # página com confiança 60 -> revisar
    assert byid["X-1:art.2"].meta["confianca_min"] == 60.0


def test_recorte_de_lei_em_edicao_do_diario_descarta_rodape_e_para_na_proxima_lei():
    d = _doc([("MUNICIPIO DE CASCAVEL Edição Ordinária - Nº 1\nLEI Nº 7.919, DE 27 DE ABRIL DE 2026\nInstitui o Dia.\n" + LEI +
               "Palácio José Neves Formighieri, 27 de abril de 2026.\nPRESIDENTE\nPARA CONFERENCIA DO SEU CONTEUDO ACESSE: x\n"
               "LEI Nº 7.920, DE 28 DE ABRIL DE 2026\nOutra lei.\nArt. 1º Outro assunto.", 91.0)])
    r = oi.extract_act(d, "7919")
    txt = "\n".join(r["linhas"])
    assert "Dia do Animal Abandonado" in txt and "7.920" not in txt and "PARA CONFERENCIA" not in txt
    assert oi.extract_act(d, "8050") is None      # ato inexistente na edição -> None, nunca inventado


def test_manifesto_incompleto_nao_e_lido_como_pronto(tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "manifest.json").write_text(json.dumps({"concluido": False, "paginas": []}))
    assert oi.read_doc(tmp_path, "d") is None


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="poppler ausente")
def test_pdf_com_texto_nativo_nao_passa_por_ocr(tmp_path):
    # PDF mínimo com texto nativo, gerado sem dependências externas
    linhas = ["Art. 1o Fica instituido o programa de coleta seletiva no Municipio,", "nos termos desta Lei e da legislacao em vigor para a materia,",
              "a ser executado pelo Poder Executivo e fiscalizado pela Camara."]
    txt = "BT /F1 12 Tf 72 720 Td 14 TL " + " T* ".join(f"({ln}) Tj" for ln in linhas) + " ET"
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            f"<< /Length {len(txt)} >>\nstream\n{txt}\nendstream", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offs)
    out += f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    pdf = tmp_path / "n.pdf"
    pdf.write_bytes(out.encode("latin-1"))
    man = ocr.process_pdf(pdf, tmp_path / "out", "n")
    assert man["concluido"] and man["n_ocr"] == 0 and man["n_nativo"] == 1
    assert man["paginas"][0]["metodo"] == "nativo" and man["paginas"][0]["confianca"] is None
    assert man["sha256"] == ocr.sha256_file(pdf)
    # idempotente: segunda chamada reaproveita o manifesto sem refazer nada
    assert ocr.process_pdf(pdf, tmp_path / "out", "n")["sha256"] == man["sha256"]


def test_pagina_girada_escolhe_melhor_rotacao(tmp_path, monkeypatch):
    from PIL import Image
    from justino import ocr
    img = tmp_path / "p.png"
    Image.new("L", (40, 20), 255).save(img)
    calls = []

    class Pg:
        def __init__(self, c): self.conf_mean = c

    def fake_ocr(path, **kw):
        calls.append(path.name)
        return Pg(30.0 if ".r" not in path.name else 88.0)

    monkeypatch.setattr(ocr, "ocr_image", fake_ocr)
    monkeypatch.setattr(ocr, "detect_rotation", lambda p: 90)
    pg, rot = ocr.ocr_image_oriented(img)
    assert rot == 90 and pg.conf_mean == 88.0 and len(calls) == 2
    assert not list(tmp_path.glob("*.r90.png"))          # imagem temporária removida

    # página boa: não perde tempo com OSD
    monkeypatch.setattr(ocr, "ocr_image", lambda p, **kw: Pg(91.0))
    monkeypatch.setattr(ocr, "detect_rotation", lambda p: (_ for _ in ()).throw(AssertionError("não devia chamar")))
    assert ocr.ocr_image_oriented(img)[1] == 0
