set dotenv-load

default:
    @just --list

setup:
    uv sync

run:
    uv run uvicorn olcs.main:app --reload

test:
    uv run pytest -v

lint:
    uv run ruff check src tests
    uv run ruff format --check src tests

migrate *args:
    uv run alembic {{ args }}

create-tenant name slug:
    uv run python scripts/create_tenant.py "{{ name }}" "{{ slug }}"

upgrade:
    just migrate upgrade head