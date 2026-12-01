# AI Content Intelligence Platform

BS AI final year project, ITU Lahore. Start with `CLAUDE.md`, then `progress.md`.

| Path | What |
|---|---|
| `apps/web` | Next.js app |
| `apps/api` | FastAPI app and Celery workers |
| `ml` | Plain Python ML package |
| `notebooks` | Experiments and training |
| `spikes` | Throwaway experiments that answer one question |
| `infra` | Docker Compose and env examples |
| `docs` | SRS, PRD, backend and frontend specs |

## Setup

You need Node 24, pnpm and [uv](https://docs.astral.sh/uv/).

```
pnpm install && pnpm dev                     # web, http://localhost:3000
uv sync && uv run fastapi dev apps/api/app/main.py   # api, http://localhost:8000
```

For Postgres and Redis, see `infra/README.md`.

### One-command local stack (Linux)

Install Node 24, pnpm, uv, Docker with Compose, FFmpeg, OpenSSL and Make, then run:

```bash
make dev
```

This installs locked dependencies (including video processing), starts Postgres and
Redis, applies migrations, and runs the web app, API, AI worker, video worker and
scheduler. On a fresh checkout it creates private `.env` and `infra/.env` files
with a random local database password, and copies the web env example to
`apps/web/.env.local`. Existing files are preserved. If only one backend env file
exists, supply the other with matching credentials before retrying. An existing
Postgres volume must use its original password.

The frontend defaults to mock data. For live features, configure service credentials
using `infra/.env.example` and `apps/web/.env.example`, and set
`NEXT_PUBLIC_USE_MOCKS=false` in `apps/web/.env.local`. Account setup is described in
`docs/manual-work.md`. Model downloads may occur on the first video job.

Ctrl+C stops the app and workers; database containers remain running. `make down`
stops those containers without deleting data. `make mock` runs just the mock web
app without Docker or FFmpeg. Run `make help` for available commands.

## Checks (the same ones CI runs)

```
pnpm lint && pnpm typecheck && pnpm test && pnpm build
pnpm test:e2e
uv run ruff check . && uv run ruff format --check . && uv run mypy apps/api ml && uv run pytest
```
