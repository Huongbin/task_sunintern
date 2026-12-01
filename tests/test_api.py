from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_root() -> None:
    response = client.get("/api/v1/")

    assert response.status_code == 200
    assert response.json()["message"] == f"{settings.app_name} is running"


def test_health() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_not_found() -> None:
    response = client.get("/api/v1/missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "Not found"


def test_task_crud() -> None:
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Day 4 User",
            "email": "day4@example.com",
            "password": "password123",
        },
    )

    if register_response.status_code == 400:
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": "day4@example.com", "password": "password123"},
        )
    else:
        assert register_response.status_code == 201
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": "day4@example.com", "password": "password123"},
        )

    assert login_response.status_code == 200
    headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

    create_response = client.post(
        "/api/v1/tasks",
        json={"title": "Test task", "description": "Test description"},
        headers=headers,
    )
    assert create_response.status_code == 201

    task = create_response.json()
    task_id = task["id"]

    list_response = client.get(
        "/api/v1/tasks?skip=0&limit=20",
        headers=headers,
    )
    assert list_response.status_code == 200
    assert any(item["id"] == task_id for item in list_response.json())

    update_response = client.put(
        f"/api/v1/tasks/{task_id}",
        json={"title": "Updated task", "description": "Updated description"},
        headers=headers,
    )
    assert update_response.status_code == 200
    assert update_response.json()["title"] == "Updated task"

    delete_response = client.delete(
        f"/api/v1/tasks/{task_id}",
        headers=headers,
    )
    assert delete_response.status_code == 204


def test_refresh_and_auth_required() -> None:
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Refresh User",
            "email": "refresh@example.com",
            "password": "password123",
        },
    )

    if register_response.status_code == 400:
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": "refresh@example.com", "password": "password123"},
        )
    else:
        assert register_response.status_code == 201
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": "refresh@example.com", "password": "password123"},
        )

    assert login_response.status_code == 200
    refresh_token = login_response.json()["refresh_token"]

    refresh_response = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_response.status_code == 200
    assert "access_token" in refresh_response.json()

    me_response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {refresh_response.json()['access_token']}"},
    )
    assert me_response.status_code == 200

    no_auth_response = client.post(
        "/api/v1/tasks",
        json={"title": "No auth task", "description": "Should fail"},
    )
    assert no_auth_response.status_code == 403
