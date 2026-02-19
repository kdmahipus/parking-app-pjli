# Parking Reservation App - Product Requirements Document

## Original Problem Statement
Build a Parking Reservation App for a corporate group (Cebuana Lhuillier) with three distinct user modes:
- **End Users**: Mobile-friendly interface for pre-defined users to register vehicles, book parking spots (multi-date), and cancel bookings.
- **Admin Users**: Full control over users (bulk upload, block/unblock), buildings (create, manage floors with image layouts), parking slots (alphanumeric, bulk add), and zones (grouping buildings and assigning users). Includes dashboards and reporting.
- **Parking Attendants**: View reservations and report "no-shows".

## Tech Stack
- **Frontend**: React, React Router, TailwindCSS, shadcn/ui, date-fns, react-day-picker
- **Backend**: FastAPI, Motor (async MongoDB), PyJWT, Pydantic, qrcode, passlib
- **Database**: MongoDB (DB: test_database)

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
- Security hardening (CORS, rate limiting, CSRF, HttpOnly cookies, secure QR tokens)
- Temp password system, Auto no-show, Booking stats, CSV templates, HelpTips
- Color scheme overhaul, Dashboard history tabs, Register removal

### Phase 8 - P0 Admin & Attendant UI/UX (Feb 19, 2026)
- Attendant building filter dropdown + new endpoint GET /api/attendant/buildings
- Admin Buildings: summary stats + search
- Admin Reservations: 6 status counts + No Show filter
- Admin Users: pagination (15/page)
- Photo capture removed (P3)

### Phase 9 - P1 Settings & Content Mgmt (Feb 19, 2026)
- Admin Settings page at /admin/settings with CSV templates
- Login page content management with live preview
- Dynamic login page from GET /api/site-content

### Phase 10 - P2 Notifications & Release Config (Feb 19, 2026)
- **In-App Notifications**: Bell icon in user dashboard header with unread count badge
  - GET /api/notifications, GET /api/notifications/unread-count
  - PUT /api/notifications/read-all, PUT /api/notifications/{id}/read
  - Notifications auto-created on no-show (both manual and auto)
- **No-Show Slot Release**: Parking Config page has toggle + minutes setting
  - Enabled per-building via admin Parking Config
  - Background task auto-releases slots after configured minutes
  - ParkingConfig model: no_show_release_enabled, no_show_release_minutes

### Phase 11 - P3 Dropdown Visibility Audit (Feb 19, 2026)
- Verified all dropdowns use shadcn/ui (Select, DropdownMenu)
- CSS variables confirmed: white bg + dark navy text = proper contrast

## Prioritized Backlog

### P4 - Refactoring
- Break down server.py monolith (~2800+ lines) into modular structure (/routes, /models, /services)

### P5 - Enhancements
- Email notifications (SendGrid/Resend) for no-shows and booking confirmations
- Export reports to CSV/Excel
- Mobile push notifications
