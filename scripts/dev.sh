#!/usr/bin/env bash
# Linux development supervisor: one process group per service for reliable shutdown.
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

for tool in node pnpm uv docker ffmpeg setsid openssl; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "Missing prerequisite: $tool. Install it, then run make dev again." >&2
        exit 1
    fi
done
docker compose version >/dev/null
docker info >/dev/null

# Only bootstrap a fresh checkout. Never replace existing credentials or guess a
# password for a database that may already contain data.
if [[ ! -e .env && ! -e infra/.env ]]; then
    password=$(openssl rand -hex 24)
    (
        umask 077
        printf 'POSTGRES_USER=fyp\nPOSTGRES_PASSWORD=%s\nPOSTGRES_DB=fyp\n' "$password" > infra/.env
        printf 'DATABASE_URL=postgresql+asyncpg://fyp:%s@localhost:5432/fyp\nREDIS_URL=redis://localhost:6379/0\n' "$password" > .env
    )
    unset password
    echo 'Created private local database settings in .env and infra/.env.'
elif [[ ! -f .env || ! -f infra/.env ]]; then
    echo 'Existing configuration found. Supply both .env and infra/.env with matching database settings; see infra/README.md.' >&2
    exit 1
fi

if [[ ! -e apps/web/.env.local ]]; then
    (umask 077; cp apps/web/.env.example apps/web/.env.local)
fi

pnpm install --frozen-lockfile
uv sync --locked --group video --group nlp
# Validate required settings before starting containers. Settings also respects
# environment overrides; secrets are never printed.
PYTHONPATH=apps/api:. uv run --no-sync python -c \
    'from app.core.settings import get_settings; s = get_settings(); assert s.database_url and s.redis_url, "Set DATABASE_URL and REDIS_URL in .env"'
docker compose -f infra/docker-compose.yml up -d --wait
uv run --no-sync alembic -c apps/api/alembic.ini upgrade head

pids=()
cleanup() {
    trap - EXIT INT TERM
    for pid in "${pids[@]}"; do
        kill -TERM -- "-$pid" 2>/dev/null || true
    done
    # Give services time to exit, then stop any remaining children.
    for _ in {1..5}; do
        sleep 1
        alive=false
        for pid in "${pids[@]}"; do
            if kill -0 -- "-$pid" 2>/dev/null; then alive=true; fi
        done
        if [[ "$alive" == false ]]; then break; fi
    done
    for pid in "${pids[@]}"; do
        kill -KILL -- "-$pid" 2>/dev/null || true
    done
    wait || true
    echo 'App services stopped. Postgres and Redis remain running; use make down to stop them.'
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

start() {
    echo "Starting $1"
    shift
    setsid "$@" &
    pids+=("$!")
}

export PYTHONPATH=apps/api:.
start API uv run --no-sync fastapi dev apps/api/app/main.py
start frontend pnpm dev
start AI-worker uv run --no-sync celery -A app.workers.celery_app worker --queues default,ai --hostname 'ai@%h' -l info
start video-worker uv run --no-sync celery -A app.workers.celery_app worker --queues video --concurrency 1 --hostname 'video@%h' -l info
start scheduler uv run --no-sync celery -A app.workers.celery_app beat -l info --schedule /tmp/fyp-celerybeat

echo 'Starting web: http://localhost:3000 | API docs: http://localhost:8000/docs'
echo 'Press Ctrl+C to stop the app and workers. External integrations need credentials; frontend defaults to mocks.'
status=0
wait -n "${pids[@]}" || status=$?
echo 'A service exited; stopping the other app services.' >&2
if [[ "$status" -eq 0 ]]; then status=1; fi
exit "$status"
