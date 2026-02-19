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
from datetime import datetime

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'http://localhost:8001').rstrip('/')

# Test credentials
ADMIN_CREDS = {"email": "admin.test@cebuana.com", "password": "Test123!"}
USER_CREDS = {"email": "user.test@cebuana.com", "password": "Test123!"}

class TestSessionSecurity:
    """VULN 1: Session hijacking prevention with device fingerprint + session revocation"""
    
    def test_login_creates_session_with_fingerprint(self):
        """POST /api/auth/login should create session in DB with fingerprint"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (VAPT Security Test)"
        })
        
        response = session.post(f"{BASE_URL}/api/auth/login", json=ADMIN_CREDS)
        
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        
        # Verify login response includes email (needed for frontend)
        assert "user" in data, "Login response should contain user object"
        assert "email" in data["user"], "Login response user object should include email"
        assert data["user"]["email"] == ADMIN_CREDS["email"], "Email should match login credentials"
        
        # Verify access_token is returned
        assert "access_token" in data, "Login response should contain access_token"
        
        # Verify cookie is set
        assert "access_token" in session.cookies, "HttpOnly access_token cookie should be set"
        
        print("PASS: Login creates session and returns email in user object")
    
    def test_auth_me_returns_data_without_email(self):
        """GET /api/auth/me should return user data WITHOUT email field"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (VAPT Security Test)"
        })
        
        # Login first
        login_response = session.post(f"{BASE_URL}/api/auth/login", json=ADMIN_CREDS)
        assert login_response.status_code == 200, f"Login failed: {login_response.text}"
        
        # Get auth/me with same User-Agent
        me_response = session.get(f"{BASE_URL}/api/auth/me")
        assert me_response.status_code == 200, f"GET /auth/me failed: {me_response.text}"
        
        data = me_response.json()
        
        # Verify email is NOT in the response (VULN 3 fix)
        assert "email" not in data, f"SECURITY: /auth/me should NOT return email field. Got: {data.keys()}"
        
        # Verify other fields are present
        assert "id" in data, "/auth/me should return id"
        assert "first_name" in data, "/auth/me should return first_name"
        assert "last_name" in data, "/auth/me should return last_name"
        assert "role" in data, "/auth/me should return role"
        
        # Verify company and created_at are NOT in response (minimal PII)
        assert "company" not in data, "/auth/me should NOT return company"
        assert "created_at" not in data, "/auth/me should NOT return created_at"
        
        print(f"PASS: /auth/me returns data without email. Fields: {list(data.keys())}")
    
    def test_auth_me_with_different_user_agent_returns_401(self):
        """GET /api/auth/me with DIFFERENT User-Agent should return 401 'device mismatch'"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "OriginalBrowser/1.0 (Device A)"
        })
        
        # Login with original User-Agent
        login_response = session.post(f"{BASE_URL}/api/auth/login", json=USER_CREDS)
        assert login_response.status_code == 200, f"Login failed: {login_response.text}"
        
        # Get the cookie value to reuse
        access_token_cookie = session.cookies.get("access_token")
        assert access_token_cookie, "Should have access_token cookie after login"
        
        # Create new session with DIFFERENT User-Agent (simulating hijack attempt)
        hijack_session = requests.Session()
        hijack_session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "HijackedBrowser/2.0 (Attacker Device)"  # Different UA
        })
        hijack_session.cookies.set("access_token", access_token_cookie)
        
        # Try to access /auth/me with different User-Agent
        me_response = hijack_session.get(f"{BASE_URL}/api/auth/me")
        
        assert me_response.status_code == 401, f"Expected 401 for device mismatch, got {me_response.status_code}"
        
        error_detail = me_response.json().get("detail", "")
        assert "device mismatch" in error_detail.lower(), f"Expected 'device mismatch' in error, got: {error_detail}"
        
        print("PASS: Different User-Agent returns 401 'device mismatch' - session hijacking prevented")
    
    def test_logout_revokes_session(self):
        """POST /api/auth/logout should revoke the session in DB"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (Session Revocation Test)"
        })
        
        # Login
        login_response = session.post(f"{BASE_URL}/api/auth/login", json=USER_CREDS)
        assert login_response.status_code == 200, f"Login failed: {login_response.text}"
        
        # Save the cookie before logout
        access_token_before = session.cookies.get("access_token")
        assert access_token_before, "Should have access_token cookie"
        
        # Verify we can access /auth/me before logout
        me_before = session.get(f"{BASE_URL}/api/auth/me")
        assert me_before.status_code == 200, "Should be able to access /auth/me before logout"
        
        # Logout
        logout_response = session.post(f"{BASE_URL}/api/auth/logout")
        assert logout_response.status_code == 200, f"Logout failed: {logout_response.text}"
        
        print("PASS: Logout endpoint returns 200")
    
    def test_auth_me_after_logout_returns_401_revoked(self):
        """GET /api/auth/me after logout should return 401 'Session has been revoked'"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (Session Revocation Verify)"
        })
        
        # Login
        login_response = session.post(f"{BASE_URL}/api/auth/login", json=USER_CREDS)
        assert login_response.status_code == 200, f"Login failed: {login_response.text}"
        
        # Save the cookie value
        access_token = session.cookies.get("access_token")
        assert access_token, "Should have access_token cookie"
        
        # Logout
        logout_response = session.post(f"{BASE_URL}/api/auth/logout")
        assert logout_response.status_code == 200, "Logout should succeed"
        
        # Create a new session with the old token (simulating replay attack after logout)
        replay_session = requests.Session()
        replay_session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (Session Revocation Verify)"  # Same UA
        })
        replay_session.cookies.set("access_token", access_token)
        
        # Try to access /auth/me with revoked session
        me_response = replay_session.get(f"{BASE_URL}/api/auth/me")
        
        assert me_response.status_code == 401, f"Expected 401 for revoked session, got {me_response.status_code}"
        
        error_detail = me_response.json().get("detail", "")
        assert "revoked" in error_detail.lower(), f"Expected 'revoked' in error, got: {error_detail}"
        
        print("PASS: Revoked session returns 401 'Session has been revoked'")
    
    def test_login_response_includes_email_for_frontend(self):
        """Login response should include email in user object (needed for frontend display)"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (Login Response Test)"
        })
        
        response = session.post(f"{BASE_URL}/api/auth/login", json=ADMIN_CREDS)
        
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        
        # Verify full UserResponse is returned at login
        user = data.get("user", {})
        
        assert "email" in user, "Login user response should include email"
        assert "first_name" in user, "Login user response should include first_name"
        assert "last_name" in user, "Login user response should include last_name"
        assert "role" in user, "Login user response should include role"
        assert "created_at" in user, "Login user response should include created_at"
        
        print(f"PASS: Login returns full user object with email: {user.get('email')}")


class TestAuthMeMinimalResponse:
    """VULN 3: Verify AuthMeResponse contains only minimal necessary fields"""
    
    def test_auth_me_response_structure(self):
        """Verify AuthMeResponse has exact expected fields"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (AuthMeResponse Structure Test)"
        })
        
        # Login
        login_response = session.post(f"{BASE_URL}/api/auth/login", json=ADMIN_CREDS)
        assert login_response.status_code == 200
        
        # Get /auth/me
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
        
        # Verify no extra PII fields
        pii_fields = {"email", "company", "created_at", "password"}
        leaked_pii = actual_fields.intersection(pii_fields)
        
        assert len(leaked_pii) == 0, f"SECURITY: /auth/me leaks PII fields: {leaked_pii}"
        
        # Verify expected fields are present
        missing_fields = expected_fields - actual_fields
        assert len(missing_fields) == 0, f"Missing expected fields: {missing_fields}"
        
        print(f"PASS: AuthMeResponse has correct structure. Fields: {actual_fields}")


class TestExistingFlowsStillWork:
    """Verify VAPT fixes don't break existing functionality"""
    
    def test_admin_can_access_dashboard(self):
        """Admin should still be able to access protected routes"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (Admin Flow Test)"
        })
        
        # Login as admin
        login_response = session.post(f"{BASE_URL}/api/auth/login", json=ADMIN_CREDS)
        assert login_response.status_code == 200
        
        # Access admin endpoints
        users_response = session.get(f"{BASE_URL}/api/users")
        assert users_response.status_code == 200, f"Admin should access /users: {users_response.text}"
        
        buildings_response = session.get(f"{BASE_URL}/api/buildings")
        assert buildings_response.status_code == 200, f"Admin should access /buildings: {buildings_response.text}"
        
        print("PASS: Admin can still access protected routes after VAPT fixes")
    
    def test_user_can_access_reservations(self):
        """User should still be able to access their reservations"""
        session = requests.Session()
        session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": "TestBrowser/1.0 (User Flow Test)"
        })
        
        # Login as user
        login_response = session.post(f"{BASE_URL}/api/auth/login", json=USER_CREDS)
        assert login_response.status_code == 200
        
        # Access user endpoints
        reservations_response = session.get(f"{BASE_URL}/api/reservations")
        assert reservations_response.status_code == 200, f"User should access /reservations: {reservations_response.text}"
        
        vehicles_response = session.get(f"{BASE_URL}/api/vehicles")
        assert vehicles_response.status_code == 200, f"User should access /vehicles: {vehicles_response.text}"
        
        print("PASS: User can still access protected routes after VAPT fixes")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
