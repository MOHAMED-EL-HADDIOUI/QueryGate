# Contributing to QueryGate

Thank you for your interest in contributing to QueryGate! This document provides guidelines for contributing to the project.

## Development Setup

### Prerequisites

- Python 3.11+
- pip

### Getting Started

```bash
# Clone the repository
git clone https://github.com/yourusername/querygate.git
cd querygate

# Install in development mode
pip install -e ".[dev]"

# Run tests
pytest

# Run linter
ruff check src/

# Run type checker
mypy src/querygate
```

## Development Workflow

1. **Fork** the repository
2. **Create** a feature branch from `main`
3. **Make** your changes
4. **Add** tests for new functionality
5. **Ensure** all tests pass: `pytest`
6. **Ensure** lint passes: `ruff check src/`
7. **Commit** with a clear message
8. **Push** to your fork
9. **Open** a Pull Request

## Code Standards

### Python Style

- Follow PEP 8 (enforced by `ruff`)
- Line length: 88 characters
- Use type hints for all public functions
- Use `from __future__ import annotations` in all modules

### Testing

- Write tests for all new functionality
- Maintain or improve coverage (currently 78%)
- Use descriptive test names
- Place tests in `src/querygate/tests/`

### Documentation

- Update docstrings for changed functions
- Update relevant documentation files in `docs/`
- Add entries to `CHANGELOG.md` under "Unreleased"

## Commit Messages

Use clear, descriptive commit messages:

```
Add rate limiting to validation endpoint

- Implement token bucket algorithm
- Add per-user and per-IP rate limiting
- Include rate limit headers in responses
```

## Pull Request Guidelines

- Keep PRs focused on a single change
- Include a clear description of what changed and why
- Reference any related issues
- Ensure CI passes before requesting review

## Reporting Bugs

Use the GitHub issue template for bug reports. Include:

- Python version
- QueryGate version
- Steps to reproduce
- Expected vs actual behavior
- Relevant error messages

## Feature Requests

Open a GitHub issue with the "Feature Request" template. Describe:

- The problem you're trying to solve
- Your proposed solution
- Alternatives considered

## Security Issues

See [SECURITY.md](SECURITY.md) for reporting security vulnerabilities. Do not open public issues for security concerns.

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
