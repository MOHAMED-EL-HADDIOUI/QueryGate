# QueryGate Security Review

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    QueryGate Security Layer                   │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │  Config   │  │  Cache   │  │  Rate    │  │  Audit   │  │
│  │  Layer    │  │  Layer   │  │  Limiter │  │  Logger  │  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Validation Pipeline                       │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │
│  │  Parser  │→ │Validator │→ │ Security │→ │ Executor │  │
│  │  (AST)   │  │  (AST)   │  │  Checks  │  │ (RO)     │  │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Database Layer                            │
│  ┌──────────────────────────────────────────────────────┐  │
│  │  PostgreSQL (querygate_reader - READ ONLY)           │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Trust Boundaries

1. **External Input**: User-provided SQL
2. **QueryGate Boundary**: Validation and policy enforcement
3. **Database Boundary**: Read-only role execution

## Attack Surface

### SQL Injection
- **Mitigation**: AST-based validation (not regex)
- **Defense**: Parser rejects malformed SQL before validation

### Privilege Escalation
- **Mitigation**: Blocked statements (DROP, DELETE, UPDATE, etc.)
- **Defense**: Read-only database role

### Data Exfiltration
- **Mitigation**: Blocked functions (pg_read_file, lo_export, etc.)
- **Defense**: Schema/table access control

### Denial of Service
- **Mitigation**: Rate limiting, complexity limits
- **Defense**: Connection timeouts, query timeouts

### Bypass Attempts
- **Mitigation**: Recursive CTE blocking, nesting depth limits
- **Defense**: Multiple validation layers

## Threat Model

| Threat | Severity | Mitigation |
|--------|----------|------------|
| SQL Injection | Critical | AST validation |
| Privilege Escalation | Critical | Blocked statements |
| Data Exfiltration | High | Function blocking |
| DoS via Complex Queries | Medium | Complexity limits |
| DoS via Rate Abuse | Medium | Rate limiting |
| Cache Poisoning | Low | TTL, validation |

## Known Limitations

1. **SQL Dialect**: Optimized for PostgreSQL; other dialects may have edge cases
2. **Complex Queries**: Very complex SQL may not parse correctly
3. **Performance**: AST parsing adds ~5ms latency per query
4. **Zero-day**: New SQL injection patterns may bypass validation

## Residual Risks

1. **Parser Bugs**: sqlglot parser vulnerabilities
2. **Configuration Errors**: Misconfigured policies
3. **Insider Threats**: Admin credential compromise
4. **Database Vulnerabilities**: PostgreSQL security patches

## Future Improvements

1. **ML-based Detection**: Anomaly detection for suspicious queries
2. **Query Fingerprinting**: Detect similar attack patterns
3. **Behavioral Analysis**: User query pattern analysis
4. **Canary Tokens**: Detect data exfiltration attempts
5. **Encryption**: Encrypt cached SQL results

## Compliance

- **OWASP Top 10**: A03:2021 - Injection protection
- **CWE-89**: SQL Injection prevention
- **NIST**: Defense-in-depth strategy

## Security Testing

Run adversarial tests:
```bash
pytest src/querygate/tests/test_adversarial.py -v
```

Test coverage: 130+ adversarial test cases
