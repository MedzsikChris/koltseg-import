FROM python:3.12.16-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir --no-deps -r requirements.txt \
    && python -m pip check \
    && mkdir -p /data \
    && touch /data/.keep \
    && chown -R 10001:10001 /data

COPY main.py db.py csv_import.py ./

USER 10001:10001
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]