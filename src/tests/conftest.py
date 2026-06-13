"""
Pytest configuration and fixtures for FastAPI application tests.
"""

import pytest
from fastapi.testclient import TestClient
from app import app


@pytest.fixture
def client():
    """
    Provides a TestClient instance for testing the FastAPI application.
    """
    return TestClient(app)
