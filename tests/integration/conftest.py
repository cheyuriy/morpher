"""Shared fixtures for data-driven integration tests.

Apply functions are code, so the handful used by the fixtures are registered
once here on the process-wide registry.
"""

import pytest

from morpher.engine.registry import register_apply_function


@pytest.fixture(scope="session", autouse=True)
def _register_apply_functions():
    register_apply_function("double", lambda x: x * 2)
    register_apply_function("reverse", lambda x: x[::-1])
    yield
