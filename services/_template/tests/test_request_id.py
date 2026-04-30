from fastapi.testclient import TestClient

from app.main import create_app


def test_request_id_is_generated_and_returned():
    client = TestClient(create_app())

    response = client.get("/health/live")

    assert response.headers["X-Request-ID"].startswith("req_")


def test_existing_request_id_is_preserved():
    client = TestClient(create_app())

    response = client.get("/health/live", headers={"X-Request-ID": "req_test"})

    assert response.headers["X-Request-ID"] == "req_test"
