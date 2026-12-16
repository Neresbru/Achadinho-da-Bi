FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm test && npm run build

FROM python:3.14-slim AS server
WORKDIR /hub
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m hub && mkdir data && chown hub data
COPY backend/ backend/
COPY --from=ui /ui/dist frontend/dist
USER hub
EXPOSE 8080
CMD ["sh","-c","python -m backend.db && exec python -m uvicorn backend.main:app --host 0.0.0.0 --port 8080"]

FROM python:3.14-slim AS worker
WORKDIR /hub
RUN pip install "celery[redis]>=5.5,<6" httpx tzdata
COPY backend/ backend/
USER 65534

FROM server AS final
