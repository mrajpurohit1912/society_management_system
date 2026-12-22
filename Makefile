SHELL := /usr/bin/env bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help

BACKEND_DIR := backend
FRONTEND_DIR := frontend
DOCKER_COMPOSE ?= docker compose

PORT ?= 8000
WORKERS ?= 1
K6_SCRIPT := $(BACKEND_DIR)/scripts/load_test.js
IMAGE_NAME ?= society-backend:local

.PHONY: help \
	install install-backend install-frontend hooks-install hooks-run \
	up down down-v ps logs \
	dev-backend dev-frontend \
	migrate migrate-check migration seed \
	lint lint-fix format format-check typecheck test test-fast \
	frontend-lint frontend-typecheck frontend-build frontend-check \
	check docker-build \
	k6-smoke k6-baseline k6-stress

##@ General

help: ## Show this help message
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make \033[36m<target>\033[0m\n"} /^[a-zA-Z0-9_-]+:.*?##/ { printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST)

##@ Setup & Infrastructure

install: install-backend install-frontend ## Install backend and frontend dependencies

install-backend: ## Install locked backend dependencies via uv
	cd $(BACKEND_DIR) && uv sync --frozen

install-frontend: ## Install locked frontend dependencies via npm
	cd $(FRONTEND_DIR) && npm ci

hooks-install: ## Install Git pre-commit hooks
	cd $(BACKEND_DIR) && uv run pre-commit install --install-hooks

hooks-run: ## Run all pre-commit hooks across the repository
	cd $(BACKEND_DIR) && uv run pre-commit run --all-files

up: ## Start Postgres, Redis, and Jaeger containers
	$(DOCKER_COMPOSE) up -d

down: ## Stop and remove containers (preserves volumes)
	$(DOCKER_COMPOSE) down

down-v: ## Stop containers and WIPE volumes (clean DB reset)
	$(DOCKER_COMPOSE) down -v

ps: ## Show status of Docker Compose services
	$(DOCKER_COMPOSE) ps

logs: ## Tail Docker Compose service logs
	$(DOCKER_COMPOSE) logs -f

##@ Development

dev-backend: ## Run FastAPI dev server (override PORT=8000 WORKERS=1)
	cd $(BACKEND_DIR) && uv run uvicorn app.main:app --host 0.0.0.0 --port $(PORT) --workers $(WORKERS) $(if $(filter 1,$(WORKERS)),--reload,)

dev-frontend: ## Run Next.js dev server
	cd $(FRONTEND_DIR) && npm run dev

##@ Database & Seed

migrate: ## Apply latest Alembic migrations
	cd $(BACKEND_DIR) && uv run alembic upgrade head

migrate-check: ## Test Alembic round-trip (up -> down -> up)
	cd $(BACKEND_DIR) && uv run alembic upgrade head && uv run alembic downgrade base && uv run alembic upgrade head

migration: ## Create a new Alembic migration (usage: make migration MSG="add_foo")
	@test -n "$(MSG)" || (echo "Error: MSG is required. Usage: make migration MSG=\"describe_change\"" && exit 1)
	cd $(BACKEND_DIR) && uv run alembic revision --autogenerate -m "$(MSG)"

seed: ## Seed synthetic performance test data
	cd $(BACKEND_DIR) && uv run python -m scripts.seed_perf_data

##@ Quality & Tests (CI Parity)

lint: ## Run Ruff linter on backend
	cd $(BACKEND_DIR) && uv run ruff check app tests

lint-fix: ## Auto-fix safe Ruff lint issues on backend
	cd $(BACKEND_DIR) && uv run ruff check app tests --fix

format: ## Format backend code with Ruff
	cd $(BACKEND_DIR) && uv run ruff format app tests

format-check: ## Check backend formatting without modifying files
	cd $(BACKEND_DIR) && uv run ruff format --check app tests

typecheck: ## Run basedpyright type checker on backend
	cd $(BACKEND_DIR) && uv run basedpyright

test: ## Run backend pytest suite with coverage gate (>=80%)
	cd $(BACKEND_DIR) && uv run pytest

test-fast: ## Run backend pytest suite without coverage
	cd $(BACKEND_DIR) && uv run pytest --no-cov

frontend-lint: ## Run ESLint on frontend
	cd $(FRONTEND_DIR) && npm run lint

frontend-typecheck: ## Run TypeScript type check on frontend
	cd $(FRONTEND_DIR) && npx tsc --noEmit

frontend-build: ## Build Next.js production bundle
	cd $(FRONTEND_DIR) && npm run build

frontend-check: frontend-lint frontend-typecheck frontend-build ## Run all frontend CI checks

check: lint format-check typecheck test frontend-check ## Run all backend and frontend CI checks

##@ Docker

docker-build: ## Build backend production Docker image locally
	docker build -t $(IMAGE_NAME) -f $(BACKEND_DIR)/Dockerfile $(BACKEND_DIR)

##@ Performance (k6)

k6-smoke: ## Run 5-VU k6 smoke test (30s)
	k6 run --vus 5 --duration 30s $(K6_SCRIPT)

k6-baseline: ## Run 50-VU k6 baseline test (1m)
	k6 run --vus 50 --duration 1m $(K6_SCRIPT)

k6-stress: ## Run stepped k6 stress test (50 -> 150 -> 300 VUs)
	k6 run --stage 30s:50,1m:150,1m:300,30s:0 $(K6_SCRIPT)
