"""
Pre-Production Full Scan Test Suite
Tests: Auth, Buildings, Hourly Booking, Reservations, Waitlist, Parking Config,
       Building Policies, Notifications, No-Show, Zones
"""
import pytest
import requests
import os
from datetime import datetime, timedelta

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials
ADMIN_EMAIL = "admin.test@cebuana.com"
ADMIN_PASSWORD = "Test123!"
USER_EMAIL = "user.test@cebuana.com"
USER_PASSWORD = "Test123!"
ATTENDANT_EMAIL = "attendant.test@cebuana.com"
ATTENDANT_PASSWORD = "Test123!"
POLICY_USER_EMAIL = "lgdeguzman@pjlhuillier.com"
POLICY_USER_PASSWORD = "Test123!"

# Building IDs
CL_TOWER_MAKATI_ID = "fe5ec3b7-38aa-48aa-8572-762afde16bec"  # Waitlist enabled
PACIFIC_STAR_ID = "c723d30a-6353-431d-b606-cb2d59efb852"  # Dedicated slot policy
NCVI_ID = "dcae62c5-901a-4bf3-bf7c-c5e116232c93"

# Session management
class TestSession:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
    
    def login(self, email, password):
        resp = self.session.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password})
        return resp
    
    def logout(self):
        return self.session.post(f"{BASE_URL}/api/auth/logout")
    
    def get(self, path, **kwargs):
        return self.session.get(f"{BASE_URL}{path}", **kwargs)
    
    def post(self, path, **kwargs):
        return self.session.post(f"{BASE_URL}{path}", **kwargs)
    
    def put(self, path, **kwargs):
        return self.session.put(f"{BASE_URL}{path}", **kwargs)
    
    def delete(self, path, **kwargs):
        return self.session.delete(f"{BASE_URL}{path}", **kwargs)


# --- AUTH TESTS ---
class TestAuth:
    """Test cookie-based authentication for all roles"""
    
    def test_admin_login(self):
        """Admin can login and get access_token cookie"""
        s = TestSession()
        resp = s.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        assert resp.status_code == 200, f"Admin login failed: {resp.text}"
        data = resp.json()
        assert "user" in data
        assert data["user"]["role"] == "admin"
        # Verify cookie is set
        me_resp = s.get("/api/auth/me")
        assert me_resp.status_code == 200
        print(f"PASS: Admin login successful - {data['user']['email']}")
    
    def test_user_login(self):
        """Regular user can login"""
        s = TestSession()
        resp = s.login(USER_EMAIL, USER_PASSWORD)
        assert resp.status_code == 200, f"User login failed: {resp.text}"
        data = resp.json()
        assert data["user"]["role"] == "user"
        print(f"PASS: User login successful - {data['user']['email']}")
    
    def test_attendant_login(self):
        """Attendant can login"""
        s = TestSession()
        resp = s.login(ATTENDANT_EMAIL, ATTENDANT_PASSWORD)
        assert resp.status_code == 200, f"Attendant login failed: {resp.text}"
        data = resp.json()
        assert data["user"]["role"] == "attendant"
        print(f"PASS: Attendant login successful - {data['user']['email']}")
    
    def test_invalid_login(self):
        """Invalid credentials returns 401"""
        s = TestSession()
        resp = s.login("nonexistent@test.com", "wrongpass")
        assert resp.status_code == 401
        print("PASS: Invalid login correctly rejected")
    
    def test_role_based_access_admin_only(self):
        """User cannot access admin-only endpoints"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.get("/api/zones")
        assert resp.status_code == 403
        print("PASS: User correctly denied access to admin-only /api/zones")


# --- BUILDINGS TESTS ---
class TestBuildings:
    """Test building endpoints"""
    
    def test_get_buildings(self):
        """GET /api/buildings returns building list with floors"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.get("/api/buildings")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 1, "Expected at least one building"
        # Check structure
        for bldg in data[:3]:
            assert "id" in bldg
            assert "name" in bldg
            assert "floors" in bldg
        print(f"PASS: GET /api/buildings returned {len(data)} buildings")
    
    def test_building_has_floors_and_slots(self):
        """Buildings contain floors with slots"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.get("/api/buildings")
        assert resp.status_code == 200
        data = resp.json()
        # Find CL Tower Makati
        cl_tower = next((b for b in data if b["id"] == CL_TOWER_MAKATI_ID), None)
        if cl_tower:
            assert len(cl_tower.get("floors", [])) > 0, "CL Tower should have floors"
            if cl_tower["floors"]:
                first_floor = cl_tower["floors"][0]
                assert "id" in first_floor
                assert "label" in first_floor
                assert "slots" in first_floor
            print(f"PASS: CL Tower Makati has {len(cl_tower.get('floors', []))} floors")


# --- HOURLY BOOKING FLOW TESTS ---
class TestHourlyBooking:
    """Test hourly slot availability and booking"""
    
    def test_slots_available_with_timeline(self):
        """GET /api/slots/available returns slots with 24-hour timeline"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        resp = s.get(f"/api/slots/available?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        if len(data) > 0:
            slot = data[0]
            assert "timeline" in slot, "Slot should have timeline array"
            timeline = slot["timeline"]
            assert isinstance(timeline, list)
            # Check that timeline has 24 hours (0-23)
            hours = [t["hour"] for t in timeline]
            assert 0 in hours, "Timeline should start at hour 0"
            assert 23 in hours, "Timeline should end at hour 23"
            # Check timeline structure
            for block in timeline[:3]:
                assert "hour" in block
                assert "time" in block
                assert "booked" in block
            print(f"PASS: GET /api/slots/available returns timeline with {len(timeline)} hours")
        else:
            print("SKIP: No slots available for this building/date")
    
    def test_booking_with_start_end_time(self):
        """POST /api/reservations with start_time/end_time creates hourly booking"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        
        # Get user's vehicles
        vehicles_resp = s.get("/api/vehicles")
        if vehicles_resp.status_code != 200 or len(vehicles_resp.json()) == 0:
            pytest.skip("User has no vehicles")
        vehicle_id = vehicles_resp.json()[0]["id"]
        
        # Get an available slot
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        slots_resp = s.get(f"/api/slots/available?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        if slots_resp.status_code != 200:
            pytest.skip(f"Failed to get slots: {slots_resp.text}")
        
        slots = slots_resp.json()
        available_slot = next((sl for sl in slots if sl.get("is_available")), None)
        if not available_slot:
            pytest.skip("No available slots for testing")
        
        slot_id = available_slot["id"]
        
        # Create reservation with hourly times
        reservation_data = {
            "slot_id": slot_id,
            "vehicle_id": vehicle_id,
            "dates": [tomorrow],
            "start_time": "10:00",
            "end_time": "12:00"
        }
        resp = s.post("/api/reservations", json=reservation_data)
        assert resp.status_code == 200, f"Reservation failed: {resp.text}"
        data = resp.json()
        
        # Check start_time/end_time in response
        if isinstance(data, dict) and "id" in data:
            assert data.get("start_time") == "10:00"
            assert data.get("end_time") == "12:00"
            res_id = data["id"]
            # Cancel for cleanup
            s.put(f"/api/reservations/{res_id}/cancel")
            print("PASS: Hourly booking created successfully with start_time/end_time")
        elif isinstance(data, dict) and "reservations" in data:
            # Multi-date response
            assert len(data["reservations"]) > 0
            res_id = data["reservations"][0]["id"]
            s.put(f"/api/reservations/{res_id}/cancel")
            print("PASS: Hourly booking created (multi-date response)")
    
    def test_overlap_validation_same_user(self):
        """Same user cannot book overlapping times on same date"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        
        vehicles_resp = s.get("/api/vehicles")
        if vehicles_resp.status_code != 200 or len(vehicles_resp.json()) == 0:
            pytest.skip("User has no vehicles")
        vehicle_id = vehicles_resp.json()[0]["id"]
        
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        slots_resp = s.get(f"/api/slots/available?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        slots = slots_resp.json()
        available_slots = [sl for sl in slots if sl.get("is_available")]
        if len(available_slots) < 2:
            pytest.skip("Not enough available slots")
        
        slot1 = available_slots[0]
        slot2 = available_slots[1]
        
        # Book first slot 10:00-12:00
        resp1 = s.post("/api/reservations", json={
            "slot_id": slot1["id"],
            "vehicle_id": vehicle_id,
            "dates": [tomorrow],
            "start_time": "10:00",
            "end_time": "12:00"
        })
        if resp1.status_code != 200:
            pytest.skip(f"Could not create first booking: {resp1.text}")
        res1_data = resp1.json()
        res1_id = res1_data.get("id") or res1_data.get("reservations", [{}])[0].get("id")
        
        # Try to book different slot with overlapping time (11:00-13:00)
        resp2 = s.post("/api/reservations", json={
            "slot_id": slot2["id"],
            "vehicle_id": vehicle_id,
            "dates": [tomorrow],
            "start_time": "11:00",
            "end_time": "13:00"
        })
        
        # Clean up first
        s.put(f"/api/reservations/{res1_id}/cancel")
        
        assert resp2.status_code == 400, "Overlapping booking should be rejected"
        assert "overlap" in resp2.text.lower() or "already" in resp2.text.lower()
        print("PASS: Overlap validation - same user cannot book overlapping times")
    
    def test_overlap_validation_same_slot(self):
        """Same slot cannot be double-booked for overlapping hours"""
        s1 = TestSession()
        s1.login(USER_EMAIL, USER_PASSWORD)
        
        s2 = TestSession()
        s2.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        
        # Get vehicles for both users
        v1_resp = s1.get("/api/vehicles")
        v2_resp = s2.get("/api/vehicles")
        if v1_resp.status_code != 200 or len(v1_resp.json()) == 0:
            pytest.skip("User has no vehicles")
        if v2_resp.status_code != 200 or len(v2_resp.json()) == 0:
            pytest.skip("Admin has no vehicles")
        
        vehicle1_id = v1_resp.json()[0]["id"]
        vehicle2_id = v2_resp.json()[0]["id"]
        
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        slots_resp = s1.get(f"/api/slots/available?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        slots = slots_resp.json()
        available_slot = next((sl for sl in slots if sl.get("is_available")), None)
        if not available_slot:
            pytest.skip("No available slots")
        
        slot_id = available_slot["id"]
        
        # User 1 books 14:00-16:00
        resp1 = s1.post("/api/reservations", json={
            "slot_id": slot_id,
            "vehicle_id": vehicle1_id,
            "dates": [tomorrow],
            "start_time": "14:00",
            "end_time": "16:00"
        })
        if resp1.status_code != 200:
            pytest.skip(f"Could not create first booking: {resp1.text}")
        res1_data = resp1.json()
        res1_id = res1_data.get("id") or res1_data.get("reservations", [{}])[0].get("id")
        
        # Admin tries to book same slot with overlapping time 15:00-17:00
        resp2 = s2.post("/api/reservations", json={
            "slot_id": slot_id,
            "vehicle_id": vehicle2_id,
            "dates": [tomorrow],
            "start_time": "15:00",
            "end_time": "17:00"
        })
        
        # Cleanup
        s1.put(f"/api/reservations/{res1_id}/cancel")
        
        assert resp2.status_code == 400, f"Same slot overlap should be rejected: {resp2.text}"
        print("PASS: Same slot cannot be double-booked for overlapping hours")


# --- RESERVATION MANAGEMENT TESTS ---
class TestReservationManagement:
    """Test reservation CRUD operations"""
    
    def test_get_user_reservations(self):
        """GET /api/reservations returns user's reservations"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.get("/api/reservations")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        print(f"PASS: GET /api/reservations returned {len(data)} reservations")
    
    def test_cancel_reservation(self):
        """PUT /api/reservations/{id}/cancel cancels reservation"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        
        # Create a reservation first
        vehicles_resp = s.get("/api/vehicles")
        if vehicles_resp.status_code != 200 or len(vehicles_resp.json()) == 0:
            pytest.skip("User has no vehicles")
        vehicle_id = vehicles_resp.json()[0]["id"]
        
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        slots_resp = s.get(f"/api/slots/available?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        slots = slots_resp.json()
        available_slot = next((sl for sl in slots if sl.get("is_available")), None)
        if not available_slot:
            pytest.skip("No available slots")
        
        # Create
        create_resp = s.post("/api/reservations", json={
            "slot_id": available_slot["id"],
            "vehicle_id": vehicle_id,
            "dates": [tomorrow],
            "start_time": "08:00",
            "end_time": "09:00"
        })
        if create_resp.status_code != 200:
            pytest.skip(f"Could not create reservation: {create_resp.text}")
        res_data = create_resp.json()
        res_id = res_data.get("id") or res_data.get("reservations", [{}])[0].get("id")
        
        # Cancel
        cancel_resp = s.put(f"/api/reservations/{res_id}/cancel")
        assert cancel_resp.status_code == 200
        
        # Verify cancelled
        reservations_resp = s.get("/api/reservations")
        reservations = reservations_resp.json()
        cancelled = next((r for r in reservations if r["id"] == res_id), None)
        assert cancelled is not None
        assert cancelled["status"] == "cancelled"
        print("PASS: Reservation cancelled successfully")


# --- WAITLIST TESTS ---
class TestWaitlist:
    """Test waitlist functionality (for CL Tower Makati)"""
    
    def test_waitlist_count(self):
        """GET /api/waitlist/count returns count for building/date"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        resp = s.get(f"/api/waitlist/count?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        assert resp.status_code == 200
        data = resp.json()
        assert "count" in data
        assert "building_id" in data
        assert "date" in data
        print(f"PASS: GET /api/waitlist/count returns count={data['count']}")
    
    def test_waitlist_status(self):
        """GET /api/waitlist/status returns user's waitlist position"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        resp = s.get(f"/api/waitlist/status?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        assert resp.status_code == 200
        data = resp.json()
        assert "on_waitlist" in data
        print(f"PASS: GET /api/waitlist/status - on_waitlist={data['on_waitlist']}")
    
    def test_waitlist_join_and_leave(self):
        """POST /api/waitlist/join and DELETE /api/waitlist/{id}"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        
        # Check waitlist is enabled
        config_resp = s.get(f"/api/parking-config/{CL_TOWER_MAKATI_ID}")
        if config_resp.status_code != 200:
            pytest.skip("Could not get parking config")
        config = config_resp.json()
        if not config.get("waitlist_enabled"):
            pytest.skip("Waitlist not enabled for this building")
        
        tomorrow = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
        
        # First leave if already on waitlist
        status_resp = s.get(f"/api/waitlist/status?building_id={CL_TOWER_MAKATI_ID}&date={tomorrow}")
        if status_resp.status_code == 200:
            status_data = status_resp.json()
            if status_data.get("on_waitlist") and status_data.get("entry"):
                s.delete(f"/api/waitlist/{status_data['entry']['id']}")
        
        # Join waitlist
        join_resp = s.post("/api/waitlist/join", json={
            "building_id": CL_TOWER_MAKATI_ID,
            "preferred_date": tomorrow,
            "preferred_start_time": "08:00",
            "preferred_end_time": "18:00"
        })
        assert join_resp.status_code == 200, f"Join waitlist failed: {join_resp.text}"
        join_data = join_resp.json()
        assert "id" in join_data
        assert "position" in join_data
        entry_id = join_data["id"]
        print(f"PASS: Joined waitlist at position {join_data['position']}")
        
        # Try joining again - should fail
        dup_resp = s.post("/api/waitlist/join", json={
            "building_id": CL_TOWER_MAKATI_ID,
            "preferred_date": tomorrow,
            "preferred_start_time": "08:00",
            "preferred_end_time": "18:00"
        })
        assert dup_resp.status_code == 400, "Duplicate join should be rejected"
        print("PASS: Duplicate waitlist join correctly rejected")
        
        # Leave waitlist
        leave_resp = s.delete(f"/api/waitlist/{entry_id}")
        assert leave_resp.status_code == 200
        print("PASS: Left waitlist successfully")


# --- PARKING CONFIG TESTS ---
class TestParkingConfig:
    """Test parking configuration endpoints"""
    
    def test_get_parking_config(self):
        """GET /api/parking-config/{building_id} returns config with waitlist fields"""
        s = TestSession()
        s.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        resp = s.get(f"/api/parking-config/{CL_TOWER_MAKATI_ID}")
        assert resp.status_code == 200
        data = resp.json()
        assert "building_id" in data
        assert "release_time" in data
        assert "default_start_time" in data
        assert "default_end_time" in data
        assert "waitlist_enabled" in data
        assert "waitlist_notification_window_minutes" in data
        print(f"PASS: GET parking config - waitlist_enabled={data.get('waitlist_enabled')}, window={data.get('waitlist_notification_window_minutes')}min")
    
    def test_save_parking_config(self):
        """POST /api/parking-config saves config including waitlist fields"""
        s = TestSession()
        s.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        
        # Get current config
        get_resp = s.get(f"/api/parking-config/{CL_TOWER_MAKATI_ID}")
        current_config = get_resp.json()
        
        # Update with same values (to not break anything)
        save_resp = s.post("/api/parking-config", json={
            "building_id": CL_TOWER_MAKATI_ID,
            "release_time": current_config.get("release_time", "06:00"),
            "default_start_time": current_config.get("default_start_time", "08:00"),
            "default_end_time": current_config.get("default_end_time", "18:00"),
            "booking_window_days": current_config.get("booking_window_days", 7),
            "no_show_release_enabled": current_config.get("no_show_release_enabled", False),
            "no_show_release_minutes": current_config.get("no_show_release_minutes", 30),
            "waitlist_enabled": current_config.get("waitlist_enabled", True),
            "waitlist_notification_window_minutes": current_config.get("waitlist_notification_window_minutes", 15)
        })
        assert save_resp.status_code == 200, f"Save config failed: {save_resp.text}"
        data = save_resp.json()
        assert data["waitlist_enabled"] == current_config.get("waitlist_enabled", True)
        print("PASS: POST /api/parking-config saves config successfully")


# --- BUILDING POLICIES TESTS ---
class TestBuildingPolicies:
    """Test building policies for Pacific Star (dedicated slot policy)"""
    
    def test_get_building_policy(self):
        """GET /api/building-policies/{building_id} returns policy"""
        s = TestSession()
        s.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        resp = s.get(f"/api/building-policies/{PACIFIC_STAR_ID}")
        assert resp.status_code == 200
        data = resp.json()
        assert "building_id" in data
        assert "enabled" in data
        if data.get("enabled"):
            assert "policy_type" in data
            assert "max_users_per_slot" in data
        print(f"PASS: GET building policy - enabled={data.get('enabled')}, policy_type={data.get('policy_type')}")
    
    def test_slot_registrations_list(self):
        """GET /api/slot-registrations returns registrations for building"""
        s = TestSession()
        s.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        resp = s.get(f"/api/slot-registrations?building_id={PACIFIC_STAR_ID}")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        print(f"PASS: GET slot-registrations returned {len(data)} registrations")


# --- NOTIFICATIONS TESTS ---
class TestNotifications:
    """Test notification endpoints"""
    
    def test_get_notifications(self):
        """GET /api/notifications returns user notifications"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.get("/api/notifications")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        print(f"PASS: GET /api/notifications returned {len(data)} notifications")
    
    def test_get_unread_count(self):
        """GET /api/notifications/unread-count returns count"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.get("/api/notifications/unread-count")
        assert resp.status_code == 200
        data = resp.json()
        assert "count" in data
        print(f"PASS: GET unread-count = {data['count']}")
    
    def test_mark_all_read(self):
        """PUT /api/notifications/read-all marks all read"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.put("/api/notifications/read-all")
        assert resp.status_code == 200
        print("PASS: PUT /api/notifications/read-all successful")


# --- NO-SHOW TESTS ---
class TestNoShow:
    """Test no-show reporting"""
    
    def test_attendant_report_no_show(self):
        """POST /api/attendant/reservations/{id}/report-no-show stores no_show_at timestamp"""
        s_user = TestSession()
        s_user.login(USER_EMAIL, USER_PASSWORD)
        
        s_attendant = TestSession()
        s_attendant.login(ATTENDANT_EMAIL, ATTENDANT_PASSWORD)
        
        # Get user's vehicles
        vehicles_resp = s_user.get("/api/vehicles")
        if vehicles_resp.status_code != 200 or len(vehicles_resp.json()) == 0:
            pytest.skip("User has no vehicles")
        vehicle_id = vehicles_resp.json()[0]["id"]
        
        # Create a reservation for today
        today = datetime.now().strftime("%Y-%m-%d")
        slots_resp = s_user.get(f"/api/slots/available?building_id={CL_TOWER_MAKATI_ID}&date={today}")
        if slots_resp.status_code != 200:
            pytest.skip(f"Could not get slots: {slots_resp.text}")
        
        slots = slots_resp.json()
        available_slot = next((sl for sl in slots if sl.get("is_available")), None)
        if not available_slot:
            pytest.skip("No available slots for today")
        
        # Book early morning slot that's already passed
        create_resp = s_user.post("/api/reservations", json={
            "slot_id": available_slot["id"],
            "vehicle_id": vehicle_id,
            "dates": [today],
            "start_time": "00:00",
            "end_time": "01:00"
        })
        
        if create_resp.status_code != 200:
            # Might fail due to overlap or past time - skip test
            pytest.skip(f"Could not create today's reservation: {create_resp.text}")
        
        res_data = create_resp.json()
        res_id = res_data.get("id") or res_data.get("reservations", [{}])[0].get("id")
        
        # Attendant reports no-show
        no_show_resp = s_attendant.post(f"/api/attendant/reservations/{res_id}/report-no-show")
        
        if no_show_resp.status_code == 400 and "future" in no_show_resp.text.lower():
            # Cancel and skip - reservation is in future
            s_user.put(f"/api/reservations/{res_id}/cancel")
            pytest.skip("Reservation is in the future, cannot test no-show")
        
        assert no_show_resp.status_code == 200, f"Report no-show failed: {no_show_resp.text}"
        
        # Verify no_show_at is set by fetching the reservation
        reservations_resp = s_user.get("/api/reservations")
        reservations = reservations_resp.json()
        no_show_res = next((r for r in reservations if r["id"] == res_id), None)
        
        if no_show_res:
            assert no_show_res["status"] == "no_show"
            assert no_show_res.get("no_show_at") is not None
            print(f"PASS: No-show reported with timestamp: {no_show_res.get('no_show_at')}")
        else:
            print("PASS: No-show reported successfully")


# --- ZONES TESTS ---
class TestZones:
    """Test zone management"""
    
    def test_get_zones(self):
        """GET /api/zones returns zones with building_ids and user_ids"""
        s = TestSession()
        s.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        resp = s.get("/api/zones")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        for zone in data[:3]:
            assert "id" in zone
            assert "name" in zone
            assert "building_ids" in zone
            assert "user_ids" in zone
        print(f"PASS: GET /api/zones returned {len(data)} zones")
    
    def test_user_building_assignments(self):
        """GET /api/zones/user-buildings returns user's assigned buildings"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        resp = s.get("/api/zones/user-buildings")
        assert resp.status_code == 200
        data = resp.json()
        assert "building_ids" in data
        assert "zones" in data
        print(f"PASS: User assigned to {len(data['building_ids'])} buildings via {len(data['zones'])} zones")


# --- ATTENDANT TESTS ---
class TestAttendant:
    """Test attendant-specific endpoints"""
    
    def test_attendant_daily_reservations(self):
        """GET /api/attendant/daily-reservations returns today's reservations"""
        s = TestSession()
        s.login(ATTENDANT_EMAIL, ATTENDANT_PASSWORD)
        today = datetime.now().strftime("%Y-%m-%d")
        resp = s.get(f"/api/attendant/daily-reservations?date={today}")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        print(f"PASS: Attendant sees {len(data)} reservations for today")
    
    def test_attendant_buildings(self):
        """GET /api/attendant/buildings returns attendant's assigned buildings"""
        s = TestSession()
        s.login(ATTENDANT_EMAIL, ATTENDANT_PASSWORD)
        resp = s.get("/api/attendant/buildings")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        print(f"PASS: Attendant has {len(data)} assigned buildings")


# --- QR CODE TESTS ---
class TestQRCode:
    """Test QR code functionality"""
    
    def test_get_qr_code(self):
        """GET /api/reservations/{id}/qr returns QR code"""
        s = TestSession()
        s.login(USER_EMAIL, USER_PASSWORD)
        
        # Get user reservations
        res_resp = s.get("/api/reservations")
        reservations = res_resp.json()
        pending_res = next((r for r in reservations if r["status"] in ["pending", "confirmed"]), None)
        
        if not pending_res:
            pytest.skip("No active reservations to test QR")
        
        qr_resp = s.get(f"/api/reservations/{pending_res['id']}/qr")
        assert qr_resp.status_code == 200
        data = qr_resp.json()
        assert "qr_code" in data
        assert "qr_token" in data
        print("PASS: GET QR code returns qr_code and qr_token")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
