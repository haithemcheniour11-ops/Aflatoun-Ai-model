from app import JobState, _jobs, app


def test_remote_client_cannot_access_local_api():
    from fastapi.testclient import TestClient

    remote_client = TestClient(
        app,
        base_url="http://127.0.0.1:8000",
        client=("192.0.2.10", 50000),
    )
    response = remote_client.get("/api/diagnostics")
    assert response.status_code == 403
    mutation = remote_client.post(
        "/api/analytics/import",
        json={"csv_text": "date,title,views\n2026-01-01,Test,1\n"},
    )
    assert mutation.status_code == 403


def test_nonlocal_host_header_is_rejected(client):
    response = client.get("/", headers={"host": "attacker.example"})
    assert response.status_code == 403


def test_unconfigured_origin_is_rejected(client):
    response = client.get("/", headers={"origin": "https://attacker.example"})
    assert response.status_code == 403


def test_configured_local_origin_can_use_cors(client):
    response = client.options(
        "/api/diagnostics",
        headers={
            "origin": "http://localhost:8000",
            "access-control-request-method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:8000"
    assert "access-control-allow-credentials" not in response.headers


def test_root_serves_the_local_video_assistant(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "REPLAY AI Content Studio" in response.text
    assert "LOCAL GRANITE" in response.text
    assert "Mergington High School" not in response.text


def test_render_requires_explicit_approval(client):
    response = client.post(
        "/api/render",
        json={
            "approved": False,
            "plan": {
                "title": "Generic test plan",
                "fps": 30,
                "shots": [
                    {
                        "id": "shot-one",
                        "duration_seconds": 2,
                        "renderer": "remotion",
                        "on_screen_text": ["Generic placeholder"],
                        "design_notes": "Neutral test layout.",
                        "asset_searches": [],
                    }
                ],
                "clarifications": [],
            },
        },
    )
    assert response.status_code == 400


def test_render_refuses_plan_with_unanswered_questions(client):
    response = client.post(
        "/api/render",
        json={
            "approved": True,
            "plan": {
                "title": "Generic test plan",
                "fps": 30,
                "shots": [],
                "clarifications": ["Which requirement should be used?"],
            },
        },
    )
    assert response.status_code == 422


def test_render_requires_source_approval_for_factual_claims(client):
    response = client.post(
        "/api/render",
        json={
            "approved": True,
            "sources_approved": False,
            "plan": {
                "title": "Generic sourced plan",
                "fps": 30,
                "shots": [
                    {
                        "id": "shot-one",
                        "duration_seconds": 2,
                        "renderer": "remotion",
                        "on_screen_text": ["A sourced claim"],
                        "design_notes": "Neutral layout.",
                        "asset_searches": [],
                    }
                ],
                "clarifications": [],
                "research_sources": [
                    {
                        "source_id": "wiki-1",
                        "title": "Example source",
                        "url": "https://example.org/source",
                        "retrieved_at": "2026-12-24T00:00:00Z",
                        "source_type": "web",
                        "verified_by_user": True,
                    }
                ],
                "fact_claims": [
                    {
                        "claim_id": "claim-1",
                        "statement": "Example sourced claim.",
                        "source_ids": ["wiki-1"],
                    }
                ],
            },
        },
    )
    assert response.status_code == 409


def test_local_asset_import_requires_user_rights_confirmation(client):
    response = client.post(
        "/api/assets/import",
        json={
            "data_base64": "not-relevant",
            "candidate": {
                "title": "Local test",
                "creator": "User",
                "source_page": "https://example.org/source",
                "direct_source": "https://example.org/image.png",
                "license_name": "CC0 1.0",
                "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            },
            "rights_confirmed": False,
        },
    )
    assert response.status_code == 400
    assert "verified its license" in response.json()["detail"]


def test_analytics_import_returns_descriptive_metrics(client, tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEO_OUTPUT_DIR", str(tmp_path / "output"))
    response = client.post(
        "/api/analytics/import",
        json={
            "csv_text": "date,title,views,likes\n2026-01-01,Test A,75,4\n2026-01-02,Test B,80,5\n"
        },
    )
    assert response.status_code == 200
    assert response.json()["sample_size"] == 2
    assert response.json()["totals"]["views"] == 155
    assert "do not prove" in response.json()["causality_warning"]


def test_render_cancellation_is_explicit_and_idempotent_only_while_running(client):
    job = JobState("cancel-test")
    _jobs[job.id] = job
    try:
        response = client.post(f"/api/jobs/{job.id}/cancel")
        assert response.status_code == 200
        assert response.json()["cancel_requested"] is True
        job.status = "cancelled"
        finished = client.post(f"/api/jobs/{job.id}/cancel")
        assert finished.status_code == 409
    finally:
        _jobs.pop(job.id, None)
