# Architecture

## Overview

QueryGate is a SQL security gateway that validates and controls LLM-generated SQL queries through AST analysis, policy enforcement, and production infrastructure.

## Component Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                      Client Layer                           │
│  (FastAPI, CLI, LangChain, LlamaIndex, OpenAI, Anthropic)  │
└───────────────────────────────┬─────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────┐
│                     Validation Layer                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │   Parser    │  │  Validator  │  │     Policies        │ │
│  │  (sqlglot)  │──│  (AST)      │──│  (table/fn limits)  │ │
│  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└───────────────────────────────┬─────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────┐
│                    Infrastructure Layer                      │
│  ┌─────────┐  ┌─────────┐  ┌───────┐  ┌─────────────────┐ │
│  │  Cache  │  │ Metrics │  │ Audit │  │  Rate Limiter   │ │
│  └─────────┘  └─────────┘  └───────┘  └─────────────────┘ │
└───────────────────────────────┬─────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────┐
│                     Execution Layer                         │
│  ┌──────────────────┐  ┌──────────────────────────────────┐│
│  │  Read-only Conn  │  │      Executor (psycopg)          ││
│  └──────────────────┘  └──────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

## Data Flow

1. **Client Request** - SQL arrives via API, CLI, or integration
2. **Parsing** - sqlglot converts SQL to AST
3. **Validation** - AST analyzed against security policies
4. **Caching** - Results cached for performance
5. **Metrics** - Prometheus counters updated
6. **Audit** - Structured log entry created
7. **Execution** - Valid queries executed in read-only mode
8. **Response** - Results returned to client

## Module Structure

```
querygate/
├── Core
│   ├── validator.py     # Main validation logic
│   ├── parser.py        # SQL parsing wrapper
│   ├── policies.py      # Security policy definitions
│   ├── readonly.py      # Read-only connection wrapper
│   ├── executor.py      # Query execution
│   ├── models.py        # Data models
│   └── exceptions.py    # Custom exceptions
├── Infrastructure
│   ├── config.py        # Configuration management
│   ├── cache.py         # Validation caching
│   ├── metrics.py       # Prometheus metrics
│   ├── audit.py         # Audit logging
│   ├── telemetry.py     # OpenTelemetry
│   └── rate_limit.py    # Rate limiting
├── API
│   ├── app.py           # FastAPI application
│   ├── routes.py        # API endpoints
│   ├── dependencies.py  # Dependency injection
│   └── schemas.py       # Request/response schemas
├── Integrations
│   ├── langchain.py     # LangChain tool
│   ├── llamaindex.py    # LlamaIndex engine
│   ├── openai.py        # OpenAI helper
│   └── anthropic.py     # Anthropic helper
└── Deployment
    ├── api/             # FastAPI API
    ├── cli/             # CLI tool
    ├── middleware/       # Middleware
    └── deployment/      # Docker/K8s
```

## Security Model

### Validation Layers

1. **Syntactic** - SQL parsing and syntax validation
2. **Structural** - AST analysis for dangerous patterns
3. **Semantic** - Table/column existence checks
4. **Policy** - Business rule enforcement

### Threat Model

| Threat | Mitigation |
|--------|------------|
| SQL Injection | AST-based validation |
| Unauthorized Access | Table allowlists |
| Data Exfiltration | Read-only enforcement |
| DoS | Rate limiting, complexity limits |
| Privilege Escalation | Function blocklists |

## Performance Characteristics

- **Validation**: ~1ms per query (cached)
- **Cache Hit**: ~10μs per query
- **Throughput**: 1000+ queries/second
- **Memory**: ~100MB for 10K cached queries
