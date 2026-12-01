.DEFAULT_GOAL := dev
SHELL := /bin/bash

.PHONY: dev mock down help

dev: ## Install dependencies and run the complete local stack
	bash scripts/dev.sh

mock: ## Run only the frontend with mock data
	pnpm install --frozen-lockfile
	NEXT_PUBLIC_USE_MOCKS=true pnpm dev

down: ## Stop local Postgres and Redis, keeping their data
	docker compose -f infra/docker-compose.yml down

help: ## Show available commands
	@awk 'BEGIN {FS = ":.*## "} /^[a-z]+:.*## / {printf "make %-8s %s\n", $$1, $$2}' Makefile
