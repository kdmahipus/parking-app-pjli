# Entity Relationship Diagram
**Related:** [System Design](../system-design.md)

---

## ERD (Mermaid)

```mermaid
erDiagram
    USERS {
        string id PK
        string email UK
        string password
        string first_name
        string last_name
        string company
        string role
        string main_building FK
        string assigned_buildings
        string tags
        boolean is_blocked
        boolean must_change_password
        string default_start_time
        string default_end_time
        int no_show_count
        string created_at
        string updated_at
    }

    SESSIONS {
        string id PK
        string user_id FK
        string fingerprint
        string user_agent
        boolean revoked
        string created_at
    }

    BUILDINGS {
        string id PK
        string name
        string address
        int total_floors
        string created_at
    }

    FLOORS {
        string id PK
        string label
        string building_id FK
        string layout_url
    }

    PARKING_SLOTS {
        string id PK
        string label
        string floor_id FK
        string building_id FK
        string status
        int row
        int column
    }

    RESERVATIONS {
        string id PK
        string user_id FK
        string slot_id FK
        string vehicle_id FK
        string building_id FK
        string floor_id FK
        string date
        string start_time
        string end_time
        string status
        string booking_type
        string reason
        string qr_token UK
        boolean no_show_reported
        string photo_url
        string created_at
    }

    VEHICLES {
        string id PK
        string user_id FK
        string plate_number
        string make
        string model
        string color
        string building_id
        string created_at
    }

    ZONES {
        string id PK
        string name
        string building_ids
        string user_ids
        string created_at
    }

    PARKING_CONFIGS {
        string id PK
        string building_id FK
        string release_time
        string default_start_time
        string default_end_time
        int booking_window_days
        boolean no_show_release_enabled
        int no_show_release_minutes
    }

    NOTIFICATIONS {
        string id PK
        string user_id FK
        string title
        string message
        string type
        boolean read
        string created_at
    }

    AI_INSIGHTS {
        string id PK
        string building_id
        string building_name
        string content
        string data_snapshot
        string generated_by FK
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
    BUILDINGS ||--o{ PARKING_CONFIGS : "configured-by"
    PARKING_SLOTS ||--o{ RESERVATIONS : "reserved-in"
    VEHICLES ||--o{ RESERVATIONS : "used-in"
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
