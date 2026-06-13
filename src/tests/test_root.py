"""
Tests for the root endpoint (GET /).

Uses the AAA (Arrange-Act-Assert) pattern for test structure.
"""

import pytest


def test_root_endpoint_returns_redirect(client):
    """
    Test that GET / returns a redirect status code.
    
    AAA Pattern:
    - Arrange: Use the test client fixture
    - Act: Make a GET request to / with follow_redirects=False
    - Assert: Verify status code is 307 (Temporary Redirect)
    """
    # Arrange
    # (client fixture is already provided)
    
    # Act
    response = client.get("/", follow_redirects=False)
    
    # Assert
    assert response.status_code == 307


def test_root_endpoint_redirects_to_static_index_html(client):
    """
    Test that GET / redirects to /static/index.html.
    
    AAA Pattern:
    - Arrange: Use the test client fixture
    - Act: Make a GET request to / with follow_redirects=False
    - Assert: Verify Location header points to /static/index.html
    """
    # Arrange
    expected_location = "/static/index.html"
    
    # Act
    response = client.get("/", follow_redirects=False)
    
    # Assert
    assert "location" in response.headers
    assert response.headers["location"] == expected_location


def test_root_endpoint_follows_redirect(client):
    """
    Test that following the redirect from GET / leads to a successful response.
    
    AAA Pattern:
    - Arrange: Use the test client fixture
    - Act: Make a GET request to / with follow_redirects=True
    - Assert: Verify the final status code is not an error
    """
    # Arrange
    # (client fixture is already provided)
    
    # Act
    response = client.get("/", follow_redirects=True)
    
    # Assert
    # The redirect should be followed. We expect either 200 or a valid response
    assert response.status_code == 200
