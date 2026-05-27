# M0 — Scaffolding Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring up the full container stack (postgres + redis + backend + worker) on the developer's Windows machine, with a working `/healthz` HTTP endpoint, a verified GPU + faster-whisper pipeline inside the worker container, and a React/Vite frontend skeleton that renders in the browser.

**Architecture:** One `docker-compose.yml` runs four services: postgres, redis, FastAPI backend, and a worker container (placeholder for M1's ARQ jobs — for M0 it just runs a GPU smoke check at boot, then idles). Backend and worker share one Docker image (CUDA base + ffmpeg + fonts + Python deps) with different commands. Frontend runs natively via Vite dev server (Windows file-watching through Docker volumes is unreliable).

**Tech Stack:** Python 3.11, FastAPI, pydantic-settings, pytest, httpx, faster-whisper (CUDA), Postgres 16, Redis 7, Node 20, React 18, Vite, TypeScript, Tailwind. Docker Desktop on Windows with WSL2 backend + NVIDIA Container Toolkit.

**Prereqs the developer must have installed (document in README):**
- Docker Desktop for Windows with WSL2 backend
- NVIDIA driver + NVIDIA Container Toolkit (so `docker run --gpus all` works)
- Node 20+ (for frontend dev)
- Python 3.11+ (optional — only for running backend natively outside Docker)

---

## File Structure

This milestone creates the following files. Later milestones add features within this structure rather than restructuring.

```
auto-captions/
├── README.md
├── .env.example
├── .gitignore                                (already exists, will extend)
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── pyproject.toml
│   └── app/
│       ├── __init__.py
│       ├── main.py                           # FastAPI app + /healthz
│       ├── config.py                         # pydantic-settings
│       └── healthcheck_gpu.py                # GPU + Whisper smoke test
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       └── test_healthz.py
└── frontend/
    ├── package.json
    ├── tsconfig.json
    ├── tsconfig.node.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        └── styles.css
```

Each file has one responsibility:
- `app/main.py` — wires FastAPI; the only place routes are mounted in M0
- `app/config.py` — env-driven settings; everything else imports `settings`
- `app/healthcheck_gpu.py` — single-purpose smoke test, runs standalone
- `tests/conftest.py` — shared fixtures (the FastAPI test client)
- Each route, when added in later milestones, gets its own module in `app/api/`

---

## Task 1: Repository top-level files

**Files:**
- Create: `README.md`
- Create: `.env.example`
- Modify: `.gitignore` (already exists with basics; extend)

- [ ] **Step 1: Extend `.gitignore`**

Replace the entire file with:

```
# Runtime data
data/
.superpowers/

# Secrets
.env

# Python
.venv/
__pycache__/
*.pyc
*.pyo
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Node / Vite
node_modules/
frontend/dist/

# Editor / OS
.DS_Store
.idea/
.vscode/
```

- [ ] **Step 2: Write `.env.example`**

```
# Postgres
POSTGRES_USER=autocaptions
POSTGRES_PASSWORD=autocaptions
POSTGRES_DB=autocaptions
POSTGRES_PORT=5432
DATABASE_URL=postgresql+asyncpg://autocaptions:autocaptions@postgres:5432/autocaptions

# Redis
REDIS_URL=redis://redis:6379/0

# Backend
BACKEND_PORT=8000
BACKEND_CORS_ORIGINS=http://localhost:5173

# Worker / Whisper
WHISPER_MODEL=large-v3
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=float16

# Storage
DATA_DIR=/data
PROJECT_TTL_HOURS=48
```

- [ ] **Step 3: Write `README.md`**

```markdown
# Auto Captions

Local-first web app that transcribes videos and burns stylized, multi-language
captions (English, Arabic, more). Runs entirely on your machine using your
NVIDIA GPU. No cloud, no API costs.

See `docs/superpowers/specs/2026-05-27-auto-captions-design.md` for the full design.

## Prerequisites

- Docker Desktop for Windows with WSL2 backend enabled
- NVIDIA GPU with up-to-date drivers
- NVIDIA Container Toolkit (so Docker can use the GPU). Verify with:
  `docker run --rm --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi`
- Node 20+ for frontend dev
- Python 3.11+ (optional — only for running backend tests outside Docker)

## First run

```
cp .env.example .env
docker compose up -d --build
```

Wait ~2 min for the worker image to build and the Whisper model to download
on first boot. Then:

- Backend health: `curl http://localhost:8000/healthz`
- Worker GPU log: `docker compose logs worker` (should print `GPU OK` line)
- Postgres: `localhost:5432` (user/pass from `.env`)
- Redis: `localhost:6379`

Frontend (run natively, not in Docker):

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.
```

- [ ] **Step 4: Commit**

```bash
git add README.md .env.example .gitignore
git commit -m "chore(m0): repo top-level files (README, env example, gitignore)"
```

---

## Task 2: Backend Python project + `/healthz` endpoint (TDD)

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py` (empty)
- Create: `backend/app/config.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/__init__.py` (empty)
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_healthz.py`

- [ ] **Step 1: Write `backend/pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "auto-captions-backend"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi==0.115.0",
    "uvicorn[standard]==0.30.6",
    "pydantic==2.9.2",
    "pydantic-settings==2.5.2",
    "faster-whisper==1.0.3",
]

[project.optional-dependencies]
dev = [
    "pytest==8.3.3",
    "pytest-asyncio==0.24.0",
    "httpx==0.27.2",
]

[tool.setuptools.packages.find]
include = ["app*"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 2: Write `backend/app/__init__.py`**

Create an empty file.

- [ ] **Step 3: Write `backend/app/config.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://autocaptions:autocaptions@postgres:5432/autocaptions"
    redis_url: str = "redis://redis:6379/0"
    backend_port: int = 8000
    backend_cors_origins: str = "http://localhost:5173"

    whisper_model: str = "large-v3"
    whisper_device: str = "cuda"
    whisper_compute_type: str = "float16"

    data_dir: str = "/data"
    project_ttl_hours: int = 48


settings = Settings()
```

- [ ] **Step 4: Write `backend/tests/__init__.py`**

Create an empty file.

- [ ] **Step 5: Write `backend/tests/conftest.py`**

```python
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

- [ ] **Step 6: Write the failing test in `backend/tests/test_healthz.py`**

```python
async def test_healthz_returns_ok(client):
    response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 7: Install deps and run test — expect failure**

From `backend/`:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
pytest -v
```

Expected: `ModuleNotFoundError: No module named 'app.main'` or `ImportError` —
because `app/main.py` does not exist yet.

- [ ] **Step 8: Implement `backend/app/main.py`**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

app = FastAPI(title="Auto Captions")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.backend_cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
```

- [ ] **Step 9: Run test — expect pass**

```bash
pytest -v
```

Expected: `1 passed`.

- [ ] **Step 10: Commit**

```bash
git add backend/pyproject.toml backend/app/ backend/tests/
git commit -m "feat(m0): backend FastAPI skeleton with /healthz"
```

---

## Task 3: Backend Dockerfile (CUDA + ffmpeg + fonts)

**Files:**
- Create: `backend/.dockerignore`
- Create: `backend/Dockerfile`

- [ ] **Step 1: Write `backend/.dockerignore`**

```
.venv/
__pycache__/
*.pyc
.pytest_cache/
tests/
```

- [ ] **Step 2: Write `backend/Dockerfile`**

```dockerfile
# CUDA + cuDNN runtime base (required for faster-whisper GPU)
FROM nvidia/cuda:12.2.0-cudnn8-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# System deps: Python 3.11, ffmpeg (with libass), fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
        software-properties-common ca-certificates curl \
    && add-apt-repository -y ppa:deadsnakes/ppa \
    && apt-get update && apt-get install -y --no-install-recommends \
        python3.11 python3.11-venv python3.11-dev python3-pip \
        ffmpeg \
        fonts-noto fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/*

RUN ln -sf /usr/bin/python3.11 /usr/bin/python && \
    ln -sf /usr/bin/python3.11 /usr/bin/python3

WORKDIR /app

# Copy project files (pyproject + app code) then install.
# Splitting deps from app code for cache efficiency requires a separate
# requirements file; we keep one source of truth (pyproject) and accept
# rebuilding deps when pyproject changes.
COPY pyproject.toml /app/pyproject.toml
COPY app /app/app
RUN pip install -e .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 3: Build the image**

From repo root:

```bash
docker build -t auto-captions-backend ./backend
```

Expected: completes successfully. First build takes ~5–10 min (CUDA base
image is ~3 GB and faster-whisper pulls CTranslate2).

- [ ] **Step 4: Smoke-test the image without GPU (CPU-only import works)**

```bash
docker run --rm auto-captions-backend python -c "import faster_whisper; import fastapi; print('imports ok')"
```

Expected: `imports ok`.

- [ ] **Step 5: Smoke-test the image with GPU**

```bash
docker run --rm --gpus all auto-captions-backend nvidia-smi
```

Expected: nvidia-smi prints the GPU info (the same as on the host). If this
fails, the NVIDIA Container Toolkit is not set up — fix that before
proceeding. README already links to the verification command.

- [ ] **Step 6: Commit**

```bash
git add backend/Dockerfile backend/.dockerignore
git commit -m "feat(m0): backend Dockerfile (CUDA 12.2 + ffmpeg + Noto fonts)"
```

---

## Task 4: GPU + Whisper healthcheck script

**Files:**
- Create: `backend/app/healthcheck_gpu.py`

This task does NOT use TDD. A mocked test of "Whisper loads on GPU" tests
nothing useful — the point is to actually load Whisper on the actual GPU.
We treat it as a documented manual integration smoke test that runs at
worker container boot in Task 6.

- [ ] **Step 1: Write `backend/app/healthcheck_gpu.py`**

```python
"""Smoke test: confirms CUDA is visible and faster-whisper can load on GPU.

Run inside the worker container at boot. Exits 0 on success, 1 on failure.
Prints a single-line "GPU OK" / "GPU FAIL: <reason>" so it is easy to grep
in docker logs.
"""

import sys

from faster_whisper import WhisperModel

from app.config import settings


def main() -> int:
    try:
        model = WhisperModel(
            "tiny",
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
        del model
        print("GPU OK")
        return 0
    except Exception as exc:
        print(f"GPU FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
```

We use the `tiny` model (~75 MB) so first-run download is fast. The real
`large-v3` model (~3 GB) downloads on demand in M1 when transcription
runs.

- [ ] **Step 2: Manual smoke test the script via Docker with GPU**

```bash
docker run --rm --gpus all auto-captions-backend python -m app.healthcheck_gpu
```

Expected: prints `GPU OK` and exits 0. First run downloads the `tiny`
model (~75 MB, takes ~30 s on a typical connection).

If you see `GPU FAIL`, the most likely causes:
- Container toolkit not installed → fix per README link
- WSL2 not using the NVIDIA driver → restart Docker Desktop
- Wrong `WHISPER_COMPUTE_TYPE` for your GPU (older cards may need `int8_float16`)

- [ ] **Step 3: Commit**

```bash
git add backend/app/healthcheck_gpu.py
git commit -m "feat(m0): GPU + faster-whisper smoke healthcheck script"
```

---

## Task 5: Frontend Vite + React + TS scaffold

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.node.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/styles.css`

- [ ] **Step 1: Write `frontend/package.json`**

```json
{
  "name": "auto-captions-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1"
  },
  "devDependencies": {
    "@types/react": "^18.3.10",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.1",
    "typescript": "^5.6.2",
    "vite": "^5.4.8"
  }
}
```

- [ ] **Step 2: Write `frontend/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "skipLibCheck": true,
    "esModuleInterop": true,
    "allowSyntheticDefaultImports": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true
  },
  "include": ["src"],
  "references": [{ "path": "./tsconfig.node.json" }]
}
```

- [ ] **Step 3: Write `frontend/tsconfig.node.json`**

```json
{
  "compilerOptions": {
    "composite": true,
    "skipLibCheck": true,
    "module": "ESNext",
    "moduleResolution": "bundler",
    "allowSyntheticDefaultImports": true,
    "strict": true
  },
  "include": ["vite.config.ts"]
}
```

- [ ] **Step 4: Write `frontend/vite.config.ts`**

```typescript
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/healthz": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
});
```

- [ ] **Step 5: Write `frontend/index.html`**

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Auto Captions</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 6: Write `frontend/src/styles.css`**

```css
:root { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; color-scheme: dark; }
body { margin: 0; background: #111; color: #eee; }
main { padding: 2rem; max-width: 720px; margin: 0 auto; }
.status-ok { color: #4ade80; }
.status-bad { color: #f87171; }
```

- [ ] **Step 7: Write `frontend/src/main.tsx`**

```typescript
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
```

- [ ] **Step 8: Write `frontend/src/App.tsx`**

```typescript
import { useEffect, useState } from "react";

type Health = { ok: boolean; detail: string };

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    fetch("/healthz")
      .then(async (r) => setHealth({ ok: r.ok, detail: await r.text() }))
      .catch((e) => setHealth({ ok: false, detail: String(e) }));
  }, []);

  return (
    <main>
      <h1>Auto Captions</h1>
      <p>Frontend scaffold is up.</p>
      <p>
        Backend:{" "}
        {health === null ? (
          <span>checking…</span>
        ) : health.ok ? (
          <span className="status-ok">OK — {health.detail}</span>
        ) : (
          <span className="status-bad">DOWN — {health.detail}</span>
        )}
      </p>
    </main>
  );
}
```

Both `/api/*` and `/healthz` are proxied to the backend (see `vite.config.ts`).

- [ ] **Step 9: Install deps and smoke-test the build**

From `frontend/`:

```bash
npm install
npm run build
```

Expected: both commands complete with no errors. `dist/` is created.

- [ ] **Step 10: Commit**

```bash
git add frontend/package.json frontend/tsconfig*.json frontend/vite.config.ts \
        frontend/index.html frontend/src/
git commit -m "feat(m0): frontend Vite + React + TS scaffold"
```

Do NOT commit `frontend/node_modules/` or `frontend/dist/` — both are in
`.gitignore`.

---

## Task 6: docker-compose.yml + full-stack smoke test

**Files:**
- Create: `docker-compose.yml`

- [ ] **Step 1: Write `docker-compose.yml`**

```yaml
services:
  postgres:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    ports:
      - "${POSTGRES_PORT}:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER}"]
      interval: 5s
      timeout: 3s
      retries: 10

  redis:
    image: redis:7-alpine
    restart: unless-stopped
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  backend:
    build:
      context: ./backend
    restart: unless-stopped
    env_file: .env
    ports:
      - "${BACKEND_PORT}:8000"
    volumes:
      - ./data:/data
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_healthy }

  worker:
    build:
      context: ./backend
    restart: unless-stopped
    env_file: .env
    volumes:
      - ./data:/data
      - whisper_models:/root/.cache/huggingface
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
    depends_on:
      postgres: { condition: service_healthy }
      redis: { condition: service_healthy }
    # M0: just run the GPU healthcheck, then idle. M1 replaces this with `arq`.
    command: ["sh", "-c", "python -m app.healthcheck_gpu && tail -f /dev/null"]

volumes:
  postgres_data:
  whisper_models:
```

- [ ] **Step 2: Create the `.env` file**

```bash
cp .env.example .env
```

(`.env` is gitignored — do not commit it.)

- [ ] **Step 3: Bring the stack up**

```bash
docker compose up -d --build
```

Expected: all four services start. First run takes ~5–10 min for the
backend image build. Subsequent runs are seconds.

- [ ] **Step 4: Verify postgres is healthy**

```bash
docker compose ps
```

Expected: `postgres` shows `(healthy)`, `redis` shows `(healthy)`,
`backend` and `worker` show `running`.

- [ ] **Step 5: Verify backend `/healthz`**

```bash
curl http://localhost:8000/healthz
```

Expected: `{"status":"ok"}`.

- [ ] **Step 6: Verify worker GPU smoke test passed**

```bash
docker compose logs worker
```

Expected: log contains `GPU OK`. If it shows `GPU FAIL`, see the troubleshooting
note in Task 4 Step 2.

- [ ] **Step 7: Verify frontend connects to backend**

In a second terminal:

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173`. Expected: page shows
"Backend: OK — {"status":"ok"}" in green.

- [ ] **Step 8: Tear down to confirm a clean shutdown**

```bash
docker compose down
```

Expected: all four containers stop cleanly. Volumes (`postgres_data`,
`whisper_models`) persist — that is intentional.

- [ ] **Step 9: Commit**

```bash
git add docker-compose.yml
git commit -m "feat(m0): docker-compose stack (postgres, redis, backend, worker)"
```

---

## M0 acceptance criteria (verify before moving on to M1)

- [ ] `docker compose up -d --build` brings up all four services
- [ ] `docker compose ps` shows `postgres` and `redis` `(healthy)`
- [ ] `curl http://localhost:8000/healthz` returns `{"status":"ok"}`
- [ ] `docker compose logs worker` contains `GPU OK`
- [ ] `cd frontend && npm run dev` then `http://localhost:5173` shows the
      green "Backend: OK" status
- [ ] `cd backend && pytest -v` passes (one test, `test_healthz_returns_ok`)
- [ ] `docker compose down` then `docker compose up -d` works without
      requiring a rebuild — confirms state survives restart

When all boxes are checked, M0 is done. Open the next plan (M1 — upload +
transcribe end-to-end) and continue.
