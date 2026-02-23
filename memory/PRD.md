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
- Generated 9+ markdown documentation files covering business requirements, system design, testing, user guides, deployment
- Mermaid diagram rendering to PNG (via Playwright)
- DOCX and PDF conversion pipeline
- Admin documentation page with download all (ZIP)

### Phase 3: Building-Specific Policies (Completed - Feb 2026)
- Dedicated slot policy system for specific buildings (e.g., Pacific Star)
- Slot registration with sticker numbers
- Open parking floors vs restricted floors
- Max users per slot enforcement
- Admin UI for policy management

### Phase 4: Waitlisting & Hourly Slot Visibility (Completed - Feb 23, 2026)
- **Hourly Timeline View**: Booking page now shows 16 hourly blocks (6AM-9PM) for each slot. Booked hours shown in gray (no user identity), available in green, selected in dark.
- **Hourly Booking**: Users select a slot, then click contiguous available hours. Multiple bookings per slot per day allowed (non-overlapping times).
- **Configurable Waitlisting**: Admin can enable/disable waitlist per building and set notification window (default 15 min).
- **Join/Leave Waitlist**: When all slots fully booked, users see waitlist banner with join button and position display.
- **Cancellation → Notification**: When a reservation is cancelled, the next waitlisted user gets an in-app notification with "Book Now" CTA.
- **Background Expiry Task**: Auto-expires waitlist notifications after the configured window and notifies the next user.
- **Enhanced NotificationBell**: Waitlist notifications show with animated pulse icon and "Book Now" button.

### Phase 4.1: No-Show Auto-Release Logic Fix (Completed - Feb 23, 2026)
- Changed auto-release timing from "X min after end_time" to "X min after tagged as no-show"
- Added `no_show_at` timestamp field to reservations
- Displayed no-show timestamp on user and admin reservation views
- Updated admin ParkingConfig text and example

### P1 - Upcoming
- Email notifications for waitlisted users (extend beyond in-app)

### P2 - Future
- CSV/Excel report exports for admins

## Architecture
- **Frontend**: React, React Router, TailwindCSS, shadcn/ui, Axios
- **Backend**: FastAPI, Motor (async MongoDB), PyJWT, Pydantic
- **Database**: MongoDB
- **Background Tasks**: asyncio tasks for no-show marking and waitlist expiry

## Key API Endpoints
- `POST /api/auth/login`, `GET /api/auth/me`
- `GET/POST /api/buildings`, `GET /api/slots/available`
- `GET /api/slots/timeline` - Hourly availability per slot
- `POST /api/reservations`, `PUT /api/reservations/{id}/cancel`
- `GET/POST /api/parking-config` - Includes waitlist_enabled, waitlist_notification_window_minutes
- `POST /api/waitlist/join`, `DELETE /api/waitlist/{id}`, `GET /api/waitlist/status`, `GET /api/waitlist/count`
- `GET /api/notifications`, `GET /api/notifications/unread-count`

## Test Credentials
| Role | Email | Password |
|------|-------|----------|
| Admin | admin.test@cebuana.com | Test123! |
| User | user.test@cebuana.com | Test123! |
| Attendant | attendant.test@cebuana.com | Test123! |
| Policy User | maria.cruz@company.com | Test123! |
| Policy User | juan.dela.cruz@clrb.com | Test123! |
| Policy User | carlos.tan@company.com | Test123! |
