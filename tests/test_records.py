import uuid
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _record_payload(cat_id: str, rtype: str = "income", days_ago: int = 1) -> dict:
    return {
        "amount": "100.00",
        "type": rtype,
        "category_id": cat_id,
        "description": "Test record",
        "date": str(date.today() - timedelta(days=days_ago)),
    }


def test_viewer_can_get_records(client: TestClient, viewer_token, sample_records):
    response = client.get("/records/", headers=_auth(viewer_token))
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "size" in data
    assert "pages" in data


def test_viewer_cannot_post_record(client: TestClient, viewer_token, income_category_id):
    payload = _record_payload(income_category_id)
    response = client.post("/records/", json=payload, headers=_auth(viewer_token))
    assert response.status_code == 403


def test_analyst_can_post_record(client: TestClient, analyst_token, income_category_id):
    payload = _record_payload(income_category_id)
    response = client.post("/records/", json=payload, headers=_auth(analyst_token))
    assert response.status_code == 201
    data = response.json()
    assert data["amount"] == "100.00"
    assert data["type"] == "income"


def test_analyst_cannot_delete_record(client: TestClient, analyst_token, sample_records):
    record_id = sample_records[0]
    response = client.delete(f"/records/{record_id}", headers=_auth(analyst_token))
    assert response.status_code == 403


def test_admin_can_soft_delete(client: TestClient, admin_token, analyst_token, income_category_id):
    # Create a record to delete
    create_resp = client.post(
        "/records/", json=_record_payload(income_category_id), headers=_auth(analyst_token)
    )
    record_id = create_resp.json()["id"]

    response = client.delete(f"/records/{record_id}", headers=_auth(admin_token))
    assert response.status_code == 200
    assert response.json()["is_deleted"] is True


def test_admin_can_restore(client: TestClient, admin_token, sample_records):
    # sample_records[2] was created as deleted
    deleted_id = sample_records[2]
    response = client.patch(f"/records/{deleted_id}/restore", headers=_auth(admin_token))
    assert response.status_code == 200
    assert response.json()["is_deleted"] is False


def test_filter_by_type(client: TestClient, viewer_token, sample_records):
    response = client.get("/records/?type=income", headers=_auth(viewer_token))
    assert response.status_code == 200
    items = response.json()["items"]
    assert all(item["type"] == "income" for item in items)


def test_filter_by_date_range(client: TestClient, viewer_token, sample_records):
    date_from = str(date.today() - timedelta(days=10))
    date_to = str(date.today())
    response = client.get(
        f"/records/?date_from={date_from}&date_to={date_to}",
        headers=_auth(viewer_token),
    )
    assert response.status_code == 200
    assert response.json()["total"] >= 0


def test_search_by_description(client: TestClient, viewer_token, sample_records):
    response = client.get("/records/?search=salary", headers=_auth(viewer_token))
    assert response.status_code == 200
    items = response.json()["items"]
    assert all("salary" in (item.get("description") or "").lower() for item in items)


def test_pagination_structure(client: TestClient, viewer_token, sample_records):
    response = client.get("/records/?page=1&size=1", headers=_auth(viewer_token))
    assert response.status_code == 200
    data = response.json()
    assert data["page"] == 1
    assert data["size"] == 1
    assert len(data["items"]) <= 1
    assert "pages" in data
    assert "total" in data


def test_future_date_rejected(client: TestClient, analyst_token, income_category_id):
    payload = {
        "amount": "100.00",
        "type": "income",
        "category_id": income_category_id,
        "description": "Future record",
        "date": str(date.today() + timedelta(days=1)),
    }
    response = client.post("/records/", json=payload, headers=_auth(analyst_token))
    assert response.status_code == 422


def test_negative_amount_rejected(client: TestClient, analyst_token, income_category_id):
    payload = {
        "amount": "-50.00",
        "type": "income",
        "category_id": income_category_id,
        "description": "Negative",
        "date": str(date.today() - timedelta(days=1)),
    }
    response = client.post("/records/", json=payload, headers=_auth(analyst_token))
    assert response.status_code == 422
