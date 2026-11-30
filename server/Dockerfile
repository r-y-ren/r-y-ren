FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    ASSETS_DIR=/app/assets

WORKDIR /app

RUN addgroup -S observatory && adduser -S observatory -G observatory

COPY assets/scenes /app/assets/scenes
COPY server/app.py /app/server/app.py

USER observatory

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/healthz >/dev/null 2>&1 || exit 1

CMD ["python3", "/app/server/app.py"]
