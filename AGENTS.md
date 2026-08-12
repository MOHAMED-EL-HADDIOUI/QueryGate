# AGENTS.md

Python 3.11+ SQL security gateway (sqlglot AST validation, policy enforcement, read-only execution). See `CLAUDE.md` for the full architecture writeup; this file only covers what is easy to get wrong.

## Layout

- src-layout package: `src/querygate/`; the entire app is one package (`querygate`), installed editable via setuptools (`pip install -e .`)
- **Tests live inside the package** at `src/querygate/tests/` — not a top-level `tests/` dir. `pytest` finds them via `testpaths` in `pyproject.toml`; no live database or network is required (psycopg is patched via `@patch("querygate.readonly.psycopg")`, API tests use in-process TestClient)
- Key modules: `validator.py` (ASTValidator, core), `parser.py`, `policies.py` (default + restrictive templates), `readonly.py`/`executor.py` (psycopg executor; `readonly.py` is the real connection layer), `config.py` (env-driven config), `compatibility.py` (DB adapters for postgres/sqlite/duckdb — executor itself is psycopg-only)
- Entry points: `querygate` CLI (aliased `qg`) in `cli/main.py` (subcommands: validate, execute, explain, policy [info|default|restrictive], benchmark, version); API app `querygate.api.app:app`; integrations under `integrations/`

## Commands

```bash
pip install -e .[dev,all]   # dev deps + all integrations; must run before pytest/CLI (installs querygate/qg scripts)

pytest                                   # all tests (testpaths configured, -v --tb=short in addopts)
pytest src/querygate/tests/test_validator.py -k some_name   # single module/test
pytest --cov=querygate                   # local coverage; CI gates on --cov-fail-under=80

ruff check src/           # lint; config in [tool.ruff], E501 ignored, line-length 88
mypy src/querygate --ignore-missing-imports   # exact CI invocation
bandit -r src/querygate   # security scan (CI only, not pre-commit; excludes tests/examples via pyproject)

uvicorn querygate.api.app:app --reload --port 8000   # API dev server
```

CI (`.github/workflows/ci.yml`) gates: ruff + mypy → pytest matrix on Python 3.11/3.12 with `--cov=querygate --cov-fail-under=80` → pip-audit + bandit → wheel build → Docker image with health check against `/api/v1/health`.

## Gotchas

- **No pre-commit config exists** — `pre-commit install` mentioned in CLAUDE.md is stale; CI runs the checks instead. Run lint + mypy manually before committing.
- Config is read from `QUERYGATE_*` env vars with priority constructor > env > defaults (`config.py`); list vars (`QUERYGATE_ALLOWED_TABLES`, `QUERYGATE_BLOCKED_SCHEMAS`, `QUERYGATE_CORS_ORIGINS`, ...) are **comma-separated strings**, not JSON. Default DB user is `querygate_reader`. `load_config(**overrides)` validates values and rejects wildcard CORS.
- Docker context is the repo root: `docker build -f src/querygate/deployment/docker/Dockerfile .`; compose file lives at `src/querygate/deployment/docker/docker-compose.yml` (legacy `version: '3.8'` schema).
- Validation is AST-based (sqlglot); never use regex to judge SQL safety. The four layers: syntactic → structural → semantic → policy.
- **Coverage gate is 80%** (`--cov-fail-under=80`); last measured coverage was ~78% (docs/verification_report.md) — adding features without tests will break CI.