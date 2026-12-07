# Build from the repository root:  docker build -f backend/Dockerfile -t agrisetu-backend .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv/ml/src AGRISETU_ML_ROOT=/srv/ml UPLOAD_DIR=/srv/uploads
WORKDIR /srv/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# AI engine: code, trained models and the raw data needed at inference time (IMD normals, etc.)
COPY ml/src /srv/ml/src
COPY ml/models /srv/ml/models
COPY ml/reports /srv/ml/reports
COPY ml/datasets/raw /srv/ml/datasets/raw
COPY ml/datasets/reference /srv/ml/datasets/reference
COPY backend/app ./app
COPY backend/scripts ./scripts

RUN useradd --create-home appuser && mkdir -p /srv/uploads && chown -R appuser /srv
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
