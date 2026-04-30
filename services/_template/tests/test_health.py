from fastapi.testclient import TestClient

from app.main import create_app


def test_liveness_health_returns_ok():
    client = TestClient(create_app())

    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "service-template"


def test_readiness_health_returns_ok():
    client = TestClient(create_app())

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
