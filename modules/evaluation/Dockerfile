FROM python:3.12-slim

WORKDIR /src
COPY modules/local_llm /modules/local_llm
COPY modules/evaluation /src
RUN pip install --no-cache-dir -e /modules/local_llm ".[test]"
RUN pytest -q /modules/local_llm/tests /src/tests

CMD ["pytest", "-q"]
