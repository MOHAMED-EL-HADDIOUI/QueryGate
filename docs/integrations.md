# Integrations Guide

## FastAPI

### Option 1: Use the QueryGate API directly

```python
from querygate.api import create_app

app = create_app()
```

### Option 2: Add middleware to existing app

```python
from fastapi import FastAPI
from querygate.integrations.fastapi_middleware import QueryGateFastAPIMiddleware

app = FastAPI()
app.add_middleware(QueryGateFastAPIMiddleware)
```

### Option 3: Use dependency injection

```python
from fastapi import FastAPI, Depends
from querygate.integrations.fastapi import (
    get_querygate_config,
    get_querygate_middleware,
    get_querygate_validator,
)

app = FastAPI()

@app.post("/query")
async def query(
    sql: str,
    middleware = Depends(get_querygate_middleware),
):
    result = middleware.process(sql)
    return {"valid": result.success, "message": result.message}
```

## LangChain

```python
from querygate.integrations import QueryGateSQLTool
from querygate.policies import SecurityPolicy

policy = SecurityPolicy(allowed_tables=["users", "orders"])
tool = QueryGateSQLTool(policy=policy)

# Validate SQL
result = tool.run("SELECT * FROM users")
print(result)
```

## LlamaIndex

```python
from querygate.integrations import SafeSQLRetriever
from querygate.policies import SecurityPolicy

policy = SecurityPolicy(allowed_tables=["users", "orders"])
retriever = SafeSQLRetriever(policy=policy)

# Validate and retrieve
result = retriever.retrieve("Show me all active users")
print(result)
```

## OpenAI

```python
from querygate.integrations import OpenAISQLHelper
from querygate.policies import SecurityPolicy

policy = SecurityPolicy(allowed_tables=["users", "orders"])
helper = OpenAISQLHelper(policy=policy)

# Create messages with safety instructions
messages = helper.create_messages(
    "Show me all users",
    tables=["users", "orders"],
)

# Validate generated SQL
result = helper.validate_sql("SELECT * FROM users")
print(result["valid"])
```

## Anthropic

```python
from querygate.integrations import AnthropicSQLHelper
from querygate.policies import SecurityPolicy

policy = SecurityPolicy(allowed_tables=["users", "orders"])
helper = AnthropicSQLHelper(policy=policy)

# Create messages with safety instructions
messages = helper.create_messages(
    "Show me all users",
    tables=["users", "orders"],
)

# Validate generated SQL
result = helper.validate_sql("SELECT * FROM users")
print(result["valid"])
```

## Custom Integration

```python
from querygate import ASTValidator, SecurityPolicy, ValidationCache

class CustomValidator:
    def __init__(self):
        self.policy = SecurityPolicy()
        self.validator = ASTValidator(self.policy)
        self.cache = ValidationCache()

    def validate(self, sql: str) -> bool:
        cached = self.cache.get(sql)
        if cached:
            return cached.is_valid

        result = self.validator.validate(sql)
        self.cache.set(sql, result)
        return result.is_valid
```
