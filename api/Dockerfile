FROM python:3.12-slim AS base

WORKDIR /app

COPY modules/speech /modules/speech
COPY modules/local_llm /modules/local_llm
COPY modules/evaluation /modules/evaluation
COPY modules/questions /modules/questions
RUN pip install --no-cache-dir -e /modules/speech -e /modules/local_llm -e /modules/evaluation -e /modules/questions

COPY api/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY api /app

FROM base AS test
RUN pip install --no-cache-dir -r /app/requirements-dev.txt
RUN ["python", "-m", "pytest", "-v", "/app/tests"]

FROM base AS runtime
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
