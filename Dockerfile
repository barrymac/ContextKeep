# ContextKeep V1.2 — MCP Memory Server + Kanban WebUI
# 2-stage build following docker-build-standards

# === Stage 1: Dependencies ===
FROM python:3.11-slim AS deps
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# === Stage 2: Production ===
FROM python:3.11-slim AS production
WORKDIR /app

# Non-root user
RUN addgroup --system ck && adduser --system --ingroup ck ck

# Copy installed packages from deps stage
COPY --from=deps /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=deps /usr/local/bin /usr/local/bin

# Copy application source
COPY --chown=ck:ck server.py webui.py ./
COPY --chown=ck:ck core/ core/
COPY --chown=ck:ck templates/ templates/
COPY --chown=ck:ck static/ static/

# Create data directory for SQLite persistence (memories + kanban.db)
RUN mkdir -p /app/data/memories && chown -R ck:ck /app/data

# Install wget for healthcheck (slim doesn't have it)
RUN apt-get update && apt-get install -y --no-install-recommends wget && \
    rm -rf /var/lib/apt/lists/*

USER ck

# MCP server (SSE) on 5100, WebUI on 5001
EXPOSE 5100 5001

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD wget -qO- http://localhost:5001/ || exit 1

# Entrypoint script runs both servers
COPY --chown=ck:ck docker-entrypoint.sh /app/docker-entrypoint.sh
CMD ["/bin/sh", "/app/docker-entrypoint.sh"]
