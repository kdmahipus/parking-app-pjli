"""Verify GET /api/reservations returns 200 for all roles after created_at KeyError fix."""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://cebuana-parking--74n92tea.preview.emergentagent.com").rstrip("/")

CREDS = {
    "admin": ("admin.test@cebuana.com", "Test123!"),
    "user": ("user.test@cebuana.com", "Test123!"),
    "attendant": ("attendant.test@cebuana.com", "Test123!"),
}


def login(email, password):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"Login failed for {email}: {r.status_code} {r.text}"
    data = r.json()
    assert "access_token" in data
    return data["access_token"]


@pytest.mark.parametrize("role", ["admin", "user", "attendant"])
def test_get_reservations_returns_200(role):
    email, pw = CREDS[role]
    token = login(email, pw)
    r = requests.get(f"{BASE_URL}/api/reservations", headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 200, f"[{role}] expected 200, got {r.status_code}: {r.text[:500]}"
    data = r.json()
    # Response can be list or dict with items
    items = data if isinstance(data, list) else data.get("items") or data.get("reservations") or []
    print(f"[{role}] got {len(items)} reservations")
    # created_at must exist and not be null for every record
    for it in items:
        assert "created_at" in it, f"[{role}] missing created_at in item: {it}"
        assert it["created_at"], f"[{role}] null/empty created_at in item: {it}"
        assert isinstance(it["created_at"], str)


def test_admin_has_nonempty_reservations():
    token = login(*CREDS["admin"])
    r = requests.get(f"{BASE_URL}/api/reservations", headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    items = data if isinstance(data, list) else data.get("items") or data.get("reservations") or []
    assert len(items) >= 1, "Admin should see at least 1 reservation"
