FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/shared

WORKDIR /app
COPY inventory-service/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY shared /app/shared
COPY inventory-service /app

RUN chmod +x /app/shared/entrypoint.sh
EXPOSE 8000
CMD ["sh", "/app/shared/entrypoint.sh"]
