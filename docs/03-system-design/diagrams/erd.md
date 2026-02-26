# Entity Relationship Diagram
**Related:** [System Design](../system-design.md)

---

## ERD (Mermaid)

![ERD (Mermaid)](../../images/erd_1.png)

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
| waitlist_entries | `id` (unique), compound(`building_id+preferred_date+status`) |
| building_policies | `id` (unique), `building_id` (unique) |
| slot_registrations | `id` (unique), compound(`slot_id+user_id+status`) |

---

*Back to: [System Design](../system-design.md) | Next: [Sequence Diagrams](sequences.md)*
