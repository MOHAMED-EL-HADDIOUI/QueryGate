# API Stability Report

## Version: 1.0.0

## Public APIs

### Core (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `ASTValidator` | `querygate.validator` | Stable |
| `validate_sql` | `querygate.validator` | Stable |
| `SecurityPolicy` | `querygate.policies` | Stable |
| `get_default_policy` | `querygate.policies` | Stable |
| `get_restrictive_policy` | `querygate.policies` | Stable |
| `QueryGate` | `querygate.executor` | Stable |
| `ReadOnlyExecutor` | `querygate.executor` | Stable |
| `DatabaseConfig` | `querygate.executor` | Stable |

### Models (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `SQLValidationResult` | `querygate.models` | Stable |
| `ExecutionResult` | `querygate.models` | Stable |
| `SecurityViolation` | `querygate.models` | Stable |
| `QueryRequest` | `querygate.models` | Stable |
| `QueryResponse` | `querygate.models` | Stable |
| `ValidationStatus` | `querygate.models` | Stable |
| `ViolationType` | `querygate.models` | Stable |

### Parser (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `parse_sql` | `querygate.parser` | Stable |
| `parse_sql_safe` | `querygate.parser` | Stable |
| `extract_tables` | `querygate.parser` | Stable |
| `extract_schemas` | `querygate.parser` | Stable |
| `extract_functions` | `querygate.parser` | Stable |

### Configuration (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `QueryGateConfig` | `querygate.config` | Stable |
| `load_config` | `querygate.config` | Stable |

### Cache (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `ValidationCache` | `querygate.cache` | Stable |
| `normalize_sql` | `querygate.cache` | Stable |
| `sql_hash` | `querygate.cache` | Stable |

### Metrics (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `MetricsCollector` | `querygate.metrics` | Stable |
| `get_metrics` | `querygate.metrics` | Stable |
| `track_latency` | `querygate.metrics` | Stable |

### Audit (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `AuditLogger` | `querygate.audit` | Stable |
| `AuditEvent` | `querygate.audit` | Stable |

### Rate Limiting (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `RateLimiter` | `querygate.rate_limit` | Stable |
| `RateLimitConfig` | `querygate.rate_limit` | Stable |

### Middleware (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `QueryGateMiddleware` | `querygate.middleware` | Stable |

### Telemetry (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `TelemetryProvider` | `querygate.telemetry` | Stable |
| `is_telemetry_available` | `querygate.telemetry` | Stable |

### Exceptions (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `QueryGateError` | `querygate.exceptions` | Stable |
| `SQLParseError` | `querygate.exceptions` | Stable |
| `ValidationError` | `querygate.exceptions` | Stable |
| `StatementDeniedError` | `querygate.exceptions` | Stable |
| `TableAccessDeniedError` | `querygate.exceptions` | Stable |
| `SchemaAccessDeniedError` | `querygate.exceptions` | Stable |
| `FunctionDeniedError` | `querygate.exceptions` | Stable |
| `MultipleStatementError` | `querygate.exceptions` | Stable |
| `InjectionDetectedError` | `querygate.exceptions` | Stable |
| `ExecutionError` | `querygate.exceptions` | Stable |
| `ConnectionError` | `querygate.exceptions` | Stable |

### Integrations (Stable)
| Symbol | Module | Stability |
|--------|--------|-----------|
| `QueryGateSQLTool` | `querygate.integrations.langchain` | Stable |
| `SafeSQLRetriever` | `querygate.integrations.llamaindex` | Stable |
| `OpenAISQLHelper` | `querygate.integrations.openai` | Stable |
| `AnthropicSQLHelper` | `querygate.integrations.anthropic` | Stable |
| `QueryGateFastAPIMiddleware` | `querygate.integrations.fastapi_middleware` | Stable |
| `get_querygate_config` | `querygate.integrations.fastapi` | Stable |
| `get_querygate_middleware` | `querygate.integrations.fastapi` | Stable |
| `get_querygate_validator` | `querygate.integrations.fastapi` | Stable |

### CLI (Stable)
| Command | Stability |
|---------|-----------|
| `querygate validate` | Stable |
| `querygate execute` | Stable |
| `querygate explain` | Stable |
| `querygate policy` | Stable |
| `querygate benchmark` | Stable |
| `querygate version` | Stable |

## Stability Guarantees

### Stable APIs
- Will not change in incompatible ways
- Deprecation notice before removal
- Migration guide provided

### Future Work (Not Implemented)
- Column-level permissions
- Row-level security
- Query rewriting
- Multi-tenant policies

## Breaking Changes Policy
- Major version bump for breaking changes
- 6-month deprecation window
- Migration guide in CHANGELOG
