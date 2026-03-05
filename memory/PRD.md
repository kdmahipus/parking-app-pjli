# PRD — Cebuana Lhuillier Parking Reservation System
**Version:** 2.2  
**Last Updated:** March 5, 2026

---

## 1. Original Problem Statement

Build a comprehensive corporate Parking Reservation System for Cebuana Lhuillier that:
- Manages limited parking across multiple buildings
- Serves three roles: End Users (employees), Admins, and Parking Attendants
- Supports multi-building, multi-floor zone-based access control
- Enforces VIP designations, real-time occupancy tracking, and waitlisting

---

## 2. User Personas

| Role | Description |
|------|-------------|
| **End User (Parker)** | Employee who books parking via web app |
| **Admin** | Facilities/IT administrator managing the system |
| **Attendant** | On-site parking staff confirming arrivals and no-shows |

---

## 3. Core Architecture

- **Frontend:** React 19, TailwindCSS, shadcn/ui
- **Backend:** FastAPI (Python), Motor (async MongoDB)
- **Database:** MongoDB
- **Auth:** JWT HttpOnly cookies + bcrypt + device fingerprinting
- **Background Tasks:** auto no-show marking, waitlist expiry

---

## 4. What's Been Implemented

### Phase 1 — Core System (completed)
- Multi-role auth with JWT, session management, device fingerprinting
- User CRUD, bulk CSV upload, zone assignment, VIP tags, Job Family field
- Building/floor/slot management with maintenance status
- Zone-based booking rules (main building + zone restrictions)
- Multi-date booking, QR codes, reservation lifecycle
- Attendant dashboard with daily view, confirm/no-show, QR scan
- Admin reports with AI-powered insights (Emergent LLM)
- Site customization (login page branding)
- Waitlist + hourly slot timeline

### Phase 2 — Advanced Features (completed)
- Building Policies: sticker requirements, slot registrations, open floors
- Plate number uniqueness enforcement (global)
- Vehicle-level sticker validation (not just user-level)
- Job Family field + bulk upload column

### Phase 3 — Latest Release (completed Feb 25, 2026)
- **Admin Cancellation**: mandatory reason field + in-app notification to parker
- **Main Building Exclusivity**: per-building toggle restricting reservations to assigned employees (admins exempt)
- **Event Blocking**: admin module to block multiple slots for events using visual slot map
- **Password Management**: self-service change password (requires current password) + forgot password (admin notified)
- **Security Fix (CWE-312)**: all password inputs refactored to uncontrolled `useRef` components — passwords no longer stored in DOM/React state
- **Documentation Suite**: all 9 markdown files + 14 DOCX + 14 PDF output files regenerated

### Phase 4 — Bug Fix Release (completed Feb 28, 2026)
- **DEF-011 CRITICAL**: Blocked users could log in — fixed by checking `is_blocked` in login endpoint
- **DEF-012 HIGH**: Same password accepted in change-password — fixed with same-password prevention check
- **DEF-013**: Parking Config URL corrected from `/admin/config` → `/admin/parking-config`
- **DEF-014**: Login empty-field validation now shows correct field-specific error messages
- **DEF-015**: User Management full-name search now works (first + last name combined)
- **DEF-016**: "Unknown" buildings filtered from admin reports/charts
- **DEF-017**: Attendant dashboard now has QR scan button with token-entry dialog

### Phase 5 — Bug Fix Release (completed Mar 5, 2026)
Fixed 14 test cases from user's test suite:
- **TCID-PARKING-ATTENDANT-001**: No-Show button now hidden for confirmed reservations (only shows for pending)
- **TCID-ATTENDANT-MANAGEMENT-007**: Backend validates attendants must have at least one assigned building
- **TCID-ATTENDANT-MANAGEMENT-011**: Attendants can now be assigned to multiple buildings via checkbox UI
- **TCID-PARKING-RESERVATION-013**: Past hours disabled for today's date (shows "Past" label)
- **TCID-PARKING-CONFIG-013/014**: Hours outside parking config times are disabled (shows "Closed" label)
- **TCID-PARKING-RESERVATION-015**: Default booking hours auto-selected when user selects a slot
- **TCID-VEHICLE-MANAGEMENT-007/008**: Vehicle plate validation: min 2 chars, max 15 chars
- **TCID-BUILDING-POLICIES-006**: Sticker number required when policy has requires_sticker=true
- **TCID-BUILDING-POLICIES-009**: User can only be registered to one slot per building
- **TCID-BUILDING-MANAGEMENT-016**: Slot name truncated with tooltip to prevent UI overflow
- **TCID-ZONE-MANAGEMENT-004**: "Unknown" buildings filtered from zone display
- **TCID-PARKING-RESERVATION-017**: Notification detail dialog opens on click for full content view

---

## 5. Documentation Suite (`/app/docs/`)

| File | Status | Last Updated |
|------|--------|--------------|
| BRD.md | Updated — includes US-AUTH-06/07, Section 4.10 Event Blocking, BR-16 fix, BR-17–20 | Feb 25, 2026 |
| SRS.md | Updated — US-CFG-05 fixed, 2.13 Event Blocking added, admin cancel updated, NFR-05 updated | Feb 25, 2026 |
| system-design.md | Updated — new routes/models/components listed, event_blocks collection added, process map extended | Feb 25, 2026 |
| compliance-matrix.md | Updated — BR-16–20 added, US-EVT-01-03 added, DOM security control added | Feb 25, 2026 |
| test-plan.md | Updated — scope extended for new features | Feb 25, 2026 |
| test-scripts.md | Updated — TC-AUTH-11-13, TC-CFG-04-06, TC-EVT-01-05, TC-UI-18-22, TC-INT-12-13 added | Feb 25, 2026 |
| test-results.md | Updated — section 2.16 added (iterations 28+29), total updated to 186, coverage matrix updated | Feb 28, 2026 |
| test-scripts.md | Updated — TC-AUTH-14-17, TC-USR-FLT-01-07, TC-DASH-01-04, TC-ATT-QR-01-02 added | Feb 28, 2026 |
| SRS.md | Updated — US-AUTH-01 now documents is_blocked check + empty field validation; US-AUTH-06 documents same-password prevention | Feb 28, 2026 |
| compliance-matrix.md | Updated — "Blocked Account Enforcement" security control added | Feb 28, 2026 |
| attendant-guide.md | Updated — Section 6 revised to document new "Scan QR" header button + token-entry dialog | Feb 28, 2026 |
| admin-user-guide.md | Updated — Event Blocking section (12), cancellation updated, config table updated | Feb 25, 2026 |
| end-user-guide.md | Updated — 7.3 change password updated, 7.4 forgot password added | Feb 25, 2026 |
| output/ (DOCX + PDF) | 14 DOCX + 14 PDF regenerated | Feb 25, 2026 |

---

## 6. Key API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/logout` | Logout |
| POST | `/api/auth/change-password` | Change password (requires current) |
| POST | `/api/auth/forgot-password` | Forgot password (notifies admins) |
| POST | `/api/vehicles/` | Register vehicle (plate uniqueness enforced) |
| POST | `/api/reservations/` | Create reservation (exclusivity + sticker checks) |
| DELETE | `/api/admin/reservations/{id}` | Admin cancel (requires reason, notifies user) |
| POST | `/api/event-blocks/` | Create event block |
| GET | `/api/event-blocks/` | List event blocks |
| DELETE | `/api/event-blocks/{id}` | Delete event block |
| POST | `/api/parking-config` | Save config (includes main_building_exclusive) |

---

## 7. Key DB Schema Changes

| Collection | New/Modified Fields |
|-----------|---------------------|
| reservations | `vehicle_id: Optional[str]` (for event blocks) |
| parking_configs | `main_building_exclusive: bool` (NEW) |
| event_blocks | NEW collection: event_name, reason, building_id, floor_id, slot_ids[], date, start_time, end_time, reservation_ids[], created_by, created_at |

---

## 8. Test Credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | admin.test@cebuana.com | Test123! |
| User | user.test@cebuana.com | Test123! |
| Attendant | attendant.test@cebuana.com | Test123! |
| Policy User | lgdeguzman@pjlhuillier.com | Test123! |

---

## 9. Prioritized Backlog

### P1 (Next Sprint)
- Email notifications for waitlisted users (currently in-app only)
- Forgot password flow via email (currently admin-notified via in-app)

### P2 (Future)
- CSV/Excel report exports for admins
- Push notifications (mobile)
- Recurring event blocking (weekly/monthly)
- Parking analytics dashboards with heatmaps

---

## 10. Known Limitations / Out of Scope

- No email delivery (all notifications are in-app only)
- No self-service registration (users are admin-provisioned)
- No load testing > 1000 users (requires dedicated infra)
- AI insights require EMERGENT_LLM_KEY with balance
