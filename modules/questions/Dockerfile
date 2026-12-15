FROM python:3.12-slim

WORKDIR /src
COPY modules/local_llm /modules/local_llm
COPY modules/questions /src
RUN pip install --no-cache-dir -e /modules/local_llm ".[test]"
RUN pytest -q

CMD ["pytest", "-q"]
