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

## Architecture (Post-Refactoring)
```
/app/
├── backend/
│   ├── server.py              # Slim orchestrator (118 lines) - app creation, middleware, startup
│   ├── database.py            # MongoDB connection (client, db)
│   ├── config.py              # JWT config, constants, limiter, logger
│   ├── auth/
│   │   ├── __init__.py
│   │   └── security.py        # hash_password, verify_password, create_token, get_current_user, require_admin, require_attendant
│   ├── models/
│   │   ├── __init__.py        # Re-exports all models
│   │   ├── enums.py           # UserRole, ReservationStatus, SlotStatus
│   │   ├── user.py            # UserBase, UserCreate, UserLogin, UserResponse, AuthMeResponse, TokenResponse, etc.
│   │   ├── vehicle.py         # VehicleCreate, VehicleResponse
│   │   ├── building.py        # BuildingCreate, FloorCreate, ParkingSlotResponse, SlotUpdate, BulkSlotsCreate
│   │   ├── reservation.py     # ReservationCreate, ReservationResponse, CreateReservationResult
│   │   ├── zone.py            # ZoneCreate, ZoneResponse, ZoneUpdate
│   │   ├── parking_config.py  # ParkingConfigCreate, ParkingConfigResponse
│   │   └── site_content.py    # SiteContentUpdate
│   ├── services/
│   │   ├── __init__.py
│   │   ├── qr.py              # QR token generation and image rendering
│   │   ├── reservations.py    # batch_enrich_reservations
│   │   ├── notifications.py   # create_notification helper
│   │   └── background.py      # auto_mark_no_shows background task
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth.py            # /auth/register, /login, /me, /logout, /change-password
│   │   ├── users.py           # /users CRUD, /block, /unblock, /tags, /bulk-upload, /admin/reservations
│   │   ├── vehicles.py        # /vehicles CRUD
│   │   ├── buildings.py       # /buildings, /floors, /slots, /uploads management
│   │   ├── reservations.py    # /reservations CRUD, /qr, /scan, /confirm, /stats
│   │   ├── zones.py           # /zones CRUD, /user-buildings
│   │   ├── parking_config.py  # /parking-config
│   │   ├── reports.py         # /reports/stats, /reports/ai-insights
│   │   ├── attendant.py       # /attendant/daily-reservations, /buildings, /report-no-show
│   │   ├── notifications.py   # /notifications CRUD
│   │   ├── templates.py       # /templates/users, buildings, zones
│   │   └── site_content.py    # /site-content, /admin/site-content
│   ├── uploads/               # Floor layout images
│   ├── tests/                 # Pytest test files
│   └── .env
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ui/                  # shadcn/ui components
│   │   │   └── NotificationBell.jsx
│   │   ├── context/AuthContext.js
│   │   ├── pages/
│   │   │   ├── admin/
│   │   │   │   ├── AdminSettings.jsx
│   │   │   │   ├── AdminReservations.jsx
│   │   │   │   ├── BuildingManagement.jsx
│   │   │   │   ├── UserManagement.jsx
│   │   │   │   └── ParkingConfig.jsx
│   │   │   ├── attendant/
│   │   │   │   └── AttendantDashboard.jsx
│   │   │   └── ...
│   │   ├── api/apiService.js
│   │   └── App.js
│   └── package.json
└── memory/PRD.md
```

## DB Schema (Key Collections)
- **users**: id, email, password, first_name, last_name, company, role, is_blocked, assigned_buildings[], main_building, tags[], must_change_password, no_show_count
- **sessions**: id, user_id, fingerprint, user_agent, created_at, revoked
- **notifications**: id, user_id, title, message, type, read, created_at
- **site_content**: key, heading_line1, heading_highlight, heading_line3, description, badge1_text, badge2_text, announcement
- **reservations**: id, user_id, slot_id, vehicle_id, building_id, floor_id, date, start_time, end_time, status, qr_token, no_show_reported
- **parking_configs**: id, building_id, release_time, default_start_time, default_end_time, booking_window_days, no_show_release_enabled, no_show_release_minutes
- **buildings**, **floors**, **parking_slots**, **vehicles**, **zones**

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

### Phase 8-11 (Feb 19, 2026)
- P0: Admin & Attendant UI/UX overhaul (filters, stats, pagination)
- P1: Admin Settings page + Login page CMS
- P2: In-app notification bell + No-show auto-release config
- P3: Dropdown audit with shadcn/ui

### Phase 12 - Deployment Fixes (Feb 19, 2026)
- Health check, CORS wildcard, cookie SameSite=none, admin auto-seed

### Phase 13 - VAPT Security Fixes (Feb 19, 2026)
- Session hijacking fix (device fingerprint + DB session store)
- Password clearing from DOM after submission
- PII removal from /auth/me

### Phase 14 - Backend Refactoring (Feb 20, 2026)
- Broke down monolithic server.py (2112 lines) into modular structure (118 lines)
- Created /models, /auth, /services, /routes directories
- 34/34 API tests passed, 100% frontend/backend verification
- Zero regressions confirmed by testing agent

### Phase 15 - Feature Enhancements (Feb 20, 2026)
- AI Insights: Persistence to DB, history view, markdown rendering with react-markdown
- Configurable Booking Times: Admin can set per-user defaults, users can self-service via Profile page
- Parking Slot Management: Admin block/unblock slots
- Status label: "Pending" → "Reserved" globally
- Dashboard: Building count filtered by user's zone
- Bug fix: Active reservations no longer show past bookings
- Security: Removed public register endpoint, auth on uploads, role-check on QR scan
- Performance: Fixed N+1 query on buildings endpoint
- Profile page: Created with booking preferences, accessible via header icon and mobile nav

### Phase 16 - UI Improvements (Feb 22, 2026)
- Fixed dropdown hover visibility: Added CSS rules for `[data-highlighted]` and `:hover` on Radix Select/Dropdown items
- Changed accent color from brand red to neutral blue-gray for proper dropdown highlighting
- Made logos clickable: Admins → `/admin`, Users → `/dashboard`, Attendants → `/attendant` (all 6 pages updated)
- Fixed intermittent "Failed to load data" errors: Added auto-retry (1 retry with 800ms delay) to all data-fetching functions across 7 pages + AuthContext. Suppressed toast for 401 errors (handled by interceptor redirect).
- Code Scan & Performance: Created 22 MongoDB indexes across 12 collections, added auto-index creation on server startup. Full report at `/app/CODE_SCAN_REPORT.md`.
- Code Scan v2 fixes: Removed JWT fallback, CORS from env, added CSP + Permissions-Policy headers, Motor connection pooling (50/5), batch bulk upload email check, narrowed 4 broad exceptions, removed 6 console.errors, auto-fixed 54 test lint warnings. Report at `/app/CODE_SCAN_REPORT_v2.md`.

### Phase 17 - User Management Enhancements (Feb 22, 2026)
- Added created_at/updated_at timestamps to user management table
- Enhanced bulk upload template: accepts main_building (by name) and zone (by name) columns
- Added bulk actions: multi-select checkboxes, "Set Main Building" and "Assign to Zone" for selected users
- Added filters: Company, Zone (with "No Zone"), Main Building (with "No Building")
- Backend: POST /api/users/bulk-set-building, POST /api/users/bulk-assign-zone endpoints
- No-show bug fix: blocked future-date no-shows in backend + frontend, cleanup migration on startup

## Prioritized Backlog

### P0 - Done
- All core features, security, deployment, refactoring, and user-facing enhancements complete
- Deployment readiness: N+1 query in reports.py fixed (batch building fetch)

### P1 - Enhancements
- Email notifications (SendGrid/Resend) for no-shows and booking confirmations
- Export reports to CSV/Excel
- Mobile push notifications

### P2 - Nice-to-have
- Advanced analytics dashboards
- Floor layout interactive editor
- Investigate "unhashable type: 'slice'" error (non-reproducible, low priority)
