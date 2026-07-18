# Support

## Documentation

- [API Reference](docs/api.md)
- [Architecture](docs/architecture.md)
- [Deployment Guide](docs/deployment.md)
- [Integrations](docs/integrations.md)
- [Developer Guide](docs/developer_guide.md)
- [Security Checklist](docs/security_checklist.md)

## Getting Help

### GitHub Issues

For bug reports and feature requests, use the [GitHub Issues](https://github.com/yourusername/querygate/issues) page.

### Security Vulnerabilities

See [SECURITY.md](SECURITY.md) for reporting security issues.

## Quick Reference

### Installation

```bash
pip install querygate

# With all integrations
pip install querygate[all]
```

### Basic Usage

```python
from querygate import QueryGate, SecurityPolicy

gate = QueryGate(SecurityPolicy())
result = gate.validate("SELECT id, name FROM employees")
print(result.is_valid)  # True
```

### CLI

```bash
querygate validate "SELECT id FROM employees"
querygate policy info
querygate benchmark
```

## Frequently Asked Questions

### Is QueryGate production-ready?

QueryGate v1.0.0 has been verified with 239 passing tests, security auditing, and performance measurement. See the [verification report](docs/verification_report.md) for details.

### What databases are supported?

QueryGate supports PostgreSQL (primary), MySQL, SQLite, BigQuery, Snowflake, Redshift, and ClickHouse via sqlglot dialects.

### Does QueryGate use regex for SQL validation?

No. All validation is AST-based using sqlglot, which is inherently more secure than regex-based approaches.
