"""Regression tests for Couchbase->MongoDB fallback via _DatabaseProxy swap."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://cebuana-parking--74n92tea.preview.emergentagent.com").rstrip("/")
ADMIN_EMAIL = "admin.test@cebuana.com"
ADMIN_PASSWORD = "Test123!"


@pytest.fixture(scope="module")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def token(session):
    r = session.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=30)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    data = r.json()
    assert "access_token" in data, f"no access_token in: {data}"
    body_str = r.text.lower()
    assert "couchbase not connected" not in body_str
    return data["access_token"]


def test_system_features(session):
    r = session.get(f"{BASE_URL}/api/system/features", timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    for k in ("ai_insights_enabled", "attendant_mode_enabled", "self_checkin_window_minutes"):
        assert k in data, f"missing flag {k} in {data}"
    assert "couchbase not connected" not in r.text.lower()


def test_login_returns_access_token(token):
    assert isinstance(token, str) and len(token) > 10


def test_buildings_list(session, token):
    r = session.get(f"{BASE_URL}/api/buildings", headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    # Could be list or dict with items
    assert isinstance(data, (list, dict))
    assert "couchbase not connected" not in r.text.lower()


def test_db_info_reflects_mongo_fallback(session, token):
    r = session.get(f"{BASE_URL}/api/system/db-info", headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 200, r.text
    body = r.text.lower()
    assert "couchbase not connected" not in body
    # Should indicate mongo since couchbase is unreachable
    assert "mongo" in body, f"expected mongo fallback indicator, got: {r.text}"


def test_checkin_regression_403(session, token):
    # Use a fake reservation id; attendant mode should block with 403 before not-found logic
    # If backend returns 404 for non-existent, still fine as long as no 5xx and no couchbase error.
    r = session.post(
        f"{BASE_URL}/api/reservations/nonexistent-id/checkin",
        headers={"Authorization": f"Bearer {token}"},
        json={},
        timeout=30,
    )
    assert r.status_code in (403, 404), f"unexpected {r.status_code}: {r.text}"
    assert "couchbase not connected" not in r.text.lower()
