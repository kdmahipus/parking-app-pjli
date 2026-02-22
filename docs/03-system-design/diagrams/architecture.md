# Architecture Diagrams
**Related:** [System Design](../system-design.md)

> All diagrams use Mermaid syntax, compatible with GitHub Markdown rendering.

---

## 1. Component Architecture (UML Component Diagram)

```mermaid
graph TB
    subgraph "Client Layer"
        Browser["Browser / Mobile"]
    end

    subgraph "Presentation Layer"
        React["React 19 SPA<br/>TailwindCSS + shadcn/ui"]
    end

    subgraph "API Gateway"
        Ingress["Kubernetes Ingress / ALB<br/>/api/* → :8001<br/>/* → :3000"]
    end

    subgraph "Application Layer"
        FastAPI["FastAPI Server"]
        Auth["Auth Module<br/>JWT + bcrypt + Sessions"]
        Routes["Route Modules<br/>13 route files"]
        Services["Services<br/>Background Tasks<br/>Notifications"]
        Models["Pydantic Models<br/>Validation"]
    end

    subgraph "Data Layer"
        MongoDB["MongoDB 7.x<br/>13 Collections<br/>25 Indexes"]
        FileStore["File Storage<br/>Floor Plan Images"]
    end

    subgraph "External"
        LLM["Emergent LLM API<br/>AI Insights"]
    end

    Browser --> React
    React --> Ingress
    Ingress --> FastAPI
    FastAPI --> Auth
    FastAPI --> Routes
    Routes --> Services
    Routes --> Models
    Routes --> MongoDB
    Routes --> FileStore
    Routes --> LLM
    Auth --> MongoDB
```

---

## 2. Deployment Architecture (UML Deployment Diagram)

```mermaid
graph TB
    subgraph "AWS Cloud"
        subgraph "VPC"
            subgraph "Public Subnet"
                ALB["Application Load Balancer<br/>HTTPS :443"]
            end
            subgraph "Private Subnet - ECS/EKS"
                subgraph "Container 1"
                    FE["Frontend<br/>React :3000<br/>nginx/serve"]
                end
                subgraph "Container 2"
                    BE["Backend<br/>FastAPI :8001<br/>uvicorn"]
                end
            end
            subgraph "Private Subnet - Data"
                Mongo["MongoDB<br/>DocumentDB / Atlas<br/>:27017"]
                EBS["EBS Volume<br/>File Uploads"]
            end
        end
        Route53["Route 53<br/>DNS"]
        ACM["ACM<br/>SSL Certificate"]
    end

    User["User Browser"] --> Route53
    Route53 --> ALB
    ALB --> FE
    ALB --> BE
    BE --> Mongo
    BE --> EBS
    ACM --> ALB
```

---

## 3. Application Layer Detail

```mermaid
graph LR
    subgraph "FastAPI Application"
        MW["Middleware Stack"]
        MW --> CORS["CORS"]
        MW --> SEC["Security Headers"]
        MW --> RL["Rate Limiter"]

        subgraph "Routes (13 modules)"
            R1["auth.py"]
            R2["users.py"]
            R3["buildings.py"]
            R4["reservations.py"]
            R5["zones.py"]
            R6["attendant.py"]
            R7["reports.py"]
            R8["notifications.py"]
            R9["parking_config.py"]
            R10["templates.py"]
            R11["site_content.py"]
            R12["vehicles.py"]
        end

        subgraph "Auth Guards"
            G1["get_current_user"]
            G2["require_admin"]
            G3["require_attendant"]
        end

        subgraph "Services"
            S1["background.py<br/>Auto no-show"]
            S2["notifications.py<br/>Create notifications"]
        end
    end
```

---

## 4. Frontend Component Tree

```mermaid
graph TD
    App["App.js<br/>Router + AuthProvider"]
    App --> Login["LoginPage"]
    App --> ProtectedRoute

    subgraph "User Routes"
        ProtectedRoute --> UD["UserDashboard"]
        ProtectedRoute --> BP["BookingPage"]
        ProtectedRoute --> VP["VehiclesPage"]
        ProtectedRoute --> RP["ReservationsPage"]
        ProtectedRoute --> PP["ProfilePage"]
    end

    subgraph "Admin Routes"
        ProtectedRoute --> AL["AdminLayout<br/>Sidebar + Nav"]
        AL --> AD["AdminDashboard"]
        AL --> UM["UserManagement"]
        AL --> BM["BuildingManagement"]
        AL --> ZM["ZoneManagement"]
        AL --> PC["ParkingConfig"]
        AL --> RPT["Reports"]
        AL --> AM["AttendantManagement"]
        AL --> SET["Settings"]
    end

    subgraph "Attendant Routes"
        ProtectedRoute --> ATT["AttendantDashboard"]
    end
```

---

*Back to: [System Design](../system-design.md) | Next: [ERD](erd.md)*
