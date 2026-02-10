# Cebuana Lhuillier Parking Reservation System - PRD

## Project Overview
Corporate parking reservation system with three user modes: End Users, Administrators, and Parking Attendants.

## Architecture
- **Frontend**: React 19 + Tailwind CSS + Shadcn UI + Recharts
- **Backend**: FastAPI (Python) with async support
- **Database**: MongoDB (motor async driver)
- **Branding**: Cebuana Lhuillier (Navy #1a2b4a, Red #d63031, White)

## Implemented Features

### End User
- [x] Mobile-friendly design with bottom navigation
- [x] JWT authentication + registration
- [x] Vehicle registration with inline dialogs (dashboard + booking)
- [x] New user onboarding flow (2-step guided setup)
- [x] Daily/weekly booking with cinema-style slot map
- [x] Repeat weekly booking (1-4 weeks)
- [x] QR code per reservation (modal display + API)
- [x] Booking cancellation + reservation history

### Admin
- [x] Dashboard with statistics, charts, AI insights
- [x] User management (CRUD, bulk upload, search/filter)
- [x] User block/unblock banning system
- [x] **Reservation management** — view all, filter (building/status/date/search), cancel any
- [x] **Advanced slot management** (Feb 10, 2026):
  - Custom alphanumeric slot labels (prefix + number OR fully custom)
  - Inline click-to-rename slots
  - Bulk add slots to existing floors (prefix or custom mode)
  - Delete individual slots (with active reservation protection)
  - Live preview of slot labels before creation
- [x] Building/floor management (create, delete)
- [x] Zone management, Parking release config
- [x] Reports + AI insights
- [x] Attendant management

### Attendant
- [x] Login + dashboard
- [x] Daily reservations view
- [x] Reservation confirmation with photo capture

### API Endpoints (30+)
- Auth: register, login, me
- Users: list, create, update, delete, bulk-upload, block, unblock
- Vehicles: list, create, delete
- Buildings: list, create, delete, add-floor
- **Slots: rename, bulk-add-to-floor, delete**
- Reservations: list, create, cancel, confirm, get-qr
- Admin Reservations: list-all (filtered), cancel-any
- Slots: get-available
- Zones, Config, Reports, Attendant endpoints

## Test Credentials
| Role | Email | Password |
|---|---|---|
| Admin | admin.test@cebuana.com | Test123! |
| User | user.test@cebuana.com | Test123! |
| New User | newuser@cebuana.com | Test123! |
| Attendant | attendant.test@cebuana.com | Test123! |

## Backlog
### P1
- [ ] Email notifications for bookings
- [ ] Push notifications for attendants

### P2
- [ ] Export reports to PDF
- [ ] User profile editing
- [ ] Backend refactoring (modularize server.py)

### P3
- [ ] Dark mode
- [ ] SMS notifications
- [ ] Multi-language (Filipino)
- [ ] Access control system integration
