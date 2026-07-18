"""
Tests for QueryGate CLI.
"""

from __future__ import annotations

import json
import sys
from io import StringIO
from unittest.mock import patch

import pytest

from querygate.cli.main import main, validate_command, policy_command, version_command, benchmark_command


class TestCLIValidate:
    """Tests for validate command."""

    def test_validate_valid_sql(self):
        """Test validating valid SQL."""
        args = type("Args", (), {"sql": "SELECT * FROM employees", "file": None, "json": False})()
        result = validate_command(args)
        assert result == 0

    def test_validate_invalid_sql(self):
        """Test validating invalid SQL."""
        args = type("Args", (), {"sql": "DROP TABLE employees", "file": None, "json": False})()
        result = validate_command(args)
        assert result == 1

    def test_validate_json_output(self):
        """Test validating with JSON output."""
        args = type("Args", (), {"sql": "SELECT * FROM employees", "file": None, "json": True})()
        result = validate_command(args)
        assert result == 0

    def test_validate_no_input(self):
        """Test validating with no input."""
        args = type("Args", (), {"sql": None, "file": None, "json": False})()
        result = validate_command(args)
        assert result == 1

    def test_validate_file_not_found(self):
        """Test validating with non-existent file."""
        args = type("Args", (), {"sql": None, "file": "nonexistent.sql", "json": False})()
        result = validate_command(args)
        assert result == 1


class TestCLIPolicy:
    """Tests for policy command."""

    def test_policy_info(self):
        """Test showing current policy."""
        args = type("Args", (), {"policy_action": "info", "format": "text"})()
        result = policy_command(args)
        assert result == 0

    def test_policy_default(self):
        """Test showing default policy."""
        args = type("Args", (), {"policy_action": "default", "format": "text"})()
        result = policy_command(args)
        assert result == 0

    def test_policy_restrictive(self):
        """Test showing restrictive policy."""
        args = type("Args", (), {"policy_action": "restrictive", "format": "text"})()
        result = policy_command(args)
        assert result == 0

    def test_policy_validate_valid(self):
        """Test validating SQL against policy."""
        args = type("Args", (), {
            "policy_action": "validate",
            "sql": "SELECT * FROM employees",
            "file": None,
            "format": "text",
        })()
        result = policy_command(args)
        assert result == 0

    def test_policy_validate_invalid(self):
        """Test validating invalid SQL against policy."""
        args = type("Args", (), {
            "policy_action": "validate",
            "sql": "DROP TABLE employees",
            "file": None,
            "format": "text",
        })()
        result = policy_command(args)
        assert result == 1


class TestCLIVersion:
    """Tests for version command."""

    def test_version(self):
        """Test showing version."""
        args = type("Args", (), {"format": "text"})()
        result = version_command(args)
        assert result == 0

    def test_version_json(self):
        """Test showing version in JSON format."""
        args = type("Args", (), {"format": "json"})()
        result = version_command(args)
        assert result == 0


class TestCLIBenchmark:
    """Tests for benchmark command."""

    def test_benchmark(self):
        """Test running benchmark."""
        args = type("Args", (), {"iterations": 10, "json": False})()
        result = benchmark_command(args)
        assert result == 0

    def test_benchmark_json(self):
        """Test running benchmark with JSON output."""
        args = type("Args", (), {"iterations": 10, "json": True})()
        result = benchmark_command(args)
        assert result == 0


class TestCLIMain:
    """Tests for main entry point."""

    def test_main_no_command(self):
        """Test main with no command shows help."""
        result = main([])
        assert result == 1

    def test_main_validate(self):
        """Test main with validate command."""
        result = main(["validate", "--sql", "SELECT * FROM employees"])
        assert result == 0

    def test_main_version(self):
        """Test main with version command."""
        result = main(["version"])
        assert result == 0

    def test_main_policy_info(self):
        """Test main with policy info command."""
        result = main(["policy", "info"])
        assert result == 0

    def test_main_benchmark(self):
        """Test main with benchmark command."""
        result = main(["benchmark", "--iterations", "10"])
        assert result == 0

    def test_main_with_format_json(self):
        """Test main with --format json."""
        result = main(["--format", "json", "version"])
        assert result == 0
