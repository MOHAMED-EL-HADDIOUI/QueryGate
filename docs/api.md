# API Reference

## REST API Endpoints

Base URL: `http://localhost:8000`

### Health Check
```
GET /api/v1/health
```
**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

### Readiness Check
```
GET /api/v1/ready
```
**Response:** Same as health check.

### Validate SQL
```
POST /api/v1/validate
Content-Type: application/json

{
  "sql": "SELECT * FROM users",
  "user_id": "optional_user",
  "execute": false
}
```
**Response:**
```json
{
  "valid": true,
  "sql": "SELECT * FROM users",
  "statement_type": "SELECT",
  "violations": [],
  "execution": null,
  "message": null,
  "duration_ms": 0.5
}
```

### Execute SQL
```
POST /api/v1/execute
Content-Type: application/json

{
  "sql": "SELECT * FROM users",
  "user_id": "optional_user",
  "timeout_seconds": 30.0
}
```
**Response:**
```json
{
  "success": true,
  "columns": ["id", "name"],
  "rows": [{"id": 1, "name": "Alice"}],
  "row_count": 1,
  "execution_time_ms": 5.0,
  "error": null
}
```

### Validate Many
```
POST /api/v1/validate-many
Content-Type: application/json

{
  "queries": ["SELECT 1", "SELECT 2"],
  "user_id": "optional_user"
}
```

### Get Policy
```
GET /api/v1/policy
```
**Response:**
```json
{
  "allowed_tables": ["employees", "departments"],
  "blocked_tables": ["pg_authid", "pg_shadow"],
  "allowed_schemas": ["public", "analytics"],
  "blocked_schemas": ["pg_catalog", "information_schema"],
  "blocked_functions": ["pg_sleep", "pg_read_file"],
  "allow_updates": false,
  "allow_inserts": false,
  "allow_deletes": false,
  "allow_multiple_statements": false
}
```

### Update Policy
```
PUT /api/v1/policy
Content-Type: application/json

{
  "allowed_tables": ["users", "orders"],
  "blocked_functions": ["pg_sleep"]
}
```

### Get Metrics
```
GET /api/v1/metrics
```
Returns Prometheus-compatible metrics.

### Get Version
```
GET /api/v1/version
```
**Response:**
```json
{
  "version": "1.0.0",
  "python_version": "3.12.0",
  "sqlglot_version": "30.12.0",
  "features": ["AST-based validation", "LRU cache", ...]
}
```

---

## Python API

### Validator

```python
from querygate import ASTValidator, SecurityPolicy

policy = SecurityPolicy(
    allowed_tables=["users"],
    blocked_functions=["pg_sleep"],
)

validator = ASTValidator(policy)
result = validator.validate("SELECT * FROM users")

# Result attributes
result.is_valid          # bool
result.violations        # List[SecurityViolation]
result.statement_type    # str (e.g., "SELECT")
result.table_names       # Set[str]
result.function_names    # Set[str]
result.has_subqueries    # bool
result.has_ctes          # bool
result.complexity_score  # float
```

### Middleware (Python)

```python
from querygate import QueryGateMiddleware

middleware = QueryGateMiddleware(policy=SecurityPolicy())

response = middleware.process("SELECT * FROM users", user_id="user123")
response.success      # bool
response.validation   # SQLValidationResult
response.message      # str | None
```

### FastAPI Middleware

```python
from fastapi import FastAPI
from querygate.integrations.fastapi_middleware import QueryGateFastAPIMiddleware

app = FastAPI()
app.add_middleware(QueryGateFastAPIMiddleware)
```

### FastAPI Dependencies

```python
from fastapi import FastAPI, Depends
from querygate.integrations.fastapi import get_querygate_validator
from querygate.validator import ASTValidator

app = FastAPI()

@app.post("/query")
async def query(
    sql: str,
    validator: ASTValidator = Depends(get_querygate_validator),
):
    return validator.validate(sql)
```

### Cache

```python
from querygate import ValidationCache

cache = ValidationCache(max_size=1024, ttl_seconds=300.0)

# Get/set
result = cache.get("SELECT * FROM users")
cache.set("SELECT * FROM users", validation_result)

# Stats
cache.stats.hits       # int
cache.stats.misses     # int
cache.stats.evictions  # int
```

### Configuration

```python
from querygate import load_config

config = load_config()
# Or with overrides
config = load_config(
    cache=CacheConfig(max_size=2048),
    rate_limit=RateLimitConfig(requests_per_minute=200),
)
```
