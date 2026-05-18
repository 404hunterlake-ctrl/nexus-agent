# =============================================================================
# NEXUS Multi-AI Agent Platform — Makefile
# =============================================================================
# Build, run, and manage all NEXUS services
#
# Usage:
#   make dev          Start all services in development mode
#   make build        Build all Docker images
#   make up           Start all services via Docker Compose
#   make down         Stop all services
#   make logs         Follow all service logs
#   make clean        Remove build artifacts and volumes
# =============================================================================

.PHONY: help dev build up down logs clean test lint \
        build-core build-swarms build-ai build-frontend \
        dev-core dev-swarms dev-ai dev-frontend \
        core swarms ai frontend

# ---- Docker Compose ----
DC = docker compose
DC_BUILD = $(DC) build
DC_UP = $(DC) up -d
DC_DOWN = $(DC) down
DC_LOGS = $(DC) logs -f

# ---- Colors ----
BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[0;33m
NC := \033[0m

# =============================================================================
# Help
# =============================================================================

help: ## Show this help
	@echo "$(BLUE)NEXUS — Multi-AI Agent Platform$(NC)"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-18s$(NC) %s\n", $$1, $$2}'

# =============================================================================
# Development (Local)
# =============================================================================

dev: ## Start all services in development mode
	@echo "$(BLUE)Starting NEXUS in development mode...$(NC)"
	@make dev-core & make dev-swarms & make dev-ai & make dev-frontend & wait

dev-core: ## Start Rust core service
	@echo "$(GREEN)Starting NEXUS Core (Rust)...$(NC)"
	cd core && RUST_LOG=nexus_core=info,tower_http=info cargo run

dev-swarms: ## Start Go swarms service
	@echo "$(GREEN)Starting NEXUS Swarms (Go)...$(NC)"
	cd swarms && go run ./cmd/main.go

dev-ai: ## Start Python AI service
	@echo "$(GREEN)Starting NEXUS AI (Python)...$(NC)"
	cd ai && python -m nexus_ai

dev-frontend: ## Start Next.js frontend
	@echo "$(GREEN)Starting NEXUS Frontend (Next.js)...$(NC)"
	cd frontend && bun install && bun run dev

# =============================================================================
# Docker Build
# =============================================================================

build: ## Build all Docker images
	@echo "$(BLUE)Building all NEXUS Docker images...$(NC)"
	$(DC_BUILD) --no-cache

build-core: ## Build core Docker image
	$(DC_BUILD) nexus-core

build-swarms: ## Build swarms Docker image
	$(DC_BUILD) nexus-swarms

build-ai: ## Build AI Docker image
	$(DC_BUILD) nexus-ai

build-frontend: ## Build frontend Docker image
	$(DC_BUILD) nexus-frontend

# =============================================================================
# Docker Operations
# =============================================================================

up: ## Start all services via Docker Compose
	@echo "$(BLUE)Starting NEXUS services...$(NC)"
	$(DC_UP)
	@echo "$(GREEN)All services started. UI at http://localhost:3000$(NC)"

down: ## Stop all services
	@echo "$(YELLOW)Stopping NEXUS services...$(NC)"
	$(DC_DOWN)

restart: ## Restart all services
	$(DC_DOWN) && $(DC_UP)

logs: ## Follow all service logs
	$(DC_LOGS)

logs-core: ## Follow core logs
	$(DC_LOGS) nexus-core

logs-swarms: ## Follow swarms logs
	$(DC_LOGS) nexus-swarms

logs-ai: ## Follow AI logs
	$(DC_LOGS) nexus-ai

logs-frontend: ## Follow frontend logs
	$(DC_LOGS) nexus-frontend

ps: ## List running services
	$(DC) ps

# =============================================================================
# Individual Service Access
# =============================================================================

core: ## Attach to core container
	$(DC) exec nexus-core /bin/bash

swarms: ## Attach to swarms container
	$(DC) exec nexus-swarms /bin/sh

ai: ## Attach to AI container
	$(DC) exec nexus-ai /bin/bash

frontend: ## Attach to frontend container
	$(DC) exec nexus-frontend /bin/sh

# =============================================================================
# Testing & Linting
# =============================================================================

test: ## Run all tests
	@echo "$(BLUE)Running all tests...$(NC)"
	cd core && cargo test
	cd swarms && go test ./...
	cd ai && python -m pytest
	cd frontend && bun run lint

lint: ## Run linters on all services
	@echo "$(BLUE)Running linters...$(NC)"
	cd core && cargo clippy -- -D warnings
	cd swarms && go vet ./...
	cd ai && ruff check .
	cd frontend && bun run lint

# =============================================================================
# Cleanup
# =============================================================================

clean: ## Remove build artifacts and Docker volumes
	@echo "$(YELLOW)Cleaning NEXUS artifacts...$(NC)"
	cd core && cargo clean
	cd frontend && rm -rf .next node_modules
	$(DC_DOWN) -v
	@echo "$(GREEN)Clean complete.$(NC)"

clean-docker: ## Remove all NEXUS Docker images and volumes
	@echo "$(YELLOW)Removing NEXUS Docker images and volumes...$(NC)"
	$(DC_DOWN) -v --rmi all
	@echo "$(GREEN)Docker cleanup complete.$(NC)"

# =============================================================================
# Database
# =============================================================================

db-reset: ## Reset the core database
	@echo "$(YELLOW)Resetting NEXUS database...$(NC)"
	$(DC) exec nexus-core rm -f /data/nexus/core.db
	$(DC) restart nexus-core
	@echo "$(GREEN)Database reset complete.$(NC)"

# =============================================================================
# Health Checks
# =============================================================================

health: ## Check health of all services
	@echo "$(BLUE)Checking NEXUS service health...$(NC)"
	@curl -sf http://localhost:7000/health && echo " Core: $(GREEN)OK$(NC)" || echo " Core: $(YELLOW)UNREACHABLE$(NC)"
	@curl -sf http://localhost:7001/health && echo " Swarms: $(GREEN)OK$(NC)" || echo " Swarms: $(YELLOW)UNREACHABLE$(NC)"
	@curl -sf http://localhost:7002/health && echo " AI: $(GREEN)OK$(NC)" || echo " AI: $(YELLOW)UNREACHABLE$(NC)"
	@curl -sf http://localhost:3000/ && echo " Frontend: $(GREEN)OK$(NC)" || echo " Frontend: $(YELLOW)UNREACHABLE$(NC)"
