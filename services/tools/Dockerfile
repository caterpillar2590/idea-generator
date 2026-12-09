FROM python:3.12-slim AS build
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
RUN useradd -m app
WORKDIR /app
COPY --from=build /install /usr/local
COPY src/ ./src/

ENV TOOLS_CONFIG=/config/tools.json
USER app
EXPOSE 8000
CMD ["uvicorn", "--factory", "src.main:app_factory", "--host", "0.0.0.0", "--port", "8000"]
