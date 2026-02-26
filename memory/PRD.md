# Parking Reservation App - PRD

## Original Problem Statement
Build a comprehensive Parking Reservation App for a corporate group (Cebuana Lhuillier) with distinct roles (End User, Admin, Attendant).

## Core Requirements
- Multi-role authentication (Admin, User, Attendant)
- Building & floor management with parking slots
- Reservation system with QR codes
- Zone-based access control
- No-show tracking and auto-release
- External building booking restrictions

## What's Been Implemented

### Phase 1: Core Platform (Completed)
- Full auth system with cookie-based JWT
- Building/floor/slot CRUD management
- Reservation creation, cancellation, confirmation
- QR code generation for reservations
- User management with bulk upload
- Zone management for building access
- Attendant dashboard with QR scanning
- Parking configuration per building
- Admin dashboard with stats
- Reports & analytics
- Mobile-responsive UI

### Phase 2: Documentation Suite (Completed - Feb 2026)
- Generated 9+ markdown documentation files
- Mermaid diagram rendering to PNG (via Playwright)
- DOCX and PDF conversion pipeline
- Admin documentation page with download all (ZIP)

### Phase 3: Building-Specific Policies (Completed - Feb 2026)
- Dedicated slot policy system for specific buildings (e.g., Pacific Star)
- Slot registration with sticker numbers
- Open parking floors vs restricted floors
- Max users per slot enforcement
- Admin UI for policy management
- Zone-filtered user dropdown in registration dialog
- Vehicle dropdown from user's registered vehicles (not free text)

### Phase 4: Waitlisting & Hourly Slot Visibility (Completed - Feb 23, 2026)
- **Hourly Timeline View**: Clean slot grid; clicking a slot expands a 24-hour timeline panel below. Booked hours shown as "Taken", available as green, selected as dark.
- **Hourly Booking**: Users select contiguous hours. Multiple bookings per slot per day allowed (non-overlapping).
- **Configurable Waitlisting**: Admin can enable/disable per building and set notification window (default 15 min).
- **Join/Leave Waitlist**: When building fully booked, users see waitlist banner with position.
- **Cancellation → Notification**: Triggers in-app notification to next waitlisted user with "Book Now" CTA.
- **Background Expiry Task**: Auto-expires waitlist notifications after configured window.

### Phase 4.1: Bug Fixes & Data Cleanup (Completed - Feb 23, 2026)
- Fixed no-show auto-release to trigger X min after `no_show_at` (not end_time)
- Added `no_show_at` timestamp to reservations, displayed on user and admin views
- Fixed timeline booked-hour detection (numeric comparison instead of string)
- Cleaned duplicate overlapping reservations (migration script)
- Fixed Pacific Star user data mismatch (vehicle plate + sticker sync)
- Added cleanup migration script at `/app/scripts/cleanup_overlapping_reservations.py`

### Pre-Production Scan (Feb 23, 2026)
- Full test sweep: 26 backend tests + frontend UI tests — **100% pass rate**
- All features verified working end-to-end

### Security Fix: CWE-312 Plaintext Password in DOM (Fixed - Feb 24, 2026)
- Converted all password inputs from controlled (`value={state}`) to uncontrolled (`useRef`) across LoginPage, ForcePasswordChange, and AttendantManagement
- React no longer sets the `value` DOM attribute on password fields, preventing plaintext exposure in DevTools Inspector

### Feature: Admin Cancellation, Main Building Exclusivity, Event Blocking, Password Management (Feb 24, 2026)
- Admin cancel: No reason required, no notification to parker, triggers waitlist notification
- Main Building Exclusivity: Per-building toggle in Parking Config restricts reservations to matching main_building users
- Event Blocking: New admin module to block slots for events with multi-slot booking, creates actual reservation records (booking_type='event_block')
- Password: Change password on Profile page (requires current password), Forgot Password on login page (notifies admin)

### Validation: Plate Number Uniqueness & Vehicle-Level Policy (Feb 24, 2026)
- Plate number uniqueness enforced on vehicle creation — no two vehicles can share the same plate
- Building policy sticker check now validates at the vehicle level (not just user level)
- Dedicated slot check now requires the specific vehicle to be registered to the slot

### Documentation Update v2.1 — Building Policies & Validations (Feb 24, 2026)
- Added full Building Policies feature to BRD (US-POL-01 through 06), SRS (section 2.11), compliance matrix (section 1.11), test scripts (TC-POL, TC-VEH-05/06, TC-INT-10/11), test results, and ERD
- Added BR-13/14/15 business rules for plate uniqueness and vehicle-level sticker/slot validation
- Updated end-user guide (plate uniqueness note, building policy restrictions section)
- Updated admin guide (6 new subsections under Building Policies: vehicle-level sticker, slot-level vehicle, open floors, plate uniqueness)
- Regenerated all 14 DOCX + 14 PDF outputs

### Documentation Update v2.0 (Completed - Feb 24, 2026)
- Updated all 14 markdown source files to document: Hourly Booking & Waitlisting, No-Show Logic (`no_show_at` timestamp), Job Family field, Policy UI enhancements
- Added 16 new test cases (waitlist, timeline, job_family, no-show timestamp)
- Regenerated all 14 DOCX + 14 PDF output files via `compile_docs.py`
- Bumped all documentation to Version 2.0

## Prioritized Backlog

### P1 - Upcoming
- Email notifications for waitlisted users

### P2 - Future
- CSV/Excel report exports for admins
- Waitlist Analytics dashboard widget

## Architecture
- **Frontend**: React, React Router, TailwindCSS, shadcn/ui, Axios
- **Backend**: FastAPI, Motor (async MongoDB), PyJWT, Pydantic
- **Database**: MongoDB
- **Background Tasks**: asyncio tasks for no-show marking and waitlist expiry

## Key API Endpoints
- `POST /api/auth/login`, `GET /api/auth/me`
- `GET/POST /api/buildings`, `GET /api/slots/available` (returns 24h timeline)
- `POST /api/reservations`, `PUT /api/reservations/{id}/cancel`
- `GET/POST /api/parking-config` (waitlist_enabled, waitlist_notification_window_minutes)
- `POST /api/waitlist/join`, `DELETE /api/waitlist/{id}`, `GET /api/waitlist/status`, `GET /api/waitlist/count`
- `GET /api/notifications`, `GET /api/notifications/unread-count`
- `GET /api/zones` (building_ids, user_ids)
- `GET/POST /api/building-policies/{building_id}`

## Test Credentials
| Role | Email | Password |
|------|-------|----------|
| Admin | admin.test@cebuana.com | Test123! |
| User | user.test@cebuana.com | Test123! |
| Attendant | attendant.test@cebuana.com | Test123! |
| Policy User | lgdeguzman@pjlhuillier.com | Test123! |
