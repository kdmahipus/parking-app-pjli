# Product Requirements Document — Parking Reservation System

## Original Problem Statement
Full-stack parking reservation system for pjlhuillier / Cebuana Lhuillier, deployable on-prem to Huawei Cloud Stack (HCS) via Cloud Container Engine (CCE/Kubernetes). Must support a Database Abstraction layer (MongoDB ↔ Couchbase swap), Huawei OBS storage, feature toggles (AI Insights, Attendant Mode), stateless K8s scaling, and comprehensive VAPT/QAT remediation.

## User Personas
- **End User** — books slots, manages vehicles, self-checks-in (when Attendant Mode off), joins waitlists.
- **Parking Attendant** — scans QR, performs on-site check-in/out, reports no-shows (when Attendant Mode on).
- **Admin** — manages buildings/floors/slots, users, feature flags, views reports and audit logs.

## Core Capabilities (implemented)
- Multi-building, multi-floor, grid-based parking layouts
- Reservation lifecycle: Pending → Confirmed → In Use → Completed/Cancelled/No-Show
- Vehicle registry with duplicate-plate protection
- Self check-in and Attendant check-in flows (toggle-driven)
- Waitlist with position tracking
- QR-token check-in
- Admin dashboards with utilization reports and audit log
- AI Insights (toggleable, Emergent LLM backed)
- Database Abstraction (MongoDB ↔ Couchbase) with runtime proxy fallback
- Storage Abstraction (Local ↔ Huawei OBS / S3-compatible)
- Kubernetes/CCE manifests for Huawei stateless deploy
- Comprehensive user guides, architecture, ERD, sequence diagrams (PDF + DOCX)
- UAT test cases document (Prisma Access Browser)

## Implemented — Changelog
- **2026-02-09** Fixed `GET /api/reservations` 500 (KeyError `created_at`) — defensive `.get()` fallback + legacy row backfill. Verified by testing agent (iteration_45) across all 3 roles.
- **2026-02-09** Generated UAT Test Cases doc (`04c_UAT_Test_Cases.pdf/.docx`) covering 34 scenarios across 12 modules; includes Prisma Access Browser instructions and UAT URL `http://parking-app.pjlhuillier.uat/`.
- Database Proxy (`_DatabaseProxy`) auto-falls back from Couchbase → MongoDB on connection failure.
- Feature flags `AI_INSIGHTS_ENABLED`, `ATTENDANT_MODE_ENABLED` with `/api/system/features` endpoint.
- Self check-in route `POST /api/reservations/{id}/checkin`.
- Huawei OBS storage abstraction for floor layouts.
- `RUN_BACKGROUND_TASKS` env flag for stateless K8s scaling.
- 14 Mermaid architecture/sequence diagrams.
- Full compiled docs: BRD, SRS, System Design, Compliance Matrix, Test Plan, User Guides, Deployment Guide.
- Huawei CCE K8s manifests at `/app/deploy/k8s/`.

## Backlog (Prioritized)
- **P1** — Forgot Password via Email link (requires email provider choice: Resend / SendGrid / Gmail SMTP)
- **P1** — Waitlist email notifications when a slot opens
- **P2** — CSV/Excel report exports for admin
- **P2** — Decommission runbook for old environment (VAPT V-05 finding)
- **P2** — Audit log retention policy & archival

## Known Risks
- NoSQL abstraction drift (Mongo vs Couchbase operator semantics) — mitigated by proxy fallback but still a code-review hotspot.
- Diagram rendering pipeline (`render_diagrams_playwright.py`) is fragile; auto-backup to `_sources/` added.

## Tech Stack
- Frontend: React 18, TailwindCSS, shadcn/ui, lucide-react
- Backend: FastAPI (Python 3.11), motor (MongoDB), couchbase SDK, Pydantic v2
- AI: emergentintegrations (Universal LLM Key)
- Storage: Local FS or boto3 → Huawei OBS
- Deploy: Huawei CCE (Kubernetes), nginx frontend proxy, supervisor
- Docs: python-docx, markdown, weasyprint, playwright-based mermaid
