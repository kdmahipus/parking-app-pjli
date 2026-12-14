"""Iteration 44: verify /api/system/db-info reflects the LIVE fell-back adapter (mongodb)."""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://cebuana-parking--74n92tea.preview.emergentagent.com").rstrip("/")
ADMIN_EMAIL = "admin.test@cebuana.com"
ADMIN_PASSWORD = "Test123!"


@pytest.fixture(scope="module")
def token():
    r = requests.post(f"{BASE_URL}/api/auth/login",
                      json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=30)
    assert r.status_code == 200, f"login failed {r.status_code}: {r.text}"
    data = r.json()
    assert "access_token" in data, f"no access_token in login response: {data}"
    return data["access_token"]


@pytest.fixture(scope="module")
def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_features_public():
    r = requests.get(f"{BASE_URL}/api/system/features", timeout=30)
    assert r.status_code == 200, r.text
    body = r.json()
    assert isinstance(body, dict)
    # Expect three flags per problem statement
    assert len(body) >= 3, f"expected >=3 flags, got {body}"


def test_login_returns_access_token(token):
    assert isinstance(token, str) and len(token) > 10


def test_buildings_list(auth_headers):
    r = requests.get(f"{BASE_URL}/api/buildings", headers=auth_headers, timeout=30)
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), list)


def test_db_info_reports_live_mongodb(auth_headers):
    r = requests.get(f"{BASE_URL}/api/system/db-info", headers=auth_headers, timeout=30)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("db_type") == "mongodb", f"expected mongodb (live fallback), got {body}"
    assert body.get("label") == "MongoDB", body
    assert body.get("connected") is True, body
    assert "host" in body and body["host"], body
    # ensure no couchbase error surfaced
    assert "couchbase not connected" not in str(body).lower()


def test_collection_stats_reports_live_mongodb(auth_headers):
    r = requests.get(f"{BASE_URL}/api/system/collection-stats", headers=auth_headers, timeout=60)
    assert r.status_code == 200, r.text
    body = r.json()
    # some implementations wrap the type: check nested or top-level
    db_type = body.get("db_type") or (body.get("database", {}) or {}).get("db_type")
    assert db_type == "mongodb", f"expected mongodb, got {body}"
    assert "couchbase not connected" not in str(body).lower()


def test_reservation_checkin_forbidden_regression(auth_headers):
    # Regression: with attendant-mode default-on, admin doing checkin should get 403.
    # We don't have a real reservation id — use a random uuid; a 403 (or 404) is acceptable,
    # but per spec must be 403.
    fake_id = "00000000-0000-0000-0000-000000000000"
    r = requests.post(f"{BASE_URL}/api/reservations/{fake_id}/checkin",
                      headers=auth_headers, timeout=30)
    # Accept 403 as spec'd. If 404 comes first (id lookup), we still note it.
    assert r.status_code == 403, f"expected 403, got {r.status_code}: {r.text}"


def test_no_couchbase_errors_across_endpoints(auth_headers):
    endpoints = ["/api/system/features",
                 "/api/system/db-info",
                 "/api/system/collection-stats",
                 "/api/buildings"]
    for ep in endpoints:
        r = requests.get(f"{BASE_URL}{ep}", headers=auth_headers, timeout=30)
        assert "couchbase not connected" not in r.text.lower(), f"{ep}: {r.text[:200]}"
