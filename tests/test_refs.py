from justino import refs as R
from justino.presence import NormResolver


def n(q):
    return [(x.tipo, x.numero, x.ano, x.esfera) for x in R.parse_normas(q)]


def test_lei_formatos():
    assert n("Lei 11.340/2006") == [("lei", "11340", 2006, None)]
    assert n("Lei nº 8.078, de 11 de setembro de 1990") == [("lei", "8078", 1990, None)]
    assert n("lei 8078") == [("lei", "8078", None, None)]
    assert n("Lei Complementar nº 139") == [("lc", "139", None, None)]
    assert n("Decreto-Lei nº 5.452, de 1º de maio de 1943") == [("dl", "5452", 1943, "federal")]
    assert n("Lei Estadual (PR) nº 23.585/2026") == [("lei", "23585", 2026, "estadual")]


def test_municipal_de_cascavel():
    r = R.parse_normas("Lei Municipal de Cascavel 7.919")[0]
    assert (r.numero, r.esfera, r.municipio) == ("7919", "municipal", "Cascavel")
    r = R.parse_normas("Lei Municipal de Cascavel/PR nº 7.949/2026")[0]
    assert (r.numero, r.ano, r.municipio) == ("7949", 2026, "Cascavel")


def test_municipio_depois_do_numero():
    def m(q):
        r = R.parse_normas(q)[0]
        return r.numero, r.ano, r.esfera, r.municipio

    cascavel = ("8050", 2026, "municipal", "Cascavel")
    assert m("Lei 8.050/2026 de Cascavel") == cascavel
    assert m("o que diz a lei 8.050/2026 de cascavel?") == cascavel
    assert m("Lei 8.050, de 2026, do Município de Cascavel") == cascavel
    assert m("Lei 8.050/2026 (Cascavel/PR)") == cascavel
    assert m("Lei Municipal de Cascavel 7.919/2026") == ("7919", 2026, "municipal", "Cascavel")
    assert m("Lei 10/2020 de São José dos Pinhais/PR") == ("10", 2020, "municipal", "São José dos Pinhais")
    assert m("Lei 8.050/2026") == ("8050", 2026, None, None)
    assert m("Lei 14.133/2021 de Licitações") == ("14133", 2021, None, None)
    assert m("Lei 8.078/1990 do Consumidor") == ("8078", 1990, None, None)


def test_nome_de_lei_antes_do_numero_nao_vira_municipio():
    r = R.parse_normas("Lei de Licitações nº 14.133")[0]
    assert (r.esfera, r.municipio) == (None, None)
    r = R.parse_normas("Lei Municipal de Curitiba 500/2020")[0]
    assert (r.esfera, r.municipio) == ("municipal", "Curitiba")


def test_nao_confunde_numero_comum_com_lei():
    assert n("tenho 5 anos de lei") == []
    assert n("lei 10") == []


def test_sumulas():
    s = R.parse_sumulas("súmulas 5 e 7 do STJ")
    assert [(x.numero, x.orgao) for x in s] == [(5, "STJ"), (7, "STJ")]
    s = R.parse_sumulas("Súmula Vinculante 11 e SV 13")
    assert [(x.numero, x.vinculante, x.orgao) for x in s] == [(11, True, "STF"), (13, True, "STF")]


def test_artigo_paragrafo_inciso_alinea_e_ligacao():
    p = R.parse("art. 7º, § 2º, inciso III, alínea b da Lei 11.340/2006")
    a = p.artigos[0]
    assert (a.artigo, a.paragrafo, a.inciso, a.alinea) == ("7", "2", 3, "b")
    assert a.norma and a.norma.numero == "11340"
    assert R.parse("parágrafo único do art. 5º").artigos[0].paragrafo == "unico"
    assert [x.artigo for x in R.parse("arts. 121 e 122 do Código Penal", R.load_aliases()).artigos] == ["121", "122"]


def test_apelidos_oficiais_resolvem_norma():
    al = R.load_aliases()
    ids = lambda q: [x.norm_id for x in R.parse(q, al).normas]
    assert ids("Maria da Penha vale para irmão?") == ["BR-LEI-11340"]
    assert ids("LGPD") == ["BR-LEI-13709"] and ids("art. 6 do CDC") == ["BR-LEI-8078"]
    assert ids("CLT") == ["BR-DL-5452"]
    assert ids("art. 5 da CF") == ["BR-CF1988"]
    # sigla de duas letras só vale em maiúsculas (evita "cc" de cópia, "cp" etc.)
    assert ids("mande um cc para mim") == []


def test_apelido_dentro_de_lei_numerada_nao_duplica():
    p = R.parse("Lei Maria da Penha (Lei 11.340/2006)", R.load_aliases())
    assert len([x for x in p.normas if x.numero == "11340"]) == 1


def test_aliases_sao_de_fonte_oficial_ou_marcados_autor():
    for a in R.load_aliases():
        assert a.fonte in ("senado", "autor")


def test_apelido_oficial_ambiguo_nao_escolhe_uma_norma():
    # Senado registra "Lei de Licitações e Contratos" para 1993 e 2021: o parser devolve as duas, marcadas
    from justino.refs import load_aliases, parse_aliases
    r = parse_aliases("Lei de Licitações e Contratos", load_aliases())
    assert {x.norm_id for x in r} == {"BR-LEI-14133", "BR-LEI-8666"}
    assert all(x.origem == "apelido_ambiguo" for x in r)


def test_sigla_oficial_lia():
    from justino.refs import load_aliases, parse_aliases
    assert [x.norm_id for x in parse_aliases("o que é LIA?", load_aliases())] == ["BR-LEI-8429"]


def test_artigo_com_letra_com_e_sem_hifen():
    from justino.refs import parse_artigos
    assert parse_artigos("art. 10-A da Lei 9.503")[0].artigo == "10-A"
    assert parse_artigos("art. 10A da Lei 9.503")[0].artigo == "10-A"
    assert parse_artigos("art. 5º-A")[0].artigo == "5-A"
    assert parse_artigos("art. 5 e a lei")[0].artigo == "5"          # 'e' minúsculo não vira sufixo


def test_esfera_dita_depois_do_tipo():
    for q in ("Lei Complementar municipal 139 de Cascavel", "LC municipal nº 139", "Lei Complementar Municipal nº 139/2026"):
        r = R.parse_normas(q)
        assert len(r) == 1 and r[0].tipo == "lc" and r[0].numero == "139" and r[0].esfera == "municipal"


def test_acervo_nao_troca_a_cidade_da_lei(corpus):
    r = NormResolver(corpus.con)
    res = lambda q: r.resolve(R.parse_normas(q)[0])
    assert res("Lei 7001/2026 de Cascavel").norm_ids == ["CAS-LEI-7001-2026"]
    assert res("Lei Municipal de Curitiba 7001/2026").presenca == "ausente"
    assert res("Lei 7001/2026 de Curitiba/PR").presenca == "ausente"
