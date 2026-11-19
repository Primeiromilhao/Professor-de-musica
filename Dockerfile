# Plataforma HERMES + motor de dedilhados (PDF / foto / link -> PDF anotado)
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# corre sem privilégios de root
RUN useradd --create-home --uid 10001 hermes && chown -R hermes /app
USER hermes
ENV PORT=8000 DEDILHADO_PARALELO=2
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/api/saude',timeout=4)"
CMD ["sh", "-c", "python -m violin_annotator.server --host 0.0.0.0 --porta ${PORT}"]
