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
- **users**: {id, email, password, first_name, last_name, company, role, is_blocked, assigned_buildings[], main_building, tags[]}
- **buildings**: {id, name, address, total_floors}
- **floors**: {id, label, building_id, layout_image_url}
- **parking_slots**: {id, label, floor_id, building_id, status, row, column}
- **vehicles**: {id, user_id, plate_number, make, model, color}
- **reservations**: {id, user_id, slot_id, vehicle_id, building_id, floor_id, date, start_time, end_time, status, booking_type, qr_code, no_show_reported, reason, photo_url}
- **zones**: {id, name, building_ids[], user_ids[]}
- **parking_configs**: {id, building_id, release_time, default_start_time, default_end_time, booking_window_days}

## Test Credentials
| Role      | Email                          | Password  |
|-----------|--------------------------------|-----------|
| Admin     | admin.test@cebuana.com         | Test123!  |
| User      | user.test@cebuana.com          | Test123!  |
| Attendant | attendant.test@cebuana.com     | Test123!  |

## What's Been Implemented (Complete)

### Phase 1 - MVP (Previous Sessions)
- User authentication (JWT-based login/register)
- Vehicle registration (CRUD)
- Building & floor management (create, add floors, alphanumeric slots, bulk add)
- Parking map visualization with slot selection
- QR code generation for reservations
- User onboarding flow (guided vehicle registration)
- Admin dashboard with charts and stats
- Admin reservation management
- User blocking/unblocking
- Zone management (initial version)
- SRS document generation (Markdown + DOCX)
- Mobile-friendly responsive design with Cebuana Lhuillier branding

### Phase 2 - Major Rework (Feb 18, 2026)
- **Multi-date booking**: Users can select up to 7 dates per booking (replaced weekly repeat)
- **Floor layout images**: Admins can upload reference images per floor, visible to users and attendants
- **No-show reporting**: Attendants can flag reservations as no-shows
- **Zone rework**: Zone = group of buildings (not single building). Users assigned to zones for access control
- **Main building assignment**: Each user can have a main building set by admin
- **VIP/Group Head tags**: Admin can tag users as VIP or group_head for special booking privileges
- **Booking enforcement**: Outside main building = single-date only + reason required (VIP exempt)
- **CSS hover fix**: Fixed recurring white-on-white text issue on hover states

### Phase 3 - UX Improvements (Feb 18, 2026)
- **Main building auto-selected**: Booking page pre-selects user's main building and first floor
- **Default vehicle auto-selected**: First registered vehicle is auto-selected on booking page
- **Zone-based building filtering**: Only buildings within user's assigned zone are shown in booking dropdown
- **Booking history**: Users can view past bookings (cancelled, completed, no-show) in History tab
- **Cancel/release booking**: Users can cancel active bookings from the reservations page

### Phase 4 - Security Hardening (Feb 19, 2026)
- **C1**: Generated cryptographically secure JWT secret (64-byte hex)
- **C2**: Restricted CORS to specific frontend domain
- **M3**: Blocked user check in `get_current_user` middleware (403 on blocked)
- **H1**: Path traversal prevention in file upload serving (filename sanitization + path resolution check)
- **H2**: Rate limiting via slowapi (5/min login, 3/min register)
- **H3**: File extension whitelist on image uploads (png, jpg, jpeg, gif, webp only)
- **H4**: Tag injection prevention (only 'vip' and 'group_head' allowed)
- **M1**: Password complexity enforcement (min 8 chars, uppercase, lowercase, digit)
- **L1**: Security headers middleware (X-Content-Type-Options, X-Frame-Options, X-XSS-Protection, HSTS, Referrer-Policy)
- **L2**: Verbose error message sanitization in bulk upload
- **M2**: JWT stored in HttpOnly, Secure, SameSite cookie (replaced localStorage). Backend sets/clears cookie; frontend uses withCredentials. Added /api/auth/logout endpoint.
- **M4**: QR codes redesigned — contain only a lookup URL with unique `qr_token`. No PII embedded. QR images generated on-demand (not stored in DB). New `/api/scan/{qr_token}` public endpoint + `/scan/:qrToken` frontend page for attendant scanning.

**All 12 security findings from the audit are now resolved.**

### Phase 5 - Auto No-Show & Stats (Feb 19, 2026)
- Background task runs every 5 minutes: marks pending reservations as `no_show` when date has passed OR date=today and end_time has passed
- New `GET /api/reservations/stats` endpoint returns per-user booking stats by status (total, pending, confirmed, cancelled, completed, no_show)
- QR button added to reservation cards on UserDashboard (home page)
- History tab in ReservationsPage shows booking stats cards (Total, Confirmed, Completed, Cancelled, No-Show)

### Phase 6 - Dashboard History & Temp Password (Feb 19, 2026)
- Replaced "View All >" with intuitive Active/History tabs directly on dashboard
- History tab shows past reservations (cancelled, no-show, completed) inline
- Temporary password system: admin-created users get `must_change_password: true`
- Admin can set configurable temp password on create (default: "Changeme1")
- Admin can reset any user's password via dropdown → "Reset Password"
- Users with `must_change_password: true` see ForcePasswordChange screen on login
- Password change clears the flag and redirects to normal dashboard
- New endpoints: `POST /api/auth/change-password`, `PUT /api/users/{id}/reset-password`

### Phase 7 - UX Improvements (Feb 19, 2026)
- Dashboard History tab now shows booking stats cards (Total, Confirmed, Completed, Cancelled, No-Show)
- Logo visibility fixed: white badge on login page, brightness-0 invert filter on all dark-background headers
- Register function removed from login page — users are created by admin only. "Contact your administrator" guidance added
- CSV template downloads for admin: GET /api/templates/{users,buildings,zones}
- Help tooltips (HelpTip component) added across dashboard, booking, user management, building management, zone management pages

## Prioritized Backlog

### P1 - Upcoming
- Attendant photo upload on booking confirmation (UI for camera/file upload)

### P2 - Future
- Admin Parking Release Configuration (rules for when booked slots become available after no-show)
- Refactor server.py monolith into separate modules (routes/, models/, services/)

### P3 - Enhancements
- Email notifications for booking confirmations
- Export reports to CSV/Excel
- Mobile push notifications
