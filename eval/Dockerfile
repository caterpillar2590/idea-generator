FROM python:3.12-slim AS build
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
RUN useradd -m app
WORKDIR /app
COPY --from=build /install /usr/local
COPY retrieval_cases.json test_retrieval.py ./
USER app
CMD ["python", "-m", "pytest", "-q", "/app/test_retrieval.py"]
