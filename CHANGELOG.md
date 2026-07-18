# Changelog

All notable changes to QueryGate will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-07-18

### Added
- FastAPI API with REST endpoints (`/validate`, `/execute`, `/validate-many`, `/policy`, `/health`, `/ready`, `/metrics`, `/version`)
- FastAPI middleware that validates SQL from JSON request bodies
- FastAPI dependency injection helpers (`get_querygate_config`, `get_querygate_middleware`, `get_querygate_validator`)
- `GET /api/v1/policy` and `PUT /api/v1/policy` endpoints
- LangChain `QueryGateSQLTool` integration
- LlamaIndex `SafeSQLRetriever` integration
- OpenAI `OpenAISQLHelper` integration
- Anthropic `AnthropicSQLHelper` integration
- CLI tool (`querygate` / `qg` commands) with validate, execute, explain, benchmark, version
- Docker and Docker Compose deployment
- Kubernetes manifests (Deployment, Service, ConfigMap, HPA, Ingress, PodDisruptionBudget, NetworkPolicy)
- GitHub Actions CI/CD workflows
- MANIFEST.in for source distribution
- Comprehensive documentation (API, deployment, integrations, security, architecture, production readiness)
- Benchmark suite (requests/sec, latency, cache hit ratio)

### Changed
- Version bumped to 1.0.0
- Request IDs now use UUID4 instead of monotonic timestamps
- Error responses include `request_id` field
- Middleware now validates SQL from request bodies with "sql" field

### Fixed
- Documentation matches actual implementation
- Correct class names in integration docs (`SafeSQLRetriever` not `QueryGateQueryEngine`)

## [0.2.0] - 2026-07-17

### Added
- Validation cache with TTL support
- Prometheus metrics export
- Structured audit logging
- OpenTelemetry tracing
- Rate limiting with sliding window
- ASGI middleware for web frameworks
- Query complexity scoring
- EXPLAIN support for PostgreSQL

### Fixed
- sqlglot compatibility (exp.Join instead of LeftJoin/RightJoin)
- Case-insensitive table comparison
- CTE name filtering

## [0.1.0] - 2026-07-17

### Added
- Core AST validator
- SQL parser
- Security policies
- Read-only enforcement
- Query executor
- 203 passing tests
