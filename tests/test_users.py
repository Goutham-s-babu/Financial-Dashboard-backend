import uuid
import pytest
from fastapi.testclient import TestClient

from tests.conftest import TestingSessionLocal
from app.models import User, Role
from app.core.security import hash_password


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_viewer_cannot_access_users_list(client: TestClient, viewer_token):
    response = client.get("/users/", headers=_auth(viewer_token))
    assert response.status_code == 403


def test_admin_can_list_users(client: TestClient, admin_token, admin_user):
    response = client.get("/users/", headers=_auth(admin_token))
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert any(u["email"] == admin_user.email for u in data["items"])


def test_admin_can_change_role(client: TestClient, admin_token, viewer_user):
    response = client.patch(
        f"/users/{viewer_user.id}/role",
        json={"role_name": "analyst"},
        headers=_auth(admin_token),
    )
    assert response.status_code == 200
    assert response.json()["role"]["name"] == "analyst"

    # Restore original role
    client.patch(
        f"/users/{viewer_user.id}/role",
        json={"role_name": "viewer"},
        headers=_auth(admin_token),
    )


def test_admin_can_deactivate_user(client: TestClient, admin_token, viewer_user):
    response = client.patch(
        f"/users/{viewer_user.id}/status",
        json={"is_active": False},
        headers=_auth(admin_token),
    )
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    # Re-activate
    client.patch(
        f"/users/{viewer_user.id}/status",
        json={"is_active": True},
        headers=_auth(admin_token),
    )


def test_deactivated_user_cannot_login(client: TestClient, admin_token):
    """Create a new user, deactivate them, verify they cannot login."""
    email = f"deactivate_{uuid.uuid4().hex[:6]}@test.com"
    # Register user
    reg_resp = client.post(
        "/auth/register",
        json={"email": email, "password": "Password1", "full_name": "ToDeactivate"},
    )
    assert reg_resp.status_code == 201
    user_id = reg_resp.json()["user"]["id"]

    # Admin deactivates
    deact_resp = client.patch(
        f"/users/{user_id}/status",
        json={"is_active": False},
        headers=_auth(admin_token),
    )
    assert deact_resp.status_code == 200

    # Try to login
    login_resp = client.post("/auth/login", json={"email": email, "password": "Password1"})
    assert login_resp.status_code == 401
    assert login_resp.json()["code"] == "ACCOUNT_INACTIVE"


def test_get_me(client: TestClient, analyst_token, analyst_user):
    response = client.get("/users/me", headers=_auth(analyst_token))
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == analyst_user.email
    assert "hashed_password" not in data


def test_admin_can_create_user(client: TestClient, admin_token):
    email = f"created_{uuid.uuid4().hex[:6]}@test.com"
    payload = {
        "email": email,
        "password": "Password1",
        "full_name": "Created User",
        "role_name": "analyst",
    }
    response = client.post("/users/", json=payload, headers=_auth(admin_token))
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == email
    assert data["role"]["name"] == "analyst"
