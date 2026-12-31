# Runs the tests, so that `make test` doesn't need uv. The repo is mounted at /work.
FROM ghcr.io/astral-sh/uv:0.13.15-python3.13-trixie-slim

# Outside /work, so that it doesn't mix with the .venv of someone who uses uv directly.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /work
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-cache

# The tests run as the user who started them, who has no home folder here.
ENV HOME=/tmp PATH="/opt/venv/bin:$PATH"
