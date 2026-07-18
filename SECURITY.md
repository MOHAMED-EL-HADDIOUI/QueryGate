# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability in QueryGate, please report it responsibly.

**Do not open a public GitHub issue for security vulnerabilities.**

Instead, please email: **security@querygate.dev** (or the maintainer's email if this address is not yet configured).

Include in your report:

- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

You should receive a response within **48 hours**. We will work with you to understand and address the issue before any public disclosure.

## Security Model

QueryGate is designed with a defense-in-depth security model:

### AST-Based Validation

- All SQL is parsed into an Abstract Syntax Tree using `sqlglot`
- No regex-based validation (which is inherently bypassable)
- Validates statement types, table access, schema access, and function calls

### Read-Only Execution

- Database connections use `default_transaction_readonly=on`
- Dedicated read-only database user (`querygate_reader`)
- No admin credentials used in production

### Policy Engine

- Configurable security policies (default and restrictive)
- Table-level and schema-level access control
- Function blocklists for dangerous PostgreSQL functions
- Statement type restrictions

### Additional Controls

- Rate limiting (per-user and per-IP)
- Structured audit logging
- Input length limits
- Timeout enforcement

## Dependency Security

Dependencies are scanned using `bandit` during CI. For additional vulnerability scanning:

```bash
pip install pip-audit
pip-audit
```

## Best Practices for Deployments

1. **Use Docker secrets or environment variables** for database credentials — never hard-code them
2. **Enable audit logging** in production to track all validation decisions
3. **Use the restrictive policy** for untrusted input sources
4. **Run behind a reverse proxy** with TLS termination
5. **Apply rate limiting** at both the application and infrastructure level
6. **Monitor metrics** for anomalous validation failure rates

## Kubernetes Security

The provided Kubernetes manifests include:

- `SecurityContext` with non-root user
- `NetworkPolicy` restricting ingress
- `PodDisruptionBudget` for availability
- Resource limits in the deployment spec

Review and customize these for your environment before deploying.

## Updates

Security fixes will be released as patch versions (e.g., 1.0.1, 1.0.2) and documented in the CHANGELOG.
