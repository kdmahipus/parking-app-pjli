"""
VAPT Security Fixes Test - Iteration 19
Tests for 3 vulnerabilities being addressed:
1. Session hijacking via cookie copy - fixed with device fingerprint + session revocation
2. Plaintext password in DOM - fixed by clearing after submission (frontend test)
3. PII disclosure in /auth/me - fixed by removing email from response

Note: Using Authorization header instead of cookie due to Secure flag on localhost
"""

import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'http://localhost:8001').rstrip('/')

# Test credentials
ADMIN_CREDS = {"email": "admin.test@cebuana.com", "password": "Test123!"}
USER_CREDS = {"email": "user.test@cebuana.com", "password": "Test123!"}
ATTENDANT_CREDS = {"email": "attendant.test@cebuana.com", "password": "Test123!"}


def login_and_get_token(credentials: dict, user_agent: str = "TestBrowser/1.0") -> tuple:
    """Login and return (token, login_data)"""
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "User-Agent": user_agent
    })
    response = session.post(f"{BASE_URL}/api/auth/login", json=credentials)
    if response.status_code == 200:
        data = response.json()
        return data.get("access_token"), data
    return None, response


def make_authed_request(method: str, endpoint: str, token: str, user_agent: str, **kwargs):
    """Make authenticated request with token and User-Agent"""
    headers = {
        "Authorization": f"Bearer {token}",
        "User-Agent": user_agent,
        "Content-Type": "application/json"
    }
    headers.update(kwargs.pop("headers", {}))
    return requests.request(method, f"{BASE_URL}{endpoint}", headers=headers, **kwargs)


class TestVAPTFix1_SessionHijackingPrevention:
    """VULN 1: Session hijacking prevention with device fingerprint + session revocation"""
    
    def test_01_login_creates_session_and_returns_email(self):
        """POST /api/auth/login should create session and return email in user object"""
        token, data = login_and_get_token(ADMIN_CREDS, "LoginTest/1.0")
        
        assert token is not None, f"Login failed: {data}"
        assert isinstance(data, dict), "Response should be dict"
        
        # Verify login response includes email (needed for frontend)
        assert "user" in data, "Login response should contain user object"
        assert "email" in data["user"], "Login response user object should include email"
        assert data["user"]["email"] == ADMIN_CREDS["email"], "Email should match login credentials"
        
        # Verify access_token is returned
        assert "access_token" in data, "Login response should contain access_token"
        
        print(f"PASS: Login creates session and returns email: {data['user']['email']}")
    
    def test_02_auth_me_with_same_user_agent_works(self):
        """GET /api/auth/me with same User-Agent should work"""
        time.sleep(0.5)
        
        token, data = login_and_get_token(ADMIN_CREDS, "SameUATest/1.0")
        assert token, f"Login failed: {data}"
        
        # Access /auth/me with same User-Agent
        response = make_authed_request("GET", "/api/auth/me", token, "SameUATest/1.0")
        assert response.status_code == 200, f"GET /auth/me failed: {response.text}"
        
        me_data = response.json()
        assert "first_name" in me_data, "/auth/me should return first_name"
        
        print("PASS: /auth/me works with same User-Agent")
    
    def test_03_auth_me_with_different_user_agent_returns_401(self):
        """GET /api/auth/me with DIFFERENT User-Agent should return 401 'device mismatch'"""
        time.sleep(0.5)
        
        # Login with original User-Agent
        token, data = login_and_get_token(USER_CREDS, "OriginalDevice/1.0")
        assert token, f"Login failed: {data}"
        
        # Try to access /auth/me with DIFFERENT User-Agent (simulating hijack attempt)
        response = make_authed_request("GET", "/api/auth/me", token, "AttackerDevice/2.0")
        
        assert response.status_code == 401, f"Expected 401 for device mismatch, got {response.status_code}"
        
        error_detail = response.json().get("detail", "")
        assert "device mismatch" in error_detail.lower(), f"Expected 'device mismatch' in error, got: {error_detail}"
        
        print("PASS: Different User-Agent returns 401 'device mismatch' - hijacking prevented")
    
    def test_04_logout_revokes_session(self):
        """POST /api/auth/logout should revoke the session"""
        time.sleep(0.5)
        
        # Login
        token, data = login_and_get_token(ATTENDANT_CREDS, "LogoutTest/1.0")
        assert token, f"Login failed: {data}"
        
        # Verify /auth/me works before logout
        me_before = make_authed_request("GET", "/api/auth/me", token, "LogoutTest/1.0")
        assert me_before.status_code == 200, "Should access /auth/me before logout"
        
        # Logout
        logout_resp = make_authed_request("POST", "/api/auth/logout", token, "LogoutTest/1.0")
        assert logout_resp.status_code == 200, f"Logout failed: {logout_resp.text}"
        
        # Try to reuse the token after logout (replay attack)
        me_after = make_authed_request("GET", "/api/auth/me", token, "LogoutTest/1.0")
        
        assert me_after.status_code == 401, f"Expected 401 for revoked session, got {me_after.status_code}"
        
        error_detail = me_after.json().get("detail", "")
        assert "revoked" in error_detail.lower(), f"Expected 'revoked' in error, got: {error_detail}"
        
        print("PASS: Session revoked after logout, replay attack prevented")


class TestVAPTFix3_PIIDisclosure:
    """VULN 3: PII disclosure in /auth/me - email should NOT be returned"""
    
    def test_05_auth_me_does_not_return_email(self):
        """GET /api/auth/me should NOT return email field"""
        time.sleep(0.5)
        
        token, data = login_and_get_token(ADMIN_CREDS, "PIITest/1.0")
        assert token, f"Login failed: {data}"
        
        response = make_authed_request("GET", "/api/auth/me", token, "PIITest/1.0")
        assert response.status_code == 200, f"GET /auth/me failed: {response.text}"
        
        me_data = response.json()
        
        # CRITICAL: email must NOT be in response
        assert "email" not in me_data, f"SECURITY FAIL: /auth/me returns email. Keys: {list(me_data.keys())}"
        
        # company and created_at should also be excluded
        assert "company" not in me_data, "/auth/me should NOT return company"
        assert "created_at" not in me_data, "/auth/me should NOT return created_at"
        
        print(f"PASS: /auth/me does not return email. Fields: {list(me_data.keys())}")
    
    def test_06_auth_me_response_structure(self):
        """Verify AuthMeResponse has correct minimal fields"""
        time.sleep(0.5)
        
        token, data = login_and_get_token(ADMIN_CREDS, "StructureTest/1.0")
        assert token, f"Login failed: {data}"
        
        response = make_authed_request("GET", "/api/auth/me", token, "StructureTest/1.0")
        assert response.status_code == 200
        
        me_data = response.json()
        
        # Expected fields in AuthMeResponse
        expected_fields = {
            "id", "first_name", "last_name", "role",
            "assigned_buildings", "main_building", "tags",
            "is_blocked", "must_change_password"
        }
        
        actual_fields = set(me_data.keys())
        
        # Verify all expected fields present
        missing = expected_fields - actual_fields
        assert len(missing) == 0, f"Missing expected fields: {missing}"
        
        # Verify no PII leak
        pii_fields = {"email", "company", "created_at", "password"}
        leaked = actual_fields.intersection(pii_fields)
        assert len(leaked) == 0, f"SECURITY FAIL: PII leaked: {leaked}"
        
        print(f"PASS: AuthMeResponse structure correct: {actual_fields}")
    
    def test_07_login_response_includes_full_user_data(self):
        """Login response should include full UserResponse with email (needed for frontend)"""
        time.sleep(0.5)
        
        token, data = login_and_get_token(ADMIN_CREDS, "LoginFullTest/1.0")
        assert token, f"Login failed: {data}"
        
        user = data.get("user", {})
        
        # Login SHOULD return email (for frontend to store)
        assert "email" in user, "Login user response should include email"
        assert "first_name" in user, "Login user response should include first_name"
        assert "last_name" in user, "Login user response should include last_name"
        assert "role" in user, "Login user response should include role"
        assert "created_at" in user, "Login user response should include created_at"
        
        print(f"PASS: Login returns full user object with email: {user.get('email')}")


class TestExistingFlowsWork:
    """Verify VAPT fixes don't break existing functionality"""
    
    def test_08_admin_endpoints_still_work(self):
        """Admin should still be able to access protected routes"""
        time.sleep(0.5)
        
        token, data = login_and_get_token(ADMIN_CREDS, "AdminFlowTest/1.0")
        assert token, f"Login failed: {data}"
        
        # Access admin endpoints
        users_resp = make_authed_request("GET", "/api/users", token, "AdminFlowTest/1.0")
        assert users_resp.status_code == 200, f"Admin should access /users: {users_resp.text}"
        
        buildings_resp = make_authed_request("GET", "/api/buildings", token, "AdminFlowTest/1.0")
        assert buildings_resp.status_code == 200, f"Admin should access /buildings"
        
        print("PASS: Admin can still access protected routes")
    
    def test_09_user_endpoints_still_work(self):
        """User should still be able to access their data"""
        time.sleep(0.5)
        
        token, data = login_and_get_token(USER_CREDS, "UserFlowTest/1.0")
        assert token, f"Login failed: {data}"
        
        # Access user endpoints
        reservations_resp = make_authed_request("GET", "/api/reservations", token, "UserFlowTest/1.0")
        assert reservations_resp.status_code == 200, f"User should access /reservations"
        
        vehicles_resp = make_authed_request("GET", "/api/vehicles", token, "UserFlowTest/1.0")
        assert vehicles_resp.status_code == 200, f"User should access /vehicles"
        
        print("PASS: User can still access protected routes")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
