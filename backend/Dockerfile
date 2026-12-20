FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-tam libseccomp2 libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libgobject-2.0-0 libffi8 shared-mime-info fonts-noto-core && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home aran
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

USER aran
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && python -m app.knowledge.ingest sync && exec uvicorn app.main:app --no-access-log --host 0.0.0.0 --port 8000"]
