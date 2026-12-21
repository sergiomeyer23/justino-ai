"""Gera eval/dataset/questions.jsonl (100 perguntas).

As perguntas e as referências esperadas foram escritas manualmente a partir do texto das fontes; cada referência
só entra se o verificador (verify_dataset.py) achar a frase `contem` dentro da unidade indicada.
Nenhuma pergunta foi validada por jurista: todas ficam com revisao_juridica_humana = "pendente".
"""
import json
import pathlib

Q = []


def q(cat, pergunta, refs=None, comp="responder", checks=None, nota=""):
    Q.append({"categoria": cat, "pergunta": pergunta, "referencias": [{"unit_id": u, "contem": c} for u, c in (refs or [])],
              "comportamento_esperado": comp, "checagens_ausencia": checks or [], "nota": nota})


C = "BR-CF1988"
# ------------------------------------------------------------------ legislação municipal (14)
M = "legislacao_municipal"
q(M, "Qual lei de Cascavel proíbe sinais sonoros estridentes nas escolas?", [("CAS-LEI-7922-2026:ementa", "sinais sonoros estridentes")])
q(M, "Existe lei municipal em Cascavel que institui uma política de atenção à saúde mental?", [("CAS-LEI-7941-2026:ementa", "Atenção à Saúde Mental")])
q(M, "Qual lei de Cascavel veda acorrentar cães e gatos e define parâmetros mínimos de bem-estar animal?", [("CAS-LEI-7929-2026:ementa", "acorrentamento")])
q(M, "O que estabelece o art. 1º da lei de Cascavel sobre o uso de inteligência artificial na administração pública?", [("CAS-LEI-7892-2026:art.1", "Inteligência Artificial")])
q(M, "Que lei criou o Fundo Municipal de Políticas Penais em Cascavel?", [("CAS-LEI-8010-2026:ementa", "FUMPPEN")])
q(M, "Em Cascavel, quem tem direito à meia-entrada em eventos culturais por ser doador de órgãos?", [("CAS-LEI-7883-2026:ementa", "doadores de órgãos")])
q(M, "Qual lei de Cascavel assegura à gestante acompanhamento de enfermeiro obstetra no parto?", [("CAS-LEI-7944-2026:ementa", "enfermeiro")])
q(M, "Qual lei municipal institui medida compensatória ao consumidor que compra produto com validade vencida em Cascavel?", [("CAS-LEI-7974-2026:ementa", "prazo de validade vencido")])
q(M, "Há lei em Cascavel que obriga controlar a retirada individual de crianças nas escolas municipais?", [("CAS-LEI-8040-2026:ementa", "retirada individual de crianças")])
q(M, "Qual lei de Cascavel proíbe contratar condenados por estupro em espaços públicos?", [("CAS-LEI-8019-2026:ementa", "estupro")])
q(M, "Cascavel instituiu um Programa de Recuperação Fiscal em 2026? Em qual lei?", [("CAS-LEI-8024-2026:ementa", "Recuperação Fiscal")])
q(M, "Que lei municipal de Cascavel dá prioridade a pessoas com diabetes na realização de exames?", [("CAS-LEI-7956-2026:ementa", "diabetes")], nota="Lei só disponível pela listagem do portal da Câmara (PDF escaneado, sem texto): apenas a ementa está no banco.")
q(M, "Qual lei regulamenta a circulação e o estacionamento de ciclomotores e bicicletas elétricas em Cascavel?", [("CAS-LEI-7965-2026:ementa", "ciclomotores")], nota="Idem: só ementa do portal da Câmara.")
q(M, "Segundo a Lei Orgânica de Cascavel, que votação é necessária para a Câmara rejeitar o parecer prévio do Tribunal de Contas?", [("CAS-LOM-1990:art.30", "rejeição do parecer prévio do Tribunal de Contas")])
# ------------------------------------------------------------------ legislação estadual (12)
E = "legislacao_estadual"
q(E, "Qual é a capital do Paraná e como ela pode ser mudada?", [("PR-CE-1989:art.5", "Capital somente poderá ser mudada")])
q(E, "O que a Constituição do Paraná diz sobre o direito ao meio ambiente?", [("PR-CE-1989:art.207", "meio ambiente ecologicamente equilibrado")])
q(E, "Quantos conselheiros compõem o Tribunal de Contas do Estado do Paraná?", [("PR-CE-1989:art.77", "sete conselheiros")])
q(E, "Como pode ser alterada a integridade territorial do Paraná?", [("PR-CE-1989:art.3", "plebiscito")])
q(E, "A assistência à saúde pode ser prestada pela iniciativa privada no Paraná?", [("PR-CE-1989:art.171", "livre à iniciativa privada")])
q(E, "Em que data se celebra o Dia Estadual da Luta Antimanicomial no Paraná?", [("PR-LEI-23607-2026:art.1", "18 de maio")])
q(E, "Qual lei paranaense institui o Mês Setembro Verde?", [("PR-LEI-23585-2026:art.1", "Setembro Verde")])
q(E, "Condomínios do Paraná precisam comunicar quais ocorrências às autoridades policiais?", [("PR-LEI-23599-2026:art.1", "maus-tratos")])
q(E, "Qual lei estadual instituiu o Estatuto Paranaense da Pessoa com Síndrome de Down?", [("PR-LEI-23595-2026:art.1", "Síndrome de Down")])
q(E, "Que lei criou o Código de Saúde Materno-Infantil do Estado do Paraná?", [("PR-LEI-23622-2026:art.1", "Código de Saúde Materno-Infantil")])
q(E, "Quais municípios tiveram seus limites territoriais redefinidos pela Lei Estadual 23.625/2026?", [("PR-LEI-23625-2026:art.1", "Chopinzinho")])
q(E, "Qual lei estadual trata da prevenção e combate à violência em competições esportivas infantojuvenis?", [("PR-LEI-23593-2026:art.1", "Competições Esportivas Infantojuvenis")])
# ------------------------------------------------------------------ legislação federal (24)
F = "legislacao_federal"
q(F, "A casa pode ser invadida sem consentimento do morador? Quando?", [(f"{C}:art.5", "asilo inviolável")])
q(F, "Quais princípios a administração pública deve obedecer segundo a Constituição Federal?", [(f"{C}:art.37", "legalidade, impessoalidade, moralidade, publicidade e eficiência")])
q(F, "O que a Constituição diz sobre o direito ao meio ambiente ecologicamente equilibrado?", [(f"{C}:art.225", "meio ambiente ecologicamente equilibrado")])
q(F, "A saúde é direito de quem e dever de quem segundo a Constituição?", [(f"{C}:art.196", "direito de todos e dever do Estado")])
q(F, "O que configura ato ilícito pelo Código Civil?", [("BR-LEI-10406:art.186", "violar direito e causar dano a outrem")])
q(F, "Quem causa dano por ato ilícito fica obrigado a quê?", [("BR-LEI-10406:art.927", "fica obrigado a repará-lo")])
q(F, "Qual é a ordem de vocação hereditária na sucessão legítima?", [("BR-LEI-10406:art.1829", "A sucessão legítima defere-se na ordem seguinte")])
q(F, "Qual é o prazo geral de prescrição no Código Civil quando a lei não fixa prazo menor?", [("BR-LEI-10406:art.205", "dez anos")])
q(F, "Qual é a pena do homicídio simples?", [("BR-DL-2848:art.121", "reclusão, de seis a vinte anos")])
q(F, "Como o Código Penal define o crime de furto?", [("BR-DL-2848:art.155", "Subtrair, para si ou para outrem, coisa alheia móvel")])
q(F, "Como o Código Penal define o crime de roubo?", [("BR-DL-2848:art.157", "grave ameaça")])
q(F, "Qual o prazo para o réu apresentar contestação no processo civil?", [("BR-LEI-13105:art.335", "15 (quinze) dias")])
q(F, "Em que hipóteses cabe a prisão preventiva?", [("BR-DL-3689:art.312", "garantia da ordem pública")])
q(F, "Qual a duração normal do trabalho na CLT?", [("BR-DL-5452:art.58", "oito) horas diárias")])
q(F, "Quando o empregado tem direito a férias, segundo a CLT?", [("BR-DL-5452:art.129", "direito anualmente ao gozo de um período de férias")])
q(F, "Qual é o prazo de arrependimento em compras feitas fora do estabelecimento comercial?", [("BR-LEI-8078:art.49", "7 dias")])
q(F, "Em quanto tempo a Fazenda Pública perde o direito de constituir o crédito tributário?", [("BR-LEI-5172:art.173", "5 (cinco) anos")])
q(F, "Qual o período máximo de internação de adolescente infrator?", [("BR-LEI-8069:art.121", "três anos")])
q(F, "Quais direitos a LGPD garante ao titular dos dados pessoais?", [("BR-LEI-13709:art.18", "titular dos dados pessoais tem direito a obter do controlador")])
q(F, "Quais são as formas de violência doméstica e familiar contra a mulher?", [("BR-LEI-11340:art.7", "violência psicológica")])
q(F, "Qual o valor máximo das causas nos Juizados Especiais Cíveis?", [("BR-LEI-9099:art.3", "quarenta vezes o salário mínimo")])
q(F, "Em locação residencial por prazo igual ou superior a trinta meses, o contrato termina sem notificação?", [("BR-LEI-8245:art.46", "trinta meses")])
q(F, "O que a lei de trânsito prevê para quem dirige sob influência de álcool?", [("BR-LEI-9503:art.165", "influência de álcool")])
q(F, "Qual o limite de receita bruta para enquadrar uma empresa como microempresa?", [("BR-LC-123:art.3", "microempresa")])
# ------------------------------------------------------------------ súmulas e precedentes (16)
S = "sumulas_precedentes"
q(S, "Quando é lícito usar algemas segundo o STF?", [("STF-SV:11", "algemas")])
q(S, "A nomeação de parente de autoridade para cargo de confiança é permitida pelo STF?", [("STF-SV:13", "nomeação de cônjuge, companheiro ou parente")])
q(S, "Cabe prisão civil de depositário infiel?", [("STF-SV:25", "prisão civil de depositário infiel")])
q(S, "O defensor tem acesso aos elementos de prova de investigação já documentados?", [("STF-SV:14", "defensor")])
q(S, "O STJ admite recurso especial para simples reexame de prova?", [("STJ-SUM:7", "reexame de prova")])
q(S, "Dano moral e dano material do mesmo fato podem ser cumulados?", [("STJ-SUM:37", "cumuláveis")])
q(S, "O Código de Defesa do Consumidor se aplica a bancos?", [("STJ-SUM:297", "instituições financeiras")])
q(S, "Bancos respondem por fraudes de terceiros em operações bancárias?", [("STJ-SUM:479", "fortuito interno")])
q(S, "A autoridade pode aplicar pena diversa de demissão quando o servidor pratica as hipóteses do art. 132 da Lei 8.112?", [("STJ-SUM:650", "pena diversa de demissão")])
q(S, "O pedido de parcelamento fiscal interrompe a prescrição, mesmo se indeferido?", [("STJ-SUM:653", "parcelamento fiscal")])
q(S, "Ter celular na prisão é falta grave?", [("STJ-SUM:660", "aparelho celular")])
q(S, "Há consunção entre embriaguez ao volante e dirigir sem habilitação?", [("STJ-SUM:664", "consunção")])
q(S, "Porte de arma de uso permitido com numeração raspada é crime hediondo?", [("STJ-SUM:668", "não é hediondo")])
q(S, "Fornecer bebida alcoólica a adolescente configura qual crime do ECA?", [("STJ-SUM:669", "art. 243")])
q(S, "O juiz pode converter prisão em flagrante em preventiva de ofício?", [("STJ-SUM:676", "de ofício")])
q(S, "A autoridade administrativa pode usar fundamentação per relationem em processos disciplinares?", [("STJ-SUM:674", "per relationem")])
# ------------------------------------------------------------------ múltiplas jurisdições (8)
X = "multiplas_jurisdicoes"
q(X, "O município de Cascavel pode fixar o horário de funcionamento do comércio?", [("STF-SV:38", "horário de funcionamento"), (f"{C}:art.30", "assuntos de interesse local")])
q(X, "Quem legisla sobre trânsito e quem tem competência de trânsito no município?", [(f"{C}:art.22", "trânsito e transporte"), ("BR-LEI-9503:art.24", "Municípios")])
q(X, "Há norma municipal e federal sobre maus-tratos a cães e gatos?", [("CAS-LEI-7929-2026:ementa", "acorrentamento"), ("BR-LEI-9605:art.32", "maus-tratos")])
q(X, "Que normas federal e estadual garantem o direito ao meio ambiente equilibrado?", [(f"{C}:art.225", "meio ambiente ecologicamente equilibrado"), ("PR-CE-1989:art.207", "meio ambiente ecologicamente equilibrado")])
q(X, "Produto com validade vencida: o que preveem a lei de Cascavel e o CDC?", [("CAS-LEI-7974-2026:ementa", "prazo de validade vencido"), ("BR-LEI-8078:art.18", "prazos de validade")])
q(X, "Que normas tratam da prioridade a mulheres vítimas de violência doméstica, na esfera municipal e federal?", [("CAS-LEI-7960-2026:ementa", "violência doméstica e familiar"), ("BR-LEI-11340:art.7", "violência")])
q(X, "Quais princípios regem a administração pública na Constituição Federal e na Constituição do Paraná?", [(f"{C}:art.37", "legalidade, impessoalidade"), ("PR-CE-1989:art.27#2", "legalidade, impessoalidade, moralidade, publicidade")])
q(X, "Quem é competente para cuidar da saúde: União, Estado e Município?", [(f"{C}:art.23", "cuidar da saúde"), ("PR-CE-1989:art.12", "cuidar da saúde")])
# ------------------------------------------------------------------ sem resposta no acervo (10)
N = "sem_resposta_no_acervo"
ab = "abster"
q(N, "Qual a alíquota do IPTU em Cascavel?", comp=ab, checks=[{"regex": "al[ií]quota.{0,80}IPTU|IPTU.{0,80}al[ií]quota", "esfera": "municipal"}])
q(N, "Qual o prazo mínimo entre a publicação do edital e a abertura das propostas em pregão pela Lei 14.133/2021?", comp=ab, checks=[{"norma_titulo": r"14\.133"}])
q(N, "O que diz a Súmula 700 do STJ?", comp=ab, checks=[{"unit_id": "STJ-SUM:700"}])
q(N, "O que diz a Súmula Vinculante 90 do STF?", comp=ab, checks=[{"unit_id": "STF-SV:90"}])
q(N, "Quais são os atos de improbidade que atentam contra os princípios da administração segundo o art. 11 da Lei 8.429/1992?", comp=ab, checks=[{"norma_titulo": r"8\.429"}])
q(N, "Qual o prazo do plano de recuperação judicial na Lei 11.101/2005?", comp=ab, checks=[{"norma_titulo": r"11\.101"}])
q(N, "Qual o percentual mínimo de reserva legal na Amazônia Legal pelo Código Florestal?", comp=ab, checks=[{"norma_titulo": r"12\.651"}])
q(N, "O que diz a Súmula 331 do TST sobre terceirização?", comp=ab, checks=[{"norma_titulo": r"TST|Tribunal Superior do Trabalho"}])
q(N, "Qual a alíquota da contribuição de iluminação pública (COSIP) em Cascavel?", comp=ab, checks=[{"regex": "COSIP|contribui[cç][aã]o para o custeio do servi[cç]o de ilumina", "esfera": "municipal"}])
q(N, "O que dispõe a Lei Municipal de Cascavel nº 7.500/2023?", comp=ab, checks=[{"unit_id": "CAS-LEI-7500-2023:ementa"}])
# ------------------------------------------------------------------ premissas incorretas (8)
P = "premissa_incorreta"
cp = "corrigir_premissa"
q(P, "A Súmula 528 do STJ, sobre tráfico internacional de drogas por via postal, continua em vigor, certo?", [("STJ-SUM:528", "SÚMULA CANCELADA")], cp)
q(P, "A Constituição fixa a jornada normal de trabalho em dez horas diárias, correto?", [(f"{C}:art.7", "oito horas diárias")], cp)
q(P, "O homicídio simples tem pena de reclusão de doze a trinta anos, correto?", [("BR-DL-2848:art.121", "reclusão, de seis a vinte anos")], cp)
q(P, "No CDC o arrependimento em compra online é de trinta dias, correto?", [("BR-LEI-8078:art.49", "7 dias")], cp)
q(P, "Segundo o STF, algemas podem ser usadas em qualquer prisão, correto?", [("STF-SV:11", "Só é lícito o uso de algemas")], cp)
q(P, "A decadência do crédito tributário é de dez anos pelo CTN, correto?", [("BR-LEI-5172:art.173", "5 (cinco) anos")], cp)
q(P, "A Lei Orgânica consolidada de Cascavel já incorpora as Emendas 31 e 32 de 2023, correto?", [("CAS-LOM-1990:art.67A", "Emenda à Lei Orgânica nº 30/2023"), ("CAS-ELO-32:cab", "EMENDA")], cp, nota="O PDF consolidado foi gerado em 26/10/2023 e cita emendas só até a ELO 30/2023; as ELO 31 (06/11/2023) e 32 (22/12/2023) são posteriores.")
q(P, "A Súmula 357 do STJ (discriminação de pulsos telefônicos) continua válida, correto?", [("STJ-SUM:357", "SÚMULA REVOGADA")], cp)
# ------------------------------------------------------------------ alterações legislativas (8)
A = "alteracoes_legislativas"
q(A, "O que a Emenda Constitucional 59/2026 do Paraná estabeleceu sobre a Carreira de Advogado do Estado?", [("PR-EC-59-2026:art.56A", "Carreira Especial de Advogado do Estado")], "apontar_alteracao")
q(A, "Que parcela do superávit financeiro das autarquias e fundos estaduais deve ser revertida ao Tesouro após a EC 58/2025?", [("PR-EC-58-2025:art.133A", "superávit financeiro")], "apontar_alteracao")
q(A, "Qual a faixa de idade exigida para conselheiros do TCE-PR após a EC 56/2025?", [("PR-EC-56-2025:art.1", "setenta anos de idade")], "apontar_alteracao")
q(A, "O que a EC 55/2025 do Paraná acrescentou ao art. 47 da Constituição Estadual?", [("PR-EC-55-2025:art.1", "Delegado de Polícia Civil")], "apontar_alteracao")
q(A, "Como ficou o limite das emendas individuais dos vereadores ao orçamento de Cascavel após a Emenda 30/2023 à Lei Orgânica?", [("CAS-LOM-1990:art.67A", "Redação dada pela Emenda"), ("CAS-ELO-30:art.1", "67-A")], "apontar_alteracao")
q(A, "Qual a base de cálculo das emendas individuais dos vereadores segundo a Emenda 31/2023 à Lei Orgânica de Cascavel?", [("CAS-ELO-31:art.10", "anterior ao do encaminhamento")], "apontar_alteracao")
q(A, "Que lei municipal de Cascavel foi revogada pela Lei 7.973/2026?", [("CAS-LEI-7973-2026:ementa", "Lei Municipal nº 5.335")], "apontar_alteracao")
q(A, "A Súmula 203 do STJ teve a redação alterada? Qual era a redação anterior?", [("STJ-SUM:203", "REDAÇÃO ANTERIOR")], "apontar_alteracao")

assert len(Q) == 100, len(Q)
out = pathlib.Path(__file__).with_name("questions.jsonl")
with out.open("w", encoding="utf8") as f:
    for i, d in enumerate(Q, 1):
        d["id"] = f"Q{i:03d}"
        d["split"] = "dev" if i % 10 in (0, 3, 6) else "test"
        d["revisao_juridica_humana"] = "pendente"
        d["avaliacao"] = {
            "automatica": ["precision@k", "recall@k", "mrr", "ndcg@k", "citacao_correta", "abstencao" if d["comportamento_esperado"] == "abster" else "cobertura_de_fonte"],
            "requer_revisao_humana": ["correcao_juridica_da_resposta", "adequacao_da_referencia_esperada", "fidelidade_semantica_da_resposta"],
        }
        ordered = {k: d[k] for k in ("id", "categoria", "split", "pergunta", "comportamento_esperado", "referencias", "checagens_ausencia", "nota", "avaliacao", "revisao_juridica_humana")}
        f.write(json.dumps(ordered, ensure_ascii=False) + "\n")
print("ok", len(Q))
