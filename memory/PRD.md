# Cebuana Lhuillier Parking Reservation System - PRD

## Project Overview
A comprehensive corporate parking reservation system for Cebuana Lhuillier with three distinct user modes: End Users (Employees), Administrators, and Parking Attendants.

## Architecture
- **Frontend**: React 19 + Tailwind CSS + Shadcn UI + Recharts
- **Backend**: FastAPI (Python) with async support
- **Database**: MongoDB (motor async driver)
- **Branding**: Cebuana Lhuillier (Navy #1a2b4a, Red #d63031, White)

## What's Been Implemented

### End User Features
- [x] Mobile-friendly responsive design with bottom navigation
- [x] User registration and JWT authentication
- [x] Vehicle registration (plate, make, model, color)
- [x] Daily and weekly booking with cinema-style slot visualization
- [x] Booking cancellation and reservation history
- [x] QR Code generation and display for reservations
- [x] Repeat weekly booking (1-4 weeks)
- [x] New user onboarding flow with guided 2-step setup
- [x] Inline vehicle registration on dashboard and booking page

### Admin Features
- [x] Admin dashboard with statistics, charts, and AI insights
- [x] User management (CRUD, bulk upload, search/filter)
- [x] **User Block/Unblock (Banning)** — block users from making reservations (Feb 10, 2026)
- [x] **Reservation Management** — view all reservations with filters, cancel any reservation (Feb 10, 2026)
- [x] Building management (create buildings, floors, slots)
- [x] Zone management, Parking release config
- [x] Reports with daily/building breakdowns
- [x] Parking attendant management

### Attendant Features
- [x] Attendant login and dashboard
- [x] Daily reservations view with date navigation
- [x] Reservation confirmation with photo capture

### API Endpoints (27 endpoints)
- Auth: register, login, me
- Users: list, create, update, delete, bulk-upload, **block, unblock**
- Vehicles: list, create, delete
- Buildings: list, create, delete, add-floor
- Reservations: list, create, cancel, confirm, get-qr
- **Admin Reservations: list-all (with filters), cancel-any**
- Slots: get-available
- Zones: list, create, delete
- Config: get, save
- Reports: stats, ai-insights
- Attendant: daily-reservations

## Test Credentials
| Role      | Email                      | Password   |
|-----------|----------------------------|------------|
| Admin     | admin.test@cebuana.com     | Test123!   |
| User      | user.test@cebuana.com      | Test123!   |
| New User  | newuser@cebuana.com        | Test123!   |
| Attendant | attendant.test@cebuana.com | Test123!   |

## Prioritized Backlog

### P1 (High Priority)
- [ ] Email notifications for bookings
- [ ] Push notifications for attendants
- [ ] Advanced search/filter for user reservations

### P2 (Medium Priority)
- [ ] Export reports to PDF
- [ ] User profile editing
- [ ] Dark mode support
- [ ] Backend refactoring (break server.py into modules)

### P3 (Nice to Have)
- [ ] Integration with access control systems
- [ ] Automated slot release at end of day
- [ ] SMS notifications
- [ ] Multi-language support (Filipino)
