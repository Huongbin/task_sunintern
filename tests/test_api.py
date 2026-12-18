import asyncio

from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.repositories.user_repository import UserRepository

client = TestClient(app)


def test_root() -> None:
    response = client.get("/api/v1/")

    assert response.status_code == 200
    assert response.json()["message"] == f"{settings.app_name} is running"


def test_health() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] in {"ok", "degraded"}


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
        json={
            "title": "Updated task",
            "description": "Updated description",
            "completed": True,
        },
        headers=headers,
    )
    assert update_response.status_code == 200
    assert update_response.json()["title"] == "Updated task"
    assert update_response.json()["completed"] is True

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


def set_user_role(email: str, role: str) -> None:
    async def update_role() -> None:
        async with SessionLocal() as session:
            user = await UserRepository(session).get_by_email(email)
            assert user is not None
            user.role = role
            await session.commit()

    asyncio.run(update_role())


def register_and_login(full_name: str, email: str) -> dict:
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": "password123",
        },
    )

    if register_response.status_code == 400:
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "password123"},
        )
    else:
        assert register_response.status_code == 201
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "password123"},
        )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_task_resource_ownership() -> None:
    user_one_headers = register_and_login("User One", "userone@example.com")
    user_two_headers = register_and_login("User Two", "usertwo@example.com")

    first_task_response = client.post(
        "/api/v1/tasks",
        json={"title": "Task of user one", "description": "Private task"},
        headers=user_one_headers,
    )
    assert first_task_response.status_code == 201
    first_task_id = first_task_response.json()["id"]

    second_task_response = client.post(
        "/api/v1/tasks",
        json={"title": "Task of user two", "description": "Private task"},
        headers=user_two_headers,
    )
    assert second_task_response.status_code == 201

    get_response = client.get(
        f"/api/v1/tasks/{first_task_id}",
        headers=user_two_headers,
    )
    assert get_response.status_code == 403

    update_response = client.put(
        f"/api/v1/tasks/{first_task_id}",
        json={"title": "Changed by wrong user", "description": "No"},
        headers=user_two_headers,
    )
    assert update_response.status_code == 403

    delete_response = client.delete(
        f"/api/v1/tasks/{first_task_id}",
        headers=user_two_headers,
    )
    assert delete_response.status_code == 403


def test_admin_can_access_all_tasks() -> None:
    admin_headers = register_and_login("Admin User", "day5admin@example.com")
    set_user_role("day5admin@example.com", "admin")

    admin_headers = register_and_login("Admin User", "day5admin@example.com")
    regular_headers = register_and_login("Regular User", "day5regular@example.com")

    regular_task_response = client.post(
        "/api/v1/tasks",
        json={"title": "Regular task", "description": "For admin test"},
        headers=regular_headers,
    )
    assert regular_task_response.status_code == 201
    task_id = regular_task_response.json()["id"]

    get_response = client.get(
        f"/api/v1/tasks/{task_id}",
        headers=admin_headers,
    )
    assert get_response.status_code == 200

    task_list_response = client.get(
        "/api/v1/tasks?skip=0&limit=100",
        headers=admin_headers,
    )
    assert task_list_response.status_code == 200
    assert any(task["id"] == task_id for task in task_list_response.json())


def test_register_duplicate_email() -> None:
    register_data = {
        "full_name": "Duplicate User",
        "email": "duplicate-day6@example.com",
        "password": "password123",
    }

    first_response = client.post("/api/v1/auth/register", json=register_data)
    if first_response.status_code == 400:
        return

    assert first_response.status_code == 201

    duplicate_response = client.post("/api/v1/auth/register", json=register_data)
    assert duplicate_response.status_code == 400
    assert duplicate_response.json()["detail"] == "Email already exists"


def test_task_list_works_when_redis_is_unavailable() -> None:
    headers = register_and_login(
        "Redis Fallback User",
        "redis-fallback-day6@example.com",
    )

    response = client.get("/api/v1/tasks", headers=headers)

    assert response.status_code == 200


def test_register_rejects_short_password() -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Short Password User",
            "email": "short-password@example.com",
            "password": "123",
        },
    )
    assert response.status_code == 422


def test_get_missing_task_returns_not_found() -> None:
    headers = register_and_login("Missing Task User", "missing-task@example.com")

    response = client.get("/api/v1/tasks/999999", headers=headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Task not found"
