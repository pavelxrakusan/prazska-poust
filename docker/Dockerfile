# Testovací prostředí Pražské pouště: Python + Playwright + Chromium.
FROM python:3.12-slim
# libatomic1 potřebuje node driver Playwrightu (ve slim image chybí)
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir playwright \
 && python -m playwright install --with-deps chromium
WORKDIR /work
LABEL project=prazska-poust
EXPOSE 8000
CMD ["python", "tests/smoke.py"]
