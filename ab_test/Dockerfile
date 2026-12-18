# Routeur A/B. Contexte = racine du repo :
#   docker build -f ab_test/Dockerfile -t localhost:5001/ab-router:1.0.0 .
FROM python:3.12-slim
RUN pip install --no-cache-dir fastapi==0.142.2 uvicorn==0.54.0 httpx==0.28.1 \
      prometheus-client==0.24.1 pyyaml==6.0.3 numpy==2.5.3 pandas==2.3.3 \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ml \
    && install -d -o 10001 -g 10001 /data
WORKDIR /app
COPY dataset.yaml ./
COPY src/__init__.py src/dataset_config.py src/
COPY ab_test/__init__.py ab_test/core.py ab_test/store.py ab_test/router.py ab_test/experiment.yaml ab_test/
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 AB_DB=/data/ab.sqlite
USER 10001:10001
EXPOSE 8090
CMD ["python", "-m", "uvicorn", "ab_test.router:app", "--host", "0.0.0.0", "--port", "8090"]
