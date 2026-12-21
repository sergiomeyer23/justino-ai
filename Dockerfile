# API publicada do JUSTINO (só trechos). O banco do acervo NÃO entra na imagem: é baixado ao ligar (deploy/baixar_banco.py).
FROM python:3.12-slim
RUN useradd -m -u 1000 justino
WORKDIR /app
COPY deploy/requirements.txt /app/deploy/requirements.txt
RUN pip install --no-cache-dir -r /app/deploy/requirements.txt
COPY src /app/src
# Só os apelidos oficiais das leis (CDC, CLT...). Nunca copie config/ inteira: config/personality.md é privada.
COPY config/verificacao_federal.json config/normas_citadas.json /app/config/
COPY deploy/baixar_banco.py deploy/start.sh /app/deploy/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    JUSTINO_PRODUCAO=1 JUSTINO_LLM=none JUSTINO_DB=/tmp/justino/justino.db JUSTINO_FEEDBACK_DB=/tmp/justino/feedback.db
USER justino
EXPOSE 7860
CMD ["sh", "/app/deploy/start.sh"]
