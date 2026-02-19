"""
VAPT Security Fixes Test - Iteration 19
Tests for 3 vulnerabilities being addressed:
1. Session hijacking via cookie copy - fixed with device fingerprint + session revocation
2. Plaintext password in DOM - fixed by clearing after submission (frontend test)
3. PII disclosure in /auth/me - fixed by removing email from response
"""

import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'http://localhost:8001').rstrip('/')

# Test credentials
ADMIN_CREDS = {"email": "admin.test@cebuana.com", "password": "Test123!"}
USER_CREDS = {"email": "user.test@cebuana.com", "password": "Test123!"}


def create_session_with_ua(user_agent: str) -> requests.Session:
    """Create a requests session with specific User-Agent"""
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "User-Agent": user_agent
    })
    return session


def login_and_get_session(credentials: dict, user_agent: str = "TestBrowser/1.0") -> tuple:
    """Login and return (session, login_data)"""
    session = create_session_with_ua(user_agent)
    response = session.post(f"{BASE_URL}/api/auth/login", json=credentials)
    return session, response


class TestVAPTFix1_SessionHijackingPrevention:
    """VULN 1: Session hijacking prevention with device fingerprint + session revocation"""
    
    def test_01_login_creates_session_and_returns_email(self):
        """POST /api/auth/login should create session and return email in user object"""
        session, response = login_and_get_session(ADMIN_CREDS, "LoginTest/1.0")
        
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        
        # Verify login response includes email (needed for frontend)
        assert "user" in data, "Login response should contain user object"
        assert "email" in data["user"], "Login response user object should include email"
        assert data["user"]["email"] == ADMIN_CREDS["email"], "Email should match login credentials"
        
        # Verify access_token is returned
        assert "access_token" in data, "Login response should contain access_token"
        
        # Verify HttpOnly cookie is set in session
        assert "access_token" in session.cookies, "HttpOnly access_token cookie should be set"
        
        print(f"PASS: Login creates session and returns email: {data['user']['email']}")
    
    def test_02_auth_me_with_same_user_agent_works(self):
        """GET /api/auth/me with same User-Agent should work"""
        time.sleep(0.5)  # Rate limiting protection
        
        session, login_resp = login_and_get_session(ADMIN_CREDS, "SameUATest/1.0")
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        
        # Access /auth/me with same session (same User-Agent)
        me_response = session.get(f"{BASE_URL}/api/auth/me")
        assert me_response.status_code == 200, f"GET /auth/me failed: {me_response.text}"
        
        data = me_response.json()
        assert "first_name" in data, "/auth/me should return first_name"
        
        print("PASS: /auth/me works with same User-Agent")
    
    def test_03_auth_me_with_different_user_agent_returns_401(self):
        """GET /api/auth/me with DIFFERENT User-Agent should return 401 'device mismatch'"""
        time.sleep(0.5)
        
        # Login with original User-Agent
        session, login_resp = login_and_get_session(USER_CREDS, "OriginalDevice/1.0")
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        
        # Get the cookie value
        access_token_cookie = session.cookies.get("access_token")
        assert access_token_cookie, "Should have access_token cookie after login"
        
        # Create new session with DIFFERENT User-Agent (simulating hijack attempt)
        hijack_session = create_session_with_ua("AttackerDevice/2.0")
        hijack_session.cookies.set("access_token", access_token_cookie, domain=requests.utils.urlparse(BASE_URL).hostname)
        
        # Try to access /auth/me with different User-Agent
        me_response = hijack_session.get(f"{BASE_URL}/api/auth/me")
        
        assert me_response.status_code == 401, f"Expected 401 for device mismatch, got {me_response.status_code}: {me_response.text}"
        
        error_detail = me_response.json().get("detail", "")
        assert "device mismatch" in error_detail.lower(), f"Expected 'device mismatch' in error, got: {error_detail}"
        
        print("PASS: Different User-Agent returns 401 'device mismatch'")
    
    def test_04_logout_and_session_revocation(self):
        """POST /api/auth/logout should revoke the session"""
        time.sleep(0.5)
        
        # Login
        session, login_resp = login_and_get_session(USER_CREDS, "LogoutTest/1.0")
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        
        # Verify /auth/me works before logout
        me_before = session.get(f"{BASE_URL}/api/auth/me")
        assert me_before.status_code == 200, "Should access /auth/me before logout"
        
        # Save cookie before logout
        access_token = session.cookies.get("access_token")
        
        # Logout
        logout_resp = session.post(f"{BASE_URL}/api/auth/logout")
        assert logout_resp.status_code == 200, f"Logout failed: {logout_resp.text}"
        
        # Try to reuse the old token (replay attack)
        replay_session = create_session_with_ua("LogoutTest/1.0")  # Same UA
        replay_session.cookies.set("access_token", access_token, domain=requests.utils.urlparse(BASE_URL).hostname)
        
        me_after = replay_session.get(f"{BASE_URL}/api/auth/me")
        
        assert me_after.status_code == 401, f"Expected 401 for revoked session, got {me_after.status_code}"
        
        error_detail = me_after.json().get("detail", "")
        assert "revoked" in error_detail.lower(), f"Expected 'revoked' in error, got: {error_detail}"
        
        print("PASS: Session revoked after logout, replay attack prevented")


class TestVAPTFix3_PIIDisclosure:
    """VULN 3: PII disclosure in /auth/me - email should NOT be returned"""
    
    def test_05_auth_me_does_not_return_email(self):
        """GET /api/auth/me should NOT return email field"""
        time.sleep(0.5)
        
        session, login_resp = login_and_get_session(ADMIN_CREDS, "PIITest/1.0")
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        
        me_response = session.get(f"{BASE_URL}/api/auth/me")
        assert me_response.status_code == 200, f"GET /auth/me failed: {me_response.text}"
        
        data = me_response.json()
        
        # CRITICAL: email must NOT be in response
        assert "email" not in data, f"SECURITY FAIL: /auth/me returns email. Keys: {list(data.keys())}"
        
        # company and created_at should also be excluded
        assert "company" not in data, "/auth/me should NOT return company"
        assert "created_at" not in data, "/auth/me should NOT return created_at"
        
        print(f"PASS: /auth/me does not return email. Fields: {list(data.keys())}")
    
    def test_06_auth_me_response_structure(self):
        """Verify AuthMeResponse has correct minimal fields"""
        time.sleep(0.5)
        
        session, login_resp = login_and_get_session(ADMIN_CREDS, "StructureTest/1.0")
        assert login_resp.status_code == 200
        
        me_response = session.get(f"{BASE_URL}/api/auth/me")
        assert me_response.status_code == 200
        
        data = me_response.json()
        
        # Expected fields in AuthMeResponse
        expected_fields = {
            "id", "first_name", "last_name", "role",
            "assigned_buildings", "main_building", "tags",
            "is_blocked", "must_change_password"
        }
        
        actual_fields = set(data.keys())
        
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
        
        session, response = login_and_get_session(ADMIN_CREDS, "LoginFullTest/1.0")
        assert response.status_code == 200, f"Login failed: {response.text}"
        
        data = response.json()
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
        
        session, login_resp = login_and_get_session(ADMIN_CREDS, "AdminFlowTest/1.0")
        assert login_resp.status_code == 200
        
        # Access admin endpoints
        users_resp = session.get(f"{BASE_URL}/api/users")
        assert users_resp.status_code == 200, f"Admin should access /users: {users_resp.text}"
        
        buildings_resp = session.get(f"{BASE_URL}/api/buildings")
        assert buildings_resp.status_code == 200, f"Admin should access /buildings"
        
        print("PASS: Admin can still access protected routes")
    
    def test_09_user_endpoints_still_work(self):
        """User should still be able to access their data"""
        time.sleep(0.5)
        
        session, login_resp = login_and_get_session(USER_CREDS, "UserFlowTest/1.0")
        assert login_resp.status_code == 200
        
        # Access user endpoints
        reservations_resp = session.get(f"{BASE_URL}/api/reservations")
        assert reservations_resp.status_code == 200, f"User should access /reservations"
        
        vehicles_resp = session.get(f"{BASE_URL}/api/vehicles")
        assert vehicles_resp.status_code == 200, f"User should access /vehicles"
        
        print("PASS: User can still access protected routes")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
