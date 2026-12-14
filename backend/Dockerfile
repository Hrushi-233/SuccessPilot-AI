FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 DATA_DIR=/var/lib/successpilot
WORKDIR /workspace
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements*.txt backend/
RUN pip install --no-cache-dir -r backend/requirements-rag.txt
COPY backend backend
COPY scripts scripts
COPY evaluations evaluations
COPY data data
COPY mcp_server mcp_server
COPY alembic.ini .
COPY --from=ui /ui/dist frontend/dist
CMD ["sh","-c","python -m alembic upgrade head && python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
