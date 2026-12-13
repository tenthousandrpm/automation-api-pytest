.DEFAULT_GOAL := help
.PHONY: help setup up down reset test smoke lint format

help: ## Show the available commands
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-8s %s\n", $$1, $$2}'

setup: ## Fetch the Backend and the Official Spec, and install dependencies
	git submodule update --init backend
	git -C backend submodule update --init --depth 1 realworld
	uv sync

up: ## Start the Backend and wait until it is ready
	docker compose up --build --detach --wait

down: ## Stop the Backend and keep its data
	docker compose down

reset: ## Delete the Backend's data and start it again
	docker compose down --volumes
	$(MAKE) up

test: ## Run every test
	uv run pytest

smoke: ## Run only the smoke tests
	uv run pytest -m smoke

lint: ## Check lint rules, formatting and types
	uv run ruff check
	uv run ruff format --check
	uv run mypy

format: ## Fix lint problems and format the code
	uv run ruff check --fix
	uv run ruff format
