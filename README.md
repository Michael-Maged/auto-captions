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
