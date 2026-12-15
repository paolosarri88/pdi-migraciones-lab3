FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PDI_DATA_DIR=/tmp/pdi-data
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-spa && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home portal
COPY app.py persistence.py workflow.py document_rules.py document_ai.py portal_v4.py portal_v5.py portal_v6.py portal_v7.py demo_characters.py admin_metrics.py citizen_access.py citizen_assistant.py support.py vigencia_rm.py document_reading.py document_fields.py identity_comparison.py presencial_flow.py face_match.py viajes.py outbound.py admin_impact.py admin_portal.py ./
COPY tools ./tools
COPY models ./models
COPY static ./static
COPY prompts ./prompts
COPY knowledge ./knowledge
USER portal
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 120 app:app"]
