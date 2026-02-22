# Entity Relationship Diagram
**Related:** [System Design](../system-design.md)

---

## ERD (Mermaid)

```mermaid
erDiagram
    USERS {
        string id PK "UUID"
        string email UK "unique"
        string password "bcrypt hash"
        string first_name
        string last_name
        string company
        string role "user|admin|attendant"
        string main_building FK "buildings.id"
        array assigned_buildings "building IDs"
        array tags "vip, group_head"
        boolean is_blocked
        boolean must_change_password
        string default_start_time
        string default_end_time
        int no_show_count
        string created_at "ISO datetime"
        string updated_at "ISO datetime"
    }

    SESSIONS {
        string id PK "UUID"
        string user_id FK "users.id"
        string fingerprint "User-Agent hash"
        string user_agent
        boolean revoked
        string created_at
    }

    BUILDINGS {
        string id PK "UUID"
        string name
        string address
        int total_floors
        string created_at
    }

    FLOORS {
        string id PK "UUID"
        string label
        string building_id FK "buildings.id"
        string layout_url "image path"
    }

    PARKING_SLOTS {
        string id PK "UUID"
        string label "alphanumeric"
        string floor_id FK "floors.id"
        string building_id FK "buildings.id"
        string status "active|maintenance"
        int row
        int column
    }

    RESERVATIONS {
        string id PK "UUID"
        string user_id FK "users.id"
        string slot_id FK "parking_slots.id"
        string vehicle_id FK "vehicles.id"
        string building_id FK "buildings.id"
        string floor_id FK "floors.id"
        string date "YYYY-MM-DD"
        string start_time "HH:MM"
        string end_time "HH:MM"
        string status "pending|confirmed|cancelled|no_show"
        string booking_type "main|external"
        string reason
        string qr_token UK
        boolean no_show_reported
        string photo_url
        string created_at
    }

    VEHICLES {
        string id PK "UUID"
        string user_id FK "users.id"
        string plate_number
        string make
        string model
        string color
        string building_id
        string created_at
    }

    ZONES {
        string id PK "UUID"
        string name
        array building_ids "building IDs"
        array user_ids "user IDs"
        string created_at
    }

    PARKING_CONFIGS {
        string id PK "UUID"
        string building_id FK UK "buildings.id"
        string release_time
        string default_start_time
        string default_end_time
        int booking_window_days
        boolean no_show_release_enabled
        int no_show_release_minutes
    }

    NOTIFICATIONS {
        string id PK "UUID"
        string user_id FK "users.id"
        string title
        string message
        string type "booking|cancellation|no_show"
        boolean read
        string created_at
    }

    AI_INSIGHTS {
        string id PK "UUID"
        string building_id
        string building_name
        string content "markdown"
        object data_snapshot
        string generated_by FK "users.id"
        string generated_by_name
        string generated_at
    }

    SITE_CONTENT {
        string key PK
        string heading_line1
        string heading_highlight
        string heading_line3
        string description
        string badge1_text
        string badge2_text
        string announcement
    }

    USERS ||--o{ SESSIONS : "has"
    USERS ||--o{ RESERVATIONS : "books"
    USERS ||--o{ VEHICLES : "owns"
    USERS ||--o{ NOTIFICATIONS : "receives"
    BUILDINGS ||--o{ FLOORS : "contains"
    FLOORS ||--o{ PARKING_SLOTS : "has"
    BUILDINGS ||--o| PARKING_CONFIGS : "configured by"
    PARKING_SLOTS ||--o{ RESERVATIONS : "reserved in"
    VEHICLES ||--o{ RESERVATIONS : "used in"
    ZONES }o--o{ BUILDINGS : "groups"
    ZONES }o--o{ USERS : "assigns"
    USERS ||--o{ AI_INSIGHTS : "generates"
```

---

## Index Summary

| Collection | Indexes |
|-----------|---------|
| users | `id` (unique), `email` (unique) |
| sessions | `id` (unique), `user_id` |
| reservations | `id` (unique), `user_id`, `building_id`, `slot_id`, `date`, `qr_token`, compound(`slot_id+date+status`) |
| buildings | `id` (unique) |
| floors | `id` (unique), `building_id` |
| parking_slots | `id` (unique), `floor_id` |
| vehicles | `id` (unique), `user_id` |
| zones | `id` (unique) |
| notifications | `id` (unique), compound(`user_id+created_at`) |
| parking_configs | `building_id` (unique) |
| ai_insights | `id`, `generated_at` |
| site_content | `key` (unique) |

---

*Back to: [System Design](../system-design.md) | Next: [Sequence Diagrams](sequences.md)*
