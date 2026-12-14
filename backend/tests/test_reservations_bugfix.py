"""Regression tests for /api/reservations KeyError bug + smoke endpoints."""
import os
import requests
from datetime import date, timedelta

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://cebuana-parking--74n92tea.preview.emergentagent.com").rstrip("/")

ADMIN = ("admin.test@cebuana.com", "Test123!")
ATTENDANT = ("attendant.test@cebuana.com", "Test123!")
USER = ("user.test@cebuana.com", "Test123!")


def login(email, password):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"login {email} failed: {r.status_code} {r.text}"
    data = r.json()
    assert "access_token" in data, f"no access_token in {data}"
    return data["access_token"]


def auth_headers(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# --- Auth login smoke ---
def test_login_admin():
    login(*ADMIN)


def test_login_attendant():
    login(*ATTENDANT)


def test_login_user():
    login(*USER)


# --- Reservations list (main bug) ---
def test_admin_list_reservations_no_500():
    token = login(*ADMIN)
    r = requests.get(f"{BASE_URL}/api/reservations", headers=auth_headers(token), timeout=30)
    assert r.status_code == 200, f"admin list failed: {r.status_code} {r.text}"
    data = r.json()
    assert isinstance(data, list), f"expected list, got {type(data)}"
    print(f"Admin got {len(data)} reservations")
    if data:
        for item in data:
            assert "created_at" in item and isinstance(item["created_at"], str) and item["created_at"], \
                f"missing/empty created_at in {item.get('id')}: {item.get('created_at')}"


def test_user_list_reservations_scoped():
    token = login(*USER)
    r = requests.get(f"{BASE_URL}/api/reservations", headers=auth_headers(token), timeout=30)
    assert r.status_code == 200, f"user list failed: {r.status_code} {r.text}"
    data = r.json()
    assert isinstance(data, list)
    # find user id via /api/auth/me if available; else just verify no items belong to admin
    me = requests.get(f"{BASE_URL}/api/auth/me", headers=auth_headers(token), timeout=30)
    if me.status_code == 200:
        my_id = me.json().get("id")
        for item in data:
            assert item["user_id"] == my_id, f"leaked reservation from other user: {item}"


# --- Reservation create + regression ---
def test_user_create_reservation_then_list():
    token = login(*USER)
    headers = auth_headers(token)

    # Discover a slot to book
    buildings = requests.get(f"{BASE_URL}/api/buildings", headers=headers, timeout=30)
    assert buildings.status_code == 200, f"buildings: {buildings.status_code} {buildings.text}"
    blist = buildings.json()
    if not blist:
        import pytest
        pytest.skip("no buildings seeded")
    building_id = blist[0]["id"]

    # Get vehicles for user
    vehicles = requests.get(f"{BASE_URL}/api/vehicles", headers=headers, timeout=30)
    assert vehicles.status_code == 200, f"vehicles: {vehicles.status_code} {vehicles.text}"
    vlist = vehicles.json()
    if not vlist:
        import pytest
        pytest.skip("no vehicles for user")
    vehicle_id = vlist[0]["id"]

    # Get slots
    slots_resp = requests.get(f"{BASE_URL}/api/slots", headers=headers, params={"building_id": building_id}, timeout=30)
    assert slots_resp.status_code == 200, f"slots: {slots_resp.status_code} {slots_resp.text}"
    slots = slots_resp.json()
    active_slots = [s for s in slots if s.get("status") in (None, "available", "active")]
    if not active_slots:
        active_slots = slots
    if not active_slots:
        import pytest
        pytest.skip("no slots")
    slot = active_slots[0]

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    payload = {
        "slot_id": slot["id"],
        "vehicle_id": vehicle_id,
        "building_id": building_id,
        "floor_id": slot.get("floor_id", ""),
        "date": tomorrow,
        "start_time": "09:00",
        "end_time": "10:00",
        "booking_type": "daily",
    }
    create = requests.post(f"{BASE_URL}/api/reservations", headers=headers, json=payload, timeout=30)
    # Accept 200 or 201; if slot conflicts, allow 400 but re-check list still 200
    print(f"Create reservation status={create.status_code} body={create.text[:400]}")
    if create.status_code in (200, 201):
        body = create.json()
        assert "created_at" in body and body["created_at"], f"created_at missing: {body}"

    # Regression: list still 200
    r = requests.get(f"{BASE_URL}/api/reservations", headers=headers, timeout=30)
    assert r.status_code == 200, f"post-create list failed: {r.status_code} {r.text}"


# --- Smoke endpoints from user's 520 screenshot ---
def test_site_content():
    r = requests.get(f"{BASE_URL}/api/site-content", timeout=30)
    assert r.status_code == 200, f"site-content: {r.status_code} {r.text}"


def test_system_features():
    r = requests.get(f"{BASE_URL}/api/system/features", timeout=30)
    assert r.status_code == 200, f"features: {r.status_code} {r.text}"
    data = r.json()
    assert "AI_INSIGHTS_ENABLED" in data
    assert "ATTENDANT_MODE_ENABLED" in data
    assert isinstance(data["AI_INSIGHTS_ENABLED"], bool)
    assert isinstance(data["ATTENDANT_MODE_ENABLED"], bool)


def test_system_db_info():
    r = requests.get(f"{BASE_URL}/api/system/db-info", timeout=30)
    assert r.status_code == 200, f"db-info: {r.status_code} {r.text}"
    data = r.json()
    # Should report mongodb in preview
    adapter = data.get("adapter") or data.get("active_adapter") or data.get("db") or str(data)
    print(f"DB info: {data}")
    assert "mongo" in str(adapter).lower() or "mongo" in str(data).lower(), f"expected mongodb, got {data}"
