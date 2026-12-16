# Aagah: one image serving the API and the installable web app.
#   docker build -t aagah .
#   docker run -p 8000:8000 --env-file .env -v aagah-data:/data aagah

FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
ARG AAGAH_COMMIT=dev
ENV AAGAH_COMMIT=$AAGAH_COMMIT
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    AAGAH_WEB_DIST=/app/web/dist AAGAH_DATABASE_URL=sqlite:////data/aagah.sqlite
WORKDIR /app
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt
COPY api/aagah_api api/aagah_api
COPY stub_server stub_server
COPY --from=web /web/dist web/dist
RUN useradd --create-home aagah && mkdir -p /data && chown aagah /data /app/api
USER aagah
VOLUME /data
WORKDIR /app/api
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=5)"
CMD ["uvicorn", "aagah_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
