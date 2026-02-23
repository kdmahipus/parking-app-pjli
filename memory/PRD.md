# PRD — Cebuana Lhuillier Parking Reservation System

## Original Problem Statement
Build a Parking Reservation App for a corporate group with three distinct user modes: End Users, Admin Users, and Parking Attendants. Includes vehicle management, multi-date booking, zone-based access control, VIP privileges, bulk user management, attendant operations, AI insights, and site customization.

## Core Requirements
- **User Booking & Management**: Mobile-friendly booking with multi-date support, QR codes, notifications
- **Admin Management**: Full CRUD for users/buildings/zones/slots, bulk upload with zone+building CSV columns, bulk modify, reports, AI insights, site branding
- **Parking Attendant**: Daily reservation view, confirm arrivals, report no-shows (date-guarded), QR scan
- **Advanced Booking Logic**: Zone restrictions, external building rules, VIP bypass

## Technology Stack
- **Frontend**: React 19, TailwindCSS, shadcn/ui, Recharts, Axios
- **Backend**: FastAPI, Motor (async MongoDB), PyJWT, bcrypt, Pydantic
- **Database**: MongoDB (13 collections, 25+ indexes)
- **AI**: Emergent LLM SDK (GPT-4o for insights)
- **Auth**: HttpOnly cookie-based JWT (30-min timeout)

## What's Been Implemented
- Full 3-role authentication system with session management
- Vehicle CRUD, multi-date booking, QR code generation
- Admin: User CRUD, bulk upload (CSV with main_building/zone), bulk modify, building/floor/slot management, zone management, parking config, reports, AI insights, site customization
- Attendant: Daily reservations, confirm, no-show (date-guarded), QR scan, Today button
- Notifications, profile preferences
- Code health: 25+ DB indexes, N+1 fixes, security headers, connection pooling
- Comprehensive documentation suite (16 markdown files in /docs)

## Documentation (Completed Feb 22, 2026)
All 16 documents in `/docs/`:
1. Business Requirements (BRD)
2. System Requirements Specification (SRS)
3. System Design (HLD/LLD) + Architecture, ERD, Sequence Diagrams
4. Compliance & Traceability Matrix
5. Test Plan, Test Scripts, Test Execution Results
6. User Guides (End User, Admin, Attendant)
7. Deployment Guide (AWS)

### Compiled Output (Word + PDF)
All documents compiled to `/docs/output/` (14 DOCX + 14 PDF = 28 files).
12 Mermaid diagrams rendered to PNG images and embedded in Word/PDF.
Accessible via Admin Panel > Documentation page with download buttons.
Backend endpoints: `GET /api/docs/list`, `GET /api/docs/download/{filename}`

## Bug Fix: config.py int→float (Feb 22, 2026)
- `JWT_EXPIRATION_HOURS=0.5` was parsed with `int()` causing backend crash. Changed to `float()`.

## Dedicated Slot Policy (Implemented Feb 23, 2026)
Per-building policy for strict slot assignment:
- **Building Policy**: Toggle dedicated slot mode per building (max users/slot, requires sticker, open floors)
- **Slot Registrations**: Assign users + vehicle plates to specific slots (max 5 per slot)
- **Booking Enforcement**: Regular floors - only assigned slot; Open floors - any sticker holder; No sticker - blocked
- **Admin UI**: Building Policies page with policy config, floor management, registration CRUD
- **Seed Data**: Pacific Star Building (B1/B2 dedicated, B3/B4 open, 23 slots, 7 test users)
- Collections: `building_policies`, `slot_registrations`
- Endpoints: CRUD for `/api/building-policies` and `/api/slot-registrations`

## Prioritized Backlog
### P1
- Email notifications
- CSV/Excel report exports

### P2
- Load testing infrastructure
- S3 file upload migration
- Enhanced mobile experience

## Test Accounts
| Role | Email | Password |
|------|-------|----------|
| Admin | admin.test@cebuana.com | Test123! |
| User | user.test@cebuana.com | Test123! |
| Attendant | attendant.test@cebuana.com | Test123! |
