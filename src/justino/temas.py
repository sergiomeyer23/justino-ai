"""Vocabulário de consulta para relatos em português. Não seleciona normas nem artigos."""
import re

from .consulta import fold

# Expressões equivalentes ou relacionadas. Combinam-se livremente entre temas.
_GRUPOS = (
    (r"aviso previo", "aviso prévio empregado empregador"),
    (r"demiss\w*|demit\w*|dispensou|mandad[oa] embora|justa causa", "rescisão contrato trabalho empregado"),
    (r"descont\w*", "desconto descontar"),
    (r"ferias", "férias concedidas período remuneração empregado"),
    (r"madrugada|noturn\w*|meia noite", "noturno noite"),
    (r"turnos?|jornada|horas? extras?", "jornada trabalho horas"),
    (r"adicional|salari\w*", "adicional salário remuneração"),
    (r"alugue\w*|aluga\w*|loca[cd]\w*", "locação locador locatário imóvel"),
    (r"transferid\w*|transferencia", "transferência"),
    (r"multas?", "multa"),
    (r"contratos?", "contrato"),
    (r"inss|previdenci\w*", "previdência social INSS"),
    (r"beneficios?", "benefício benefícios"),
    (r"recorr\w*|recursos?", "recurso recursos decisão"),
    (r"indefer\w*|negou", "indeferimento decisão"),
    (r"pensao por morte|falece\w*|falecid\w*", "pensão morte dependentes segurado"),
    (r"companheir[oa]|uniao estavel", "companheira companheiro cônjuge"),
    (r"aposent\w*", "aposentadoria segurado"),
    (r"casament\w*|casei|casad[oa]s?", "casamento cônjuges"),
    (r"bens|partilha|divisao", "bens comunhão partilha"),
    (r"cadastros?|registros?", "cadastros"),
    (r"negativ\w*|nome sujo|inadimplentes|spc|serasa", "cadastros consumidor informações negativas crédito"),
    (r"divida\w*|debitos?", "dívida débitos cobrança"),
    (r"cobrad\w*|cobran\w*|cobrou", "cobrança cobrado consumidor"),
    (r"duplicidade|duas vezes|em dobro", "dobro indevido"),
    (r"desisti\w*|arrepend\w*|devolu\w*", "desistir contrato arrependimento"),
    (r"compr\w*|lojas?|vendedor\w*", "consumidor fornecedor produto"),
    (r"defeit\w*|assistencia tecnica|consert\w*|malfeit\w*", "vícios qualidade fornecedor consumidor"),
    (r"servicos?", "serviços"),
    (r"estoque|oferta|propaganda|anunci\w*", "oferta publicidade fornecedor consumidor"),
    (r"medidas?", "medidas"),
    (r"protetiv\w*|violencia domestica", "medidas protetivas urgência agressor ofendida"),
    (r"despej\w*", "despejo locação locatário"),
    (r"heranc\w*|herdeir\w*", "herança sucessão herdeiros"),
    (r"gestante|gravid\w*", "gestante gravidez maternidade"),
)


def tema(q: str) -> str:
    texto = re.sub(r"\W+", " ", fold(q))
    grupos = [termos for padrao, termos in _GRUPOS if re.search(rf"\b(?:{padrao})\b", texto)]
    termos = dict.fromkeys(" ".join(grupos).split())
    # Evita substituir perguntas com um único indício genérico.
    if len(grupos) < 2 or len(termos) < 4:
        return ""
    return " ".join(termos)
