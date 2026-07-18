# QueryGate Developer Guide

## Architecture

QueryGate follows a modular, layered architecture:

```
src/querygate/
├── __init__.py          # Public API exports
├── config.py            # Configuration management
├── cache.py             # LRU validation cache
├── metrics.py           # Prometheus metrics
├── audit.py             # Audit logging
├── telemetry.py         # OpenTelemetry support
├── rate_limit.py        # Rate limiting
├── middleware.py         # Request middleware
├── explain.py           # EXPLAIN mode & complexity
├── compatibility.py     # Database adapters
├── validator.py         # AST validation
├── parser.py            # SQL parsing
├── policies.py          # Security policies
├── readonly.py          # Read-only executor
├── executor.py          # Query orchestration
├── exceptions.py        # Exception hierarchy
├── models.py            # Pydantic models
└── prompts.py           # LLM prompts
```

## Extension Points

### Adding New Policies

```python
from querygate import SecurityPolicy

policy = SecurityPolicy(
    allowed_tables=["my_table"],
    blocked_functions=["dangerous_func"],
    allow_updates=False,
)
```

### Adding New Database Adapters

```python
from querygate.compatibility import DatabaseAdapter, DatabaseAdapterConfig

class MyAdapter(DatabaseAdapter):
    @property
    def dialect(self) -> str:
        return "mydb"

    def get_connection_string(self) -> str:
        return f"mydb://{self._config.host}/{self._config.database}"

    # ... implement other methods
```

### Adding New Validators

```python
from querygate.validator import ASTValidator
from querygate.models import SecurityViolation, ViolationType

class CustomValidator(ASTValidator):
    def _validate_custom(self, ast):
        violations = []
        # Add custom validation logic
        return violations
```

## Configuration

### Environment Variables

```bash
# Cache
QUERYGATE_ENABLE_CACHE=true
QUERYGATE_CACHE_SIZE=1024
QUERYGATE_CACHE_TTL=300

# Rate Limiting
QUERYGATE_RATE_LIMIT_ENABLED=true
QUERYGATE_RATE_LIMIT=100

# Telemetry
QUERYGATE_ENABLE_TELEMETRY=false
QUERYGATE_OTLP_ENDPOINT=http://localhost:4317

# Security
QUERYGATE_MAX_COMPLEXITY=HIGH
QUERYGATE_MAX_JOINS=10
QUERYGATE_BLOCK_RECURSIVE_CTE=true
```

### Constructor Override

```python
from querygate import QueryGateConfig, load_config

config = load_config(
    cache_enabled=True,
    rate_limit_per_minute=200,
)
```

## Testing Strategy

### Unit Tests
```bash
pytest src/querygate/tests/ -v
```

### Coverage
```bash
pytest src/querygate/tests/ --cov=querygate --cov-report=html
```

### Adversarial Tests
```bash
pytest src/querygate/tests/test_adversarial.py -v
```

### Performance Tests
```bash
pytest src/querygate/tests/test_performance.py -v
```

## Troubleshooting

### Common Issues

1. **Parse Errors**: SQL syntax not supported by sqlglot
   - Solution: Check SQL dialect, use PostgreSQL syntax

2. **Cache Misses**: TTL too short or cache too small
   - Solution: Increase QUERYGATE_CACHE_TTL or QUERYGATE_CACHE_SIZE

3. **Rate Limit Errors**: Too many requests
   - Solution: Increase QUERYGATE_RATE_LIMIT or implement request queuing

4. **Connection Errors**: Database unavailable
   - Solution: Check DATABASE_URL, verify read-only user permissions

### Debug Mode

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Performance Tuning

1. **Cache Size**: Increase for high-cardinality queries
2. **Cache TTL**: Balance freshness vs performance
3. **Rate Limits**: Adjust based on expected load
4. **Complexity Limits**: Tune based on query patterns

## Deployment

### Docker

```dockerfile
FROM python:3.12-slim
COPY . /app
WORKDIR /app
RUN pip install -e .
CMD ["python", "-m", "querygate"]
```

### Kubernetes

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: querygate
spec:
  replicas: 3
  selector:
    matchLabels:
      app: querygate
  template:
    spec:
      containers:
      - name: querygate
        image: querygate:latest
        env:
        - name: QUERYGATE_CACHE_SIZE
          value: "2048"
```
