# Sequence Diagrams
**Related:** [System Design](../system-design.md)

> All diagrams use Mermaid syntax, compatible with GitHub Markdown rendering.

---

## 1. User Login Sequence

```mermaid
sequenceDiagram
    actor User
    participant Browser as React SPA
    participant Ingress as K8s Ingress
    participant API as FastAPI
    participant Auth as Auth Module
    participant DB as MongoDB

    User->>Browser: Enter email & password
    Browser->>Ingress: POST /api/auth/login
    Ingress->>API: Route to :8001
    API->>Auth: Rate limit check (5/min)
    alt Rate limit exceeded
        Auth-->>Browser: 429 Too Many Requests
    end
    API->>DB: find_one({email})
    DB-->>API: User document
    API->>Auth: verify_password(input, bcrypt_hash)
    alt Invalid credentials
        Auth-->>Browser: 401 Invalid credentials
    end
    alt User is blocked
        Auth-->>Browser: 403 Account blocked
    end
    API->>Auth: generate_device_fingerprint(User-Agent)
    API->>DB: Insert session {id, user_id, fingerprint, revoked: false}
    API->>Auth: create_access_token({sub, role, fp, sid}, exp=30min)
    Auth-->>API: JWT token
    API-->>Browser: 200 {user, token} + Set-Cookie (HttpOnly, Secure)
    Browser->>Browser: Store user in AuthContext
    alt must_change_password = true
        Browser->>User: Redirect to Change Password dialog
    else Role-based redirect
        Browser->>User: Redirect to /dashboard | /admin | /attendant
    end
```

---

## 2. Parking Reservation Booking Sequence

```mermaid
sequenceDiagram
    actor User
    participant Browser as React SPA
    participant API as FastAPI
    participant Auth as Auth Guard
    participant DB as MongoDB

    User->>Browser: Navigate to /book
    Browser->>API: GET /api/buildings (cookie auth)
    API->>Auth: Validate JWT + session + fingerprint
    Auth-->>API: current_user
    API->>DB: Find all buildings with floors & slots
    DB-->>Browser: Building list

    User->>Browser: Select building, floor, dates
    Browser->>API: GET /api/slots/available?building_id=X&date=Y&floor_id=Z
    API->>DB: Find slots for floor
    API->>DB: Find reservations for date (pending/confirmed)
    DB-->>API: Reserved slot IDs
    API-->>Browser: Slots with is_available flag

    User->>Browser: Select available slot & vehicle
    Browser->>API: POST /api/reservations {slot_id, vehicle_id, dates[], start_time, end_time, reason?}
    API->>Auth: Validate current_user
    API->>DB: Check user is not blocked
    API->>DB: Find slot → get building_id

    alt External booking (non-main building)
        API->>DB: Find user's zones → get zone_building_ids
        API->>API: Validate building is in user's zone
        API->>API: Enforce single-day + reason required
    end

    loop For each date
        API->>DB: Check slot not already reserved (slot_id + date + status)
        API->>DB: Check user has no overlapping booking
        API->>API: Generate UUID + QR token
        API->>DB: Insert reservation document
    end

    API-->>Browser: 200 {reservation(s) with QR token}
    Browser->>User: Show confirmation with QR code
```

---

## 3. Attendant No-Show Reporting Sequence

```mermaid
sequenceDiagram
    actor Attendant
    participant Browser as React SPA
    participant API as FastAPI
    participant Auth as Auth Guard
    participant DB as MongoDB
    participant Notif as Notification Service

    Attendant->>Browser: Open Attendant Dashboard
    Browser->>API: GET /api/attendant/daily-reservations?date=today&building_id=X
    API->>Auth: Validate JWT (role: attendant|admin)
    API->>DB: Find reservations for date + building
    API->>DB: Batch enrich (user names, vehicle plates, slot labels)
    DB-->>Browser: Enriched reservation list

    Attendant->>Browser: Click "No Show" on a reservation
    Browser->>API: POST /api/attendant/reservations/{id}/report-no-show
    API->>Auth: require_attendant guard
    API->>DB: Find reservation by ID
    
    alt Reservation not found
        API-->>Browser: 404
    end
    alt Status is cancelled/completed
        API-->>Browser: 400 "Cannot report no-show for {status}"
    end
    alt Reservation date is in the future
        API-->>Browser: 400 "Cannot report no-show for a future reservation"
    end

    API->>DB: Update reservation {status: no_show, no_show_reported: true}
    API->>DB: Increment user.no_show_count
    API->>DB: Find building name
    API->>Notif: create_notification(user_id, "No-Show Reported", message)
    Notif->>DB: Insert notification document
    API-->>Browser: 200 {message: "No-show reported"}
    Browser->>Attendant: Update UI (status badge changes)
```

---

## 4. Admin Bulk User Upload Sequence

```mermaid
sequenceDiagram
    actor Admin
    participant Browser as React SPA
    participant API as FastAPI
    participant Auth as Auth Guard
    participant DB as MongoDB

    Admin->>Browser: Click "Bulk Upload" in User Management
    Admin->>Browser: Select CSV file + set default password
    Browser->>API: POST /api/users/bulk-upload (multipart/form-data)
    API->>Auth: require_admin guard

    API->>API: Parse CSV with pandas
    alt Missing required columns
        API-->>Browser: 400 "Missing required column: X"
    end

    API->>DB: Batch fetch existing emails ($in query)
    API->>DB: Batch fetch all buildings (name→ID map)
    API->>DB: Batch fetch all zones (name→doc map)
    API->>API: Hash default password (once, reuse for all)

    loop For each CSV row
        alt Email already exists
            API->>API: Skip (increment skipped count)
        else New user
            API->>API: Resolve main_building name → ID
            API->>API: Queue zone assignment if zone column present
            API->>DB: Insert user document
        end
    end

    loop For each zone with queued users
        API->>DB: $addToSet user_ids to zone
    end

    API-->>Browser: 200 {created, skipped, zone_assignments, errors[]}
    Browser->>Admin: Show upload summary dialog
```

---

## 5. QR Code Scan Verification Sequence

```mermaid
sequenceDiagram
    actor Attendant
    participant Browser as React SPA
    participant API as FastAPI
    participant Auth as Auth Guard
    participant DB as MongoDB

    Attendant->>Browser: Navigate to /scan/:qrToken
    Browser->>API: GET /api/scan/{qr_token}
    API->>Auth: require_attendant guard
    API->>DB: Find reservation by qr_token
    
    alt Not found
        API-->>Browser: 404 "Reservation not found"
    end

    API->>DB: Find slot (label)
    API->>DB: Find floor (label)
    API->>DB: Find building (name)
    API->>DB: Find vehicle (plate_number)
    API->>DB: Find user (first_name, last_name)

    API-->>Browser: 200 {reservation details, slot, floor, building, vehicle, user}
    Browser->>Attendant: Display reservation verification card
    
    opt Confirm arrival
        Attendant->>Browser: Click "Confirm"
        Browser->>API: PUT /api/reservations/{id}/confirm
        API->>DB: Update status → confirmed
        API-->>Browser: 200 "Reservation confirmed"
    end
```

---

## 6. Auto No-Show Background Task Sequence

```mermaid
sequenceDiagram
    participant Task as Background Task
    participant DB as MongoDB
    participant Notif as Notification Service

    loop Every 5 minutes
        Task->>Task: Get current UTC date + time
        
        Task->>DB: Find PENDING reservations where date < today
        Task->>DB: Find PENDING reservations where date = today AND end_time <= now
        
        alt No-show reservations found
            Task->>DB: Batch update status → no_show, no_show_reported → true
            loop For each no-show
                Task->>DB: Find building name
                Task->>Notif: Create notification for user
                Task->>DB: Increment user.no_show_count
            end
        end

        Note over Task,DB: Slot Release Phase
        Task->>DB: Find NO_SHOW reservations (slot_released != true, date <= today)
        loop For each no-show reservation
            Task->>DB: Find parking_config for building
            alt no_show_release_enabled = true
                Task->>Task: Check if release_minutes elapsed since end_time
                alt Time elapsed
                    Task->>DB: Set slot status → available
                    Task->>DB: Set reservation.slot_released → true
                end
            end
        end
    end
```

---

## 7. Session Validation Sequence (Every Authenticated Request)

```mermaid
sequenceDiagram
    participant Browser as React SPA
    participant API as FastAPI
    participant Auth as get_current_user
    participant DB as MongoDB

    Browser->>API: Any authenticated request (cookie: auth_token=JWT)
    API->>Auth: Extract token from cookie (fallback: Authorization header)
    Auth->>Auth: jwt.decode(token, JWT_SECRET)
    
    alt Token expired (>30min)
        Auth-->>Browser: 401 Unauthorized
        Browser->>Browser: Redirect to /login
    end

    Auth->>Auth: Extract {sub: user_id, role, fp: fingerprint, sid: session_id}
    Auth->>DB: Find session by session_id
    
    alt Session revoked or not found
        Auth-->>Browser: 401 Session expired
    end

    Auth->>Auth: Compare fingerprint with request User-Agent hash
    alt Fingerprint mismatch
        Auth-->>Browser: 401 Session fingerprint mismatch
    end

    Auth->>DB: Find user by user_id
    alt User blocked
        Auth-->>Browser: 403 Account blocked
    end

    Auth-->>API: current_user dict
    API->>API: Process request with user context
```

---

*Back to: [System Design](../system-design.md) | Next: [Compliance Matrix](../compliance-matrix.md)*
