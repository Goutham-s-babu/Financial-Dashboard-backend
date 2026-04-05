import uuid
import pytest
from fastapi.testclient import TestClient

from tests.conftest import TestingSessionLocal
from app.models import Role, User, TokenBlocklist
from app.core.security import hash_password, create_refresh_token


def test_register_success(client: TestClient):
    payload = {
        "email": f"newuser_{uuid.uuid4().hex[:6]}@test.com",
        "password": "Password1",
        "full_name": "New User",
    }
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == payload["email"]
    assert "hashed_password" not in data["user"]


def test_register_duplicate_email(client: TestClient):
    payload = {
        "email": "duplicate@test.com",
        "password": "Password1",
        "full_name": "Dup User",
    }
    client.post("/auth/register", json=payload)
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 409
    assert response.json()["code"] == "EMAIL_CONFLICT"


def test_login_success(client: TestClient):
    email = f"logintest_{uuid.uuid4().hex[:6]}@test.com"
    client.post("/auth/register", json={"email": email, "password": "Password1", "full_name": "Login Test"})
    response = client.post("/auth/login", json={"email": email, "password": "Password1"})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data


def test_login_wrong_password(client: TestClient):
    email = f"wrongpw_{uuid.uuid4().hex[:6]}@test.com"
    client.post("/auth/register", json={"email": email, "password": "Password1", "full_name": "WP Test"})
    response = client.post("/auth/login", json={"email": email, "password": "WrongPassword9"})
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_refresh_token_works(client: TestClient):
    email = f"refresh_{uuid.uuid4().hex[:6]}@test.com"
    reg_resp = client.post("/auth/register", json={"email": email, "password": "Password1", "full_name": "Refresh"})
    refresh_token = reg_resp.json()["refresh_token"]

    import time
    time.sleep(1)

    response = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    # Old refresh token should be rotated (new one is different)
    assert data["refresh_token"] != refresh_token


def test_logout_invalidates_token(client: TestClient):
    email = f"logout_{uuid.uuid4().hex[:6]}@test.com"
    reg_resp = client.post("/auth/register", json={"email": email, "password": "Password1", "full_name": "Logout"})
    refresh_token = reg_resp.json()["refresh_token"]

    # Logout
    logout_resp = client.post("/auth/logout", json={"refresh_token": refresh_token})
    assert logout_resp.status_code == 200
    assert logout_resp.json()["message"] == "Logged out successfully"

    # Try to refresh with invalidated token
    refresh_resp = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_resp.status_code == 401
