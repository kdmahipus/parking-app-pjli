# Parking Reservation App - Product Requirements Document

## Original Problem Statement
Build a Parking Reservation App for a corporate group (Cebuana Lhuillier) with three distinct user modes:
- **End Users**: Mobile-friendly interface for pre-defined users to register vehicles, book parking spots (multi-date), and cancel bookings.
- **Admin Users**: Full control over users (bulk upload, block/unblock), buildings (create, manage floors with image layouts), parking slots (alphanumeric, bulk add), and zones (grouping buildings and assigning users). Includes dashboards and reporting.
- **Parking Attendants**: View reservations and report "no-shows".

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
