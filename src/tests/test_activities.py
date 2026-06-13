"""
Tests for the /activities endpoint.

Uses the AAA (Arrange-Act-Assert) pattern for test structure.
"""

import pytest


def test_get_activities_returns_200(client):
    """
    Test that GET /activities returns a 200 status code.
    
    AAA Pattern:
    - Arrange: Use the test client fixture
    - Act: Make a GET request to /activities
    - Assert: Verify status code is 200
    """
    # Arrange
    # (client fixture is already provided)
    
    # Act
    response = client.get("/activities")
    
    # Assert
    assert response.status_code == 200


def test_get_activities_returns_dict(client):
    """
    Test that GET /activities returns a dictionary response.
    
    AAA Pattern:
    - Arrange: Use the test client fixture
    - Act: Make a GET request to /activities
    - Assert: Verify response is a dictionary
    """
    # Arrange
    # (client fixture is already provided)
    
    # Act
    response = client.get("/activities")
    
    # Assert
    assert isinstance(response.json(), dict)


def test_get_activities_contains_expected_fields(client):
    """
    Test that activities have the expected fields.
    
    AAA Pattern:
    - Arrange: Define expected fields
    - Act: Make a GET request to /activities
    - Assert: Verify each activity has required fields
    """
    # Arrange
    expected_fields = {"description", "schedule", "max_participants", "participants"}
    
    # Act
    response = client.get("/activities")
    activities = response.json()
    
    # Assert
    assert len(activities) > 0, "Activities list should not be empty"
    for activity_name, activity_data in activities.items():
        assert isinstance(activity_name, str), f"Activity name should be string, got {type(activity_name)}"
        assert isinstance(activity_data, dict), f"Activity data should be dict for {activity_name}"
        assert expected_fields.issubset(
            activity_data.keys()
        ), f"Activity '{activity_name}' missing required fields: {expected_fields - activity_data.keys()}"


def test_get_activities_contains_chess_club(client):
    """
    Test that the activities list includes Chess Club.
    
    AAA Pattern:
    - Arrange: Set the expected activity name
    - Act: Make a GET request to /activities
    - Assert: Verify Chess Club is in the response
    """
    # Arrange
    expected_activity = "Chess Club"
    
    # Act
    response = client.get("/activities")
    activities = response.json()
    
    # Assert
    assert expected_activity in activities, f"Expected {expected_activity} to be in activities"
