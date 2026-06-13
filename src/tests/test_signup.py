"""
Tests for the signup endpoint (/activities/{activity_name}/signup).

Uses the AAA (Arrange-Act-Assert) pattern for test structure.
"""

import pytest


def test_signup_for_valid_activity_returns_200(client):
    """
    Test that signing up for a valid activity returns a 200 status code.
    
    AAA Pattern:
    - Arrange: Prepare activity name and email
    - Act: Make a POST request to signup endpoint
    - Assert: Verify status code is 200
    """
    # Arrange
    activity_name = "Chess Club"
    email = "newstudent@mergington.edu"
    
    # Act
    response = client.post(f"/activities/{activity_name}/signup", params={"email": email})
    
    # Assert
    assert response.status_code == 200


def test_signup_for_invalid_activity_returns_404(client):
    """
    Test that signing up for a non-existent activity returns a 404 status code.
    
    AAA Pattern:
    - Arrange: Prepare a non-existent activity name and email
    - Act: Make a POST request to signup endpoint
    - Assert: Verify status code is 404
    """
    # Arrange
    activity_name = "NonExistent Activity"
    email = "student@mergington.edu"
    
    # Act
    response = client.post(f"/activities/{activity_name}/signup", params={"email": email})
    
    # Assert
    assert response.status_code == 404


def test_signup_response_contains_success_message(client):
    """
    Test that successful signup returns a message confirming the signup.
    
    AAA Pattern:
    - Arrange: Prepare activity name and email
    - Act: Make a POST request to signup endpoint
    - Assert: Verify response contains expected message
    """
    # Arrange
    activity_name = "Programming Class"
    email = "newprogrammer@mergington.edu"
    
    # Act
    response = client.post(f"/activities/{activity_name}/signup", params={"email": email})
    data = response.json()
    
    # Assert
    assert "message" in data
    assert email in data["message"]
    assert activity_name in data["message"]


def test_signup_adds_participant_to_activity(client):
    """
    Test that signing up adds the student to the activity's participant list.
    
    AAA Pattern:
    - Arrange: Prepare activity name and email, get initial participant count
    - Act: Make a POST request to signup endpoint, fetch updated activity
    - Assert: Verify participant was added
    """
    # Arrange
    activity_name = "Gym Class"
    email = "newathlete@mergington.edu"
    
    # Get initial state
    initial_response = client.get("/activities")
    initial_participants = initial_response.json()[activity_name]["participants"].copy()
    initial_count = len(initial_participants)
    
    # Act
    signup_response = client.post(f"/activities/{activity_name}/signup", params={"email": email})
    
    # Verify signup was successful
    assert signup_response.status_code == 200
    
    # Get updated state
    updated_response = client.get("/activities")
    updated_participants = updated_response.json()[activity_name]["participants"]
    updated_count = len(updated_participants)
    
    # Assert
    assert updated_count == initial_count + 1, "Participant count should increase by 1"
    assert email in updated_participants, f"Email {email} should be in participants list"
