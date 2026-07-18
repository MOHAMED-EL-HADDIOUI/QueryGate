# QueryGate

**Production-grade SQL security gateway for Text-to-SQL applications.**

QueryGate provides AST-based validation, policy enforcement, and production-ready infrastructure for safely executing LLM-generated SQL queries.

## Features

- **AST-based Validation** - Deep SQL analysis using sqlglot, not regex
- **Comprehensive Policies** - Table allowlists, query complexity limits, PII detection
- **Read-only Enforcement** - Connection-level read-only transaction wrapping
- **Production Infrastructure** - Caching, metrics, audit logging, rate limiting
- **Framework Integrations** - FastAPI, LangChain, LlamaIndex, OpenAI, Anthropic
- **CLI Interface** - Command-line tool for quick validation and testing
- **Docker & Kubernetes** - Production deployment ready

## Quick Start

```bash
# Install
pip install querygate

# Or with all integrations
pip install querygate[all]

# CLI usage
querygate validate "SELECT * FROM users"
querygate policy info

# Python usage
from querygate import ASTValidator, SecurityPolicy

policy = SecurityPolicy(allowed_tables=["users", "orders"])
validator = ASTValidator(policy)

result = validator.validate("SELECT * FROM users")
print(result.is_valid)  # True

result = validator.validate("DROP TABLE users")
print(result.is_valid)  # False
```

## API Server

```bash
# Start the API server
uvicorn querygate.api.app:app --host 0.0.0.0 --port 8000

# Or with Docker
docker-compose -f src/querygate/deployment/docker/docker-compose.yml up
```

## Configuration

QueryGate uses `QUERYGATE_*` environment variables:

```bash
export QUERYGATE_CACHE_SIZE=2048
export QUERYGATE_RATE_LIMIT=100
export QUERYGATE_ENABLE_TELEMETRY=true
```

## Architecture

```
querygate/
├── src/querygate/
│   ├── validator.py      # Core AST validation
│   ├── parser.py         # SQL parsing
│   ├── policies.py       # Security policies
│   ├── readonly.py       # Read-only enforcement
│   ├── executor.py       # Query execution
│   ├── config.py         # Configuration
│   ├── cache.py          # Validation caching
│   ├── metrics.py        # Prometheus metrics
│   ├── audit.py          # Audit logging
│   ├── telemetry.py      # OpenTelemetry
│   ├── rate_limit.py     # Rate limiting
│   ├── api/              # FastAPI API
│   ├── integrations/     # Framework integrations
│   ├── middleware/        # Middleware
│   ├── cli/              # CLI tool
│   └── deployment/       # Docker/K8s
```

## Documentation

- [API Reference](docs/api.md)
- [Deployment Guide](docs/deployment.md)
- [Integrations](docs/integrations.md)
- [Security Checklist](docs/security_checklist.md)
- [Architecture](docs/architecture.md)

## License

MIT
