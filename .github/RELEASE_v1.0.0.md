# QueryGate v1.0.0

**First stable release** of an enterprise-grade SQL security gateway for AI-powered Text-to-SQL systems.

## Highlights

- **AST-based SQL validation** using `sqlglot` — no regex, inherently bypass-resistant
- **Defense-in-depth** with configurable security policies and read-only execution
- **FastAPI REST API** with 9 endpoints (validate, execute, policy, health, metrics)
- **Framework integrations** — LangChain, LlamaIndex, OpenAI, Anthropic
- **Observability** — structured audit logging, Prometheus metrics, OpenTelemetry
- **Deployment assets** — Docker, Docker Compose, Kubernetes (7 manifests)
- **CLI tool** — validate, execute, explain, benchmark, policy management
- **239 automated tests** covering validation, adversarial attacks, caching, rate limiting

## Verification

| Check | Result |
|-------|--------|
| Tests | 239/239 passing |
| Coverage | 78% |
| Installation | Verified |
| Source distribution | Verified |
| Security scan | 0 high-severity findings (Bandit) |
| Validation latency | 0.66 ms average |
| Cache throughput | 125K validations/sec |

## Installation

```bash
pip install querygate

# With all integrations
pip install querygate[all]
```

## Quick Start

```python
from querygate import QueryGate, SecurityPolicy

gate = QueryGate(SecurityPolicy())
result = gate.validate("SELECT id, name FROM employees WHERE department = 1")
print(result.is_valid)  # True
```

## What's New

### Added
- FastAPI REST API with validation, execution, policy, and metrics endpoints
- FastAPI middleware for SQL validation on request bodies
- CLI with `validate`, `execute`, `explain`, `policy`, `benchmark`, `version` commands
- LangChain `QueryGateSQLTool` integration
- LlamaIndex `SafeSQLRetriever` integration
- OpenAI `OpenAISQLHelper` integration
- Anthropic `AnthropicSQLHelper` integration
- Docker and Docker Compose deployment
- Kubernetes manifests (Deployment, Service, HPA, Ingress, PDB, NetworkPolicy, ConfigMap)
- CI/CD with lint, test, security scan, build, and release workflows

### Fixed
- Incorrect `build-backend` in `pyproject.toml` (was `setuptools.backends._legacy:_Backend`, fixed to `setuptools.build_meta`)

## Documentation

- [API Reference](docs/api.md)
- [Architecture](docs/architecture.md)
- [Deployment Guide](docs/deployment.md)
- [Integrations](docs/integrations.md)
- [Security Checklist](docs/security_checklist.md)
- [Verification Report](docs/verification_report.md)

## License

MIT License. See [LICENSE](LICENSE) for details.
