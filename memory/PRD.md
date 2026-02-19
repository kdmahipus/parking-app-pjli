# Parking Reservation App - Product Requirements Document

## Original Problem Statement
Build a Parking Reservation App for a corporate group (Cebuana Lhuillier) with three distinct user modes:
- **End Users**: Mobile-friendly interface for pre-defined users to register vehicles, book parking spots (multi-date), and cancel bookings.
- **Admin Users**: Full control over users (bulk upload, block/unblock), buildings (create, manage floors with image layouts), parking slots (alphanumeric, bulk add), and zones (grouping buildings and assigning users). Includes dashboards and reporting.
- **Parking Attendants**: View reservations and report "no-shows".

## Tech Stack
- **Frontend**: React, React Router, TailwindCSS, shadcn/ui, date-fns, react-day-picker
- **Backend**: FastAPI, Motor (async MongoDB), PyJWT, Pydantic, qrcode, passlib, slowapi
- **Database**: MongoDB (DB: test_database)
- **Auth**: HttpOnly cookies, JWT with device fingerprint + session tracking

## Architecture
```
/app/
├── backend/
│   ├── server.py          # Monolithic FastAPI app
│   ├── uploads/           # Floor layout images
│   ├── tests/             # Pytest test files
│   └── .env
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── NotificationBell.js  # In-app notification bell
│   │   │   └── ui/                  # shadcn/ui components
│   │   ├── context/AuthContext.js
│   │   ├── pages/
│   │   │   ├── admin/
│   │   │   │   ├── AdminSettings.js       # Templates + Content mgmt
│   │   │   │   ├── AdminReservations.js   # 6 status counts
│   │   │   │   ├── BuildingManagement.js  # Stats + search
│   │   │   │   ├── UserManagement.js      # Paginated
│   │   │   │   └── ParkingConfig.js       # + No-show release
│   │   │   ├── attendant/
│   │   │   │   └── AttendantDashboard.js  # Building filter
│   │   │   └── ...
│   │   └── services/api.js
│   └── package.json
└── memory/PRD.md
```

## DB Schema (Key Collections)
- **users**: id, email, password, first_name, last_name, company, role, is_blocked, assigned_buildings[], main_building, tags[], must_change_password, no_show_count
- **sessions**: id, user_id, fingerprint, user_agent, created_at, revoked (NEW - VAPT fix)
- **notifications**: id, user_id, title, message, type, read, created_at
- **site_content**: key, heading_line1, heading_highlight, heading_line3, description, badge1_text, badge2_text, announcement
- **reservations**: id, user_id, slot_id, vehicle_id, building_id, floor_id, date, start_time, end_time, status, qr_token, no_show_reported
- **parking_configs**: id, building_id, release_time, default_start_time, default_end_time, booking_window_days, no_show_release_enabled, no_show_release_minutes

## Test Credentials
| Role      | Email                          | Password  |
|-----------|--------------------------------|-----------|
| Admin     | admin.test@cebuana.com         | Test123!  |
| User      | user.test@cebuana.com          | Test123!  |
| Attendant | attendant.test@cebuana.com     | Test123!  |

## What's Been Implemented (Complete)

### Phase 1-7 (Previous Sessions)
- Full MVP: Auth, Vehicle CRUD, Building/Floor/Slot mgmt, Booking, QR codes, Admin dashboard
- Multi-date booking, Floor layouts, No-show reporting, Zone rework, VIP/Group Head tags
- Security hardening (CORS, rate limiting, HttpOnly cookies, secure QR tokens)
- Temp password system, Auto no-show, Booking stats, CSV templates, HelpTips
- Color scheme overhaul, Dashboard history tabs, Register removal

### Phase 8 - P0 Admin & Attendant UI/UX (Feb 19, 2026)
- Attendant building filter, Admin Buildings stats/search, Admin Reservations 6 status counts, Admin User pagination

### Phase 9 - P1 Settings & Content Mgmt (Feb 19, 2026)
- Admin Settings page, CSV templates centralized, Login page content management

### Phase 10 - P2 Notifications & Release Config (Feb 19, 2026)
- In-app notification bell, No-show slot auto-release

### Phase 11 - P3 Dropdown Audit (Feb 19, 2026)
- All dropdowns verified using shadcn/ui with proper contrast

### Phase 12 - Deployment Fixes (Feb 19, 2026)
- Health check at top of app, startup try/except, CORS wildcard, cookie SameSite=none
- Admin auto-seed on startup, REACT_APP_BACKEND_URL fallback to relative URLs

### Phase 13 - VAPT Security Fixes (Feb 19, 2026)
- **VULN 1 (High) - Session Hijacking**: Device fingerprint (User-Agent hash) in JWT. Session tracking in `sessions` collection. Fingerprint validated on every request — different browser = rejected. Logout revokes session server-side.
- **VULN 2 (Medium) - Password in DOM**: Password fields cleared from React state immediately after form submission (success or failure) on LoginPage and ForcePasswordChange.
- **VULN 3 (Low) - PII in /auth/me**: Created minimal `AuthMeResponse` model (no email, company, created_at). Login response still returns full user data. Admin sidebar shows role instead of email.

## Prioritized Backlog

### P4 - Refactoring
- Break down server.py monolith into modular structure (/routes, /models, /services)

### P5 - Enhancements
- Email notifications (SendGrid/Resend) for no-shows and booking confirmations
- Export reports to CSV/Excel
- Mobile push notifications
