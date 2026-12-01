FROM python:3.12-slim

WORKDIR /src
COPY . /src
RUN pip install --no-cache-dir ".[test]"
RUN pytest -q

CMD ["pytest", "-q"]
