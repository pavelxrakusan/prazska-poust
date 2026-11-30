# Vývojové prostředí Pražské pouště: Python + Playwright + Chromium + Node (ESLint) + Pillow (porovnání snímků).
FROM python:3.12-slim
# libatomic1 potřebuje node driver Playwrightu (ve slim image chybí), nodejs/npm pro ESLint (tests/lint.py)
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 nodejs npm \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir playwright pillow \
 && python -m playwright install --with-deps chromium
WORKDIR /work
LABEL project=prazska-poust
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
