FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Primero las dependencias, para que cambiar el código no las reinstale.
COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install --no-cache-dir . && rm -rf app

COPY app ./app
COPY sample_data ./sample_data
RUN pip install --no-cache-dir --no-deps -e .

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# Carga los datos de ejemplo si la base está vacía y levanta la API.
CMD ["sh", "-c", "python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
