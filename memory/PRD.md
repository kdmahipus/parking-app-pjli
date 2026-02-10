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
- [x] Vehicle registration with inline dialogs
- [x] New user onboarding flow (guided setup)
- [x] Daily/weekly booking with cinema-style slot map
- [x] Repeat weekly booking (1-4 weeks)
- [x] QR code per reservation (modal + API)
- [x] Booking cancellation + reservation history

### Admin
- [x] Dashboard with statistics, charts, AI insights
- [x] User management (CRUD, bulk upload, block/unblock)
- [x] Reservation management (view all, filter, cancel any)
- [x] Advanced slot management (prefix/custom labels, inline rename, bulk add, delete)
- [x] Building/floor management
- [x] **Zone Management** (Feb 10, 2026) — fully reworked:
  - Multi-user assignment with checkbox list and search
  - Select All / Deselect All
  - Edit zones after creation
  - Zone enforcement — if building has zones, only assigned users can book
  - Unassigned users warning with summary stats
  - User `assigned_buildings` synced automatically
- [x] Parking release config
- [x] Reports + AI insights
- [x] Attendant management

### Attendant
- [x] Login + dashboard, daily reservations view, confirmation with photo

## Test Credentials
| Role | Email | Password |
|---|---|---|
| Admin | admin.test@cebuana.com | Test123! |
| User | user.test@cebuana.com | Test123! |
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
- [ ] Dark mode, SMS notifications, multi-language (Filipino)
