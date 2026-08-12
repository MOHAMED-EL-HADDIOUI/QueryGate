<p align="center">
  <img src="logo.svg" alt="QueryGate Logo" width="140">
</p>

# QueryGate

[![CI](https://github.com/MOHAMED-EL-HADDIOUI/querygate/actions/workflows/ci.yml/badge.svg)](https://github.com/MOHAMED-EL-HADDIOUI/querygate/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-239%20passing-brightgreen.svg)](https://github.com/MOHAMED-EL-HADDIOUI/querygate)
[![Coverage](https://img.shields.io/badge/coverage-78%25-yellow.svg)](https://github.com/MOHAMED-EL-HADDIOUI/querygate)
[![GitHub](https://img.shields.io/badge/GitHub-MOHAMED--EL--HADDIOUI-181717.svg?logo=github)](https://github.com/MOHAMED-EL-HADDIOUI/QueryGate)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Mohamed%20El%20Haddioui-0A66C2.svg?logo=linkedin)](https://www.linkedin.com/in/mohamed-el-haddioui-ba8ba8170/)

**Production-grade SQL security gateway for Text-to-SQL applications.**

QueryGate provides AST-based validation, policy enforcement, and production-ready infrastructure for safely executing LLM-generated SQL queries.

---

## Why QueryGate?

Text-to-SQL systems generate SQL from natural language. That SQL must be validated before execution. QueryGate provides:

- **AST-based validation** — parses SQL into an Abstract Syntax Tree, not regex (which is inherently bypassable)
- **Defense-in-depth** — statement type checks, table/schema access control, function blocklists, read-only execution
- **Production infrastructure** — caching, rate limiting, metrics, audit logging
- **Framework integrations** — drop into LangChain, LlamaIndex, OpenAI, or Anthropic pipelines

## Quick Start

```bash
pip install querygate
```

```python
from querygate import QueryGate, SecurityPolicy

# Create a gate with default policy
gate = QueryGate(SecurityPolicy())

# Validate SQL
result = gate.validate("SELECT id, name FROM employees WHERE department = 1")
print(result.is_valid)  # True

# Blocked: destructive statements
result = gate.validate("DROP TABLE employees")
print(result.is_valid)  # False

# Blocked: disallowed tables
result = gate.validate("SELECT * FROM pg_shadow")
print(result.is_valid)  # False
```

**Under 2 minutes** — that's the full working example.

## Security Model

```
User Input
    │
    ▼
┌─────────────────┐
│  SQL Parser      │  sqlglot AST parsing
│  (parser.py)     │  No regex
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  AST Validator   │  Statement type check
│  (validator.py)  │  Table/schema access control
└────────┬────────┘  Function blocklist
         │           Injection detection
         ▼
┌─────────────────┐
│  Security Policy │  Configurable rules
│  (policies.py)   │  Default or restrictive
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Read-Only       │  default_transaction_readonly=on
│  Executor        │  Dedicated DB user
│  (readonly.py)   │  No admin credentials
└─────────────────┘
```

### What Gets Blocked

| Category | Examples |
|----------|----------|
| Destructive statements | `DROP`, `DELETE`, `UPDATE`, `INSERT`, `TRUNCATE`, `ALTER`, `CREATE` |
| System schemas | `pg_catalog`, `information_schema`, `pg_toast` |
| Dangerous functions | `pg_read_file`, `lo_import`, `dblink`, `pg_sleep` |
| Injection attempts | Multiple statements, comment bypass, hex encoding |

## CLI

```bash
# Validate SQL
querygate validate "SELECT * FROM users"

# Get current policy
querygate policy info

# Run benchmarks
querygate benchmark

# JSON output
querygate validate "SELECT 1" --format json
```

## API Server

```bash
# Start locally
uvicorn querygate.api.app:app --host 0.0.0.0 --port 8000

# Or with Docker Compose
docker-compose -f src/querygate/deployment/docker/docker-compose.yml up
```

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/validate` | Validate SQL |
| POST | `/api/v1/execute` | Execute validated SQL |
| POST | `/api/v1/validate-many` | Batch validate |
| GET | `/api/v1/policy` | Get current policy |
| PUT | `/api/v1/policy` | Update policy |
| GET | `/api/v1/health` | Health check |
| GET | `/api/v1/ready` | Readiness check |
| GET | `/api/v1/metrics` | Prometheus metrics |
| GET | `/api/v1/version` | Version info |

## Integrations

### LangChain

```python
from querygate.integrations.langchain import QueryGateSQLTool

tool = QueryGateSQLTool(policy=SecurityPolicy())
# Use as a validated SQL tool in your agent
```

### LlamaIndex

```python
from querygate.integrations.llamaindex import SafeSQLRetriever

retriever = SafeSQLRetriever(policy=SecurityPolicy())
# Safe SQL retrieval for RAG pipelines
```

### FastAPI Middleware

```python
from querygate.integrations.fastapi_middleware import QueryGateFastAPIMiddleware

app.add_middleware(QueryGateFastAPIMiddleware)
# Automatically validates SQL in JSON request bodies
```

## Configuration

QueryGate uses `QUERYGATE_*` environment variables:

```bash
export QUERYGATE_CACHE_SIZE=2048        # Validation cache size
export QUERYGATE_RATE_LIMIT=100          # Requests per minute
export QUERYGATE_ENABLE_TELEMETRY=true   # OpenTelemetry
```

## Performance

Measured on Python 3.12 with sqlglot 30.12.0:

| Metric | Value |
|--------|-------|
| Validation latency | 0.66 ms |
| Validation throughput | 1,500 queries/sec |
| Cache throughput | 125,000 queries/sec |
| Cache speedup | 83x |

## Deployment

### Docker

```bash
docker build -f src/querygate/deployment/docker/Dockerfile -t querygate .
docker run -p 8000:8000 querygate
```

### Kubernetes

```bash
kubectl apply -f src/querygate/deployment/kubernetes/
```

Included manifests: Deployment, Service, ConfigMap, HPA, Ingress, PDB, NetworkPolicy.

## Project Structure

```
QueryGate/
├── src/querygate/
│   ├── validator.py          # Core AST validation
│   ├── parser.py             # SQL parsing (sqlglot)
│   ├── policies.py           # Security policy engine
│   ├── readonly.py           # Read-only executor
│   ├── executor.py           # Query execution pipeline
│   ├── config.py             # Configuration
│   ├── cache.py              # LRU + TTL cache
│   ├── metrics.py            # Prometheus metrics
│   ├── audit.py              # Structured audit logging
│   ├── rate_limit.py         # Token bucket + sliding window
│   ├── api/                  # FastAPI REST API
│   ├── integrations/         # LangChain, LlamaIndex, OpenAI, Anthropic
│   ├── cli/                  # CLI tool
│   ├── deployment/           # Docker + Kubernetes
│   └── tests/                # 239 tests
├── docs/                     # Documentation
└── .github/workflows/        # CI/CD
```

## Documentation

- [API Reference](docs/api.md)
- [Architecture](docs/architecture.md)
- [Deployment Guide](docs/deployment.md)
- [Integrations](docs/integrations.md)
- [Security Checklist](docs/security_checklist.md)
- [Developer Guide](docs/developer_guide.md)
- [Verification Report](docs/verification_report.md)

## Links

- GitHub: https://github.com/MOHAMED-EL-HADDIOUI/QueryGate.git
- LinkedIn: https://www.linkedin.com/in/mohamed-el-haddioui-ba8ba8170/

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and guidelines.

## Security

See [SECURITY.md](SECURITY.md) for reporting vulnerabilities.

## License

MIT License — see [LICENSE](LICENSE) for details.
