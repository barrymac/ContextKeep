# Plan: ContextKeep V1.2 Docker Build, Push & K8s Test Deploy

## Objective
Build a container image for the ContextKeep V1.2 fork (with Kanban/TaskManager features), push to `reg.coining.it`, and deploy to a `contextkeep-test` namespace in K8s for validation.

## Context
- **Project**: ContextKeep V1.2 fork at `/home/orangepi/src/ai/ContextKeep`
- **Build machine**: aarch64 (ARM64) — OrangePi
- **Target architecture**: linux/amd64 (x86_64) — K8s cluster is x86_64, MUST cross-build
- **Registry**: `reg.coining.it` (confirmed in `dev-ops_active_endpoints`)
- **Image name**: `reg.coining.it/contextkeep-v2:0.1.0` + `:latest`
- **Standards**: Follow `docker-build-standards` from ContextKeep (key: `docker-build-standards`)
- **Production ContextKeep**: Runs at `192.168.10.171:5100` as systemd — this is a SEPARATE test deployment
- **Existing buildx builder**: `multiarch` — already running with linux/amd64 + linux/arm64 support. USE THIS, do NOT create a new one.

## Key Features Being Containerized
1. **MCP Server** (server.py) — FastMCP, SSE transport on port 5100
2. **WebUI** (webui.py) — Flask, port 5001, includes Kanban board at `/job-board`
3. **TaskManager** (core/task_manager.py) — SQLite Kanban with 6 columns
4. **Snippet Search** — `search_snippets` MCP tool

## Dependencies
- `requirements.txt` has: `flask`, `fastmcp`
- Python 3.11+
- SQLite (built into Python)

---

## Task 1: Create Dockerfile

Create `/home/orangepi/src/ai/ContextKeep/Dockerfile` — 2-stage Python build.

```dockerfile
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
```

## Task 2: Create docker-entrypoint.sh

Create `/home/orangepi/src/ai/ContextKeep/docker-entrypoint.sh` — runs both servers.

```sh
#!/bin/sh
# ContextKeep V1.2 — Run MCP Server (SSE) + WebUI concurrently
# MCP on :5100, WebUI on :5001

echo "Starting ContextKeep V1.2..."
echo "   MCP Server (SSE): http://0.0.0.0:5100"
echo "   WebUI + Kanban:   http://0.0.0.0:5001"

# Start MCP server in background
python server.py --transport sse --host 0.0.0.0 --port 5100 &
MCP_PID=$!

# Start WebUI in foreground (Flask)
python webui.py &
WEBUI_PID=$!

# Trap signals for graceful shutdown
trap "kill $MCP_PID $WEBUI_PID 2>/dev/null; exit 0" TERM INT

# Wait for either to exit
wait -n $MCP_PID $WEBUI_PID
EXIT_CODE=$?

# If one died, kill the other
kill $MCP_PID $WEBUI_PID 2>/dev/null
exit $EXIT_CODE
```

Make executable: `chmod +x docker-entrypoint.sh`

## Task 3: Create .dockerignore

Create `/home/orangepi/src/ai/ContextKeep/.dockerignore`:

```
.git
.gitignore
.gitattributes
.agents
.sisyphus/
venv/
__pycache__/
*.pyc
*.pyo
*.pyd
.pytest_cache/
.mypy_cache/
data/
logs/
.idea/
.vscode/
*.swp
*.swo
*~
.DS_Store
Thumbs.db
.env
.env.*
*.log
Dockerfile*
docker-compose*.yml
.dockerignore
docs/
*.md
!README.md
*.png
*.jpg
*.jpeg
agents-profiles-images/
assets/
config
push-to-server.sh
sync-from-server.sh
connect-webui.sh
start-local-webui.sh
install_services.sh
install.py
check_timezone.py
store_mem_cli.py
contextkeep-server.service
contextkeep-webui.service
mcp_config*.json
tests/
```

## Task 4: Fix webui.py for production

The WebUI runs with `debug=True` — must disable in container. Change the `__main__` block in `webui.py` (lines 298-302):

**Replace:**
```python
if __name__ == '__main__':
    print("🌐 Starting ContextKeep V1.2 WebUI...")
    print("📍 Access at: http://localhost:5001")
    print("📋 Kanban Board: http://localhost:5001/job-board")
    app.run(host='0.0.0.0', port=5001, debug=True)
```

**With:**
```python
if __name__ == '__main__':
    import os
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    port = int(os.environ.get('WEBUI_PORT', '5001'))
    print(f"Starting ContextKeep V1.2 WebUI on port {port}...")
    print(f"   Kanban Board: http://localhost:{port}/job-board")
    app.run(host='0.0.0.0', port=port, debug=debug)
```

## Task 5: Build and push (cross-arch)

**CRITICAL: This machine is aarch64 but K8s cluster is x86_64. Must use `docker buildx` for cross-arch build.**

```bash
# Use existing multiarch builder (already running, confirmed)
docker buildx use multiarch

# Build for linux/amd64 and push in one step (buildx can't --load cross-arch, must --push)
docker buildx build --platform linux/amd64 \
    -t reg.coining.it/contextkeep-v2:0.1.0 \
    -t reg.coining.it/contextkeep-v2:latest \
    --push .
```

Note: `--push` is required because `--load` doesn't work for cross-platform builds. The image goes directly to the registry.

## Task 6: Deploy to K8s test namespace

Create a minimal K8s manifest and deploy. File: `/home/orangepi/src/ai/ContextKeep/k8s-test-deployment.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: contextkeep-test
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: contextkeep-data
  namespace: contextkeep-test
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: contextkeep-v2
  namespace: contextkeep-test
  labels:
    app: contextkeep-v2
spec:
  replicas: 1
  selector:
    matchLabels:
      app: contextkeep-v2
  template:
    metadata:
      labels:
        app: contextkeep-v2
    spec:
      containers:
        - name: contextkeep
          image: reg.coining.it/contextkeep-v2:0.1.0
          ports:
            - containerPort: 5100
              name: mcp
            - containerPort: 5001
              name: webui
          volumeMounts:
            - name: data
              mountPath: /app/data
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          livenessProbe:
            httpGet:
              path: /
              port: 5001
            initialDelaySeconds: 15
            periodSeconds: 30
          readinessProbe:
            httpGet:
              path: /
              port: 5001
            initialDelaySeconds: 10
            periodSeconds: 10
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: contextkeep-data
---
apiVersion: v1
kind: Service
metadata:
  name: contextkeep-v2
  namespace: contextkeep-test
spec:
  type: LoadBalancer
  selector:
    app: contextkeep-v2
  ports:
    - name: mcp
      port: 5100
      targetPort: 5100
    - name: webui
      port: 5001
      targetPort: 5001
```

Deploy:
```bash
kubectl apply -f k8s-test-deployment.yaml
```

## Task 7: Verify in K8s

```bash
# Watch pod come up
kubectl get pods -n contextkeep-test -w

# Once running, get the LoadBalancer IP
kubectl get svc -n contextkeep-test

# Test endpoints (replace IP)
curl http://<LB_IP>:5001/           # WebUI
curl http://<LB_IP>:5001/job-board  # Kanban board
curl http://<LB_IP>:5100/mcp        # MCP endpoint

# Check logs
kubectl logs -n contextkeep-test deployment/contextkeep-v2

# Check healthcheck
kubectl describe pod -n contextkeep-test -l app=contextkeep-v2
```

## Verification Criteria
- [ ] Image builds without errors
- [ ] Image pushes to `reg.coining.it/contextkeep-v2`
- [ ] Pod comes up healthy in contextkeep-test namespace
- [ ] Both ports respond (5100 MCP, 5001 WebUI)
- [ ] Kanban board loads at `/job-board`
- [ ] Non-root user (ck) inside container
- [ ] Liveness/readiness probes pass
- [ ] Data persists in PVC

## What NOT To Do
- Do NOT touch production ContextKeep at `192.168.10.171`
- Do NOT build a local ARM test image — only build amd64 for K8s
- Do NOT modify the `config` file (it's an SSH config, not app config)
- Do NOT create any buildx builders — use the existing `multiarch` builder
