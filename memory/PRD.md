# Parking Reservation App - Product Requirements Document

## Original Problem Statement
Build a Parking Reservation App for a corporate group (Cebuana Lhuillier) with three distinct user modes:
- **End Users**: Mobile-friendly interface for pre-defined users to register vehicles, book parking spots (multi-date), and cancel bookings.
- **Admin Users**: Full control over users (bulk upload, block/unblock), buildings (create, manage floors with image layouts), parking slots (alphanumeric, bulk add), and zones (grouping buildings and assigning users). Includes dashboards and reporting.
- **Parking Attendants**: View reservations and report "no-shows".

## Design System
**Color Scheme (updated Feb 19, 2026):**
- Primary: `#08263e` (dark navy), `#ec474e` (red)
- Secondary: `#518dca` (blue), `#f1f2f2` (light gray)
- Hover shades: `#051a2d` (dark navy hover), `#d63a41` (red hover)

## Tech Stack
- **Frontend**: React, React Router, TailwindCSS, shadcn/ui, date-fns, react-day-picker
- **Backend**: FastAPI, Motor (async MongoDB), PyJWT, Pydantic, qrcode, passlib
- **Database**: MongoDB
- **Other**: Pandoc (document conversion)

## Architecture
```
/app/
├── backend/
│   ├── server.py          # Monolithic FastAPI app (all routes, models, helpers)
│   ├── uploads/           # Floor layout images
│   ├── requirements.txt
│   └── .env
├── frontend/
│   ├── src/
│   │   ├── components/ui/ # shadcn/ui components
│   │   ├── context/       # AuthContext
│   │   ├── pages/         # All page components
│   │   │   ├── admin/     # AdminDashboard, AdminReservations, BuildingManagement,
│   │   │   │              # UserManagement, ZoneManagement, ParkingConfig, Reports,
│   │   │   │              # AttendantManagement, AdminSettings (NEW)
│   │   │   ├── attendant/ # AttendantDashboard
│   │   │   └── ...        # LoginPage, UserDashboard, BookingPage, etc.
│   │   ├── services/      # api.js (axios API layer)
│   │   └── App.js         # Router + Layout
│   └── package.json
├── srs/                   # System Requirements Specification
│   ├── SRS.md
│   └── SRS.docx
└── memory/
    └── PRD.md
```

## DB Schema
- **users**: {id, email, password, first_name, last_name, company, role, is_blocked, assigned_buildings[], main_building, tags[], must_change_password, no_show_count}
- **buildings**: {id, name, address, total_floors}
- **floors**: {id, label, building_id, layout_image_url}
- **parking_slots**: {id, label, floor_id, building_id, status, row, column}
- **vehicles**: {id, user_id, plate_number, make, model, color}
- **reservations**: {id, user_id, slot_id, vehicle_id, building_id, floor_id, date, start_time, end_time, status, booking_type, qr_token, no_show_reported, reason}
- **zones**: {id, name, building_ids[], user_ids[]}
- **parking_configs**: {id, building_id, release_time, default_start_time, default_end_time, booking_window_days}
- **site_content**: {key: "login_page", heading_line1, heading_highlight, heading_line3, description, badge1_text, badge2_text, announcement}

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

### Phase 8 - P0 Admin & Attendant UI/UX Overhaul (Feb 19, 2026)
- **Attendant Building Filter**: Attendants can filter reservations by assigned building (dropdown appears when >1 building assigned)
- **New Backend Endpoint**: `GET /api/attendant/buildings` returns attendant's assigned buildings
- **Updated Endpoint**: `GET /api/attendant/daily-reservations` now accepts optional `building_id` param
- **Admin Buildings UI Redesign**: Added summary stat cards (Buildings, Floors, Total Slots, Available), search/filter by name or address, building-level stats in card headers
- **Admin Reservations UI**: Expanded to show 6 status stat cards (Total, Pending, Confirmed, Completed, No Show, Cancelled), added No Show option to status filter dropdown
- **Admin User Pagination**: Paginated user table with PAGE_SIZE=15, page navigation (prev/next/numbered), search/filter resets to page 1
- **Photo Capture Removed**: Removed attendant photo capture feature (P3 cleanup)

### Phase 9 - P1 Admin Settings & Content Management (Feb 19, 2026)
- **Admin Settings Page**: New `/admin/settings` page with Settings nav item in sidebar
- **CSV Templates Section**: Centralized download buttons for Users, Buildings, Zones CSV templates
- **Login Page Content Management**: Admin can customize heading, description, badges, and announcement banner displayed on the login page
- **Live Preview**: Changes shown in real-time preview panel before saving
- **Dynamic Login Page**: Login page fetches content from public `GET /api/site-content` endpoint
- **Announcement Banner**: Optional announcement displayed on login page when set by admin

## Prioritized Backlog

### P2 - Core Logic & Notifications
- No-Show Notifications: Email notifications when user is marked no-show (requires email integration)
- Parking Release Configuration: Admin-configurable rules for auto-releasing no-show slots

### P3 - Cleanup & QA
- Dropdown Visibility Review: Full audit of dropdowns (likely already resolved with current CSS vars)

### P4 - Refactoring
- Break down server.py monolith (~2700+ lines) into modular structure (/routes, /models, /services)

### P5 - Enhancements
- Email notifications for booking confirmations
- Export reports to CSV/Excel
- Mobile push notifications
