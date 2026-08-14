FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY solana_bot ./solana_bot
COPY solana_bot.py config.yaml ./

RUN mkdir -p /app/data
VOLUME ["/app/data"]

CMD ["python", "-m", "solana_bot"]
