FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY scamshield ./scamshield
COPY tests/handwritten.csv ./tests/handwritten.csv
COPY scripts/fetch_public_data.py ./scripts/fetch_public_data.py
# Public real-chat data makes the model much calmer about ordinary messages; training still works if this fails.
RUN python scripts/fetch_public_data.py || true
# Train at build time so the image ships with a model. --no-gate: the CI job enforces the metric gate.
RUN python -m scamshield.train_baseline --no-gate
RUN useradd --create-home app && mkdir -p /app/data && chown -R app /app/data
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "scamshield.api:app", "--host", "0.0.0.0", "--port", "8000"]
