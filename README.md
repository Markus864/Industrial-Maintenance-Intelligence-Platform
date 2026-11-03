# Industrial Maintenance Intelligence Platform

A cloud-connected, AI-assisted maintenance platform that gives technicians instant access to critical machine information, automates work order documentation, and delivers automated root cause analysis — eliminating paper-based workflows and reducing mean time to repair (MTTR).

## Project Overview

This platform integrates with existing plant infrastructure (Siemens TIA Portal PLCs, eMaint CMMS, intranet document management) and deploys as a Progressive Web App (PWA) accessible from technician phones and rugged iPads by scanning a QR code at the machine.

**Key Outcomes:**
- Instant access to electrical/mechanical drawings, manuals, and past work orders at the machine
- AI chatbot (Google Gemini) for guided troubleshooting with citations from verified asset documents
- Automated corrective action write-back to eMaint
- Automated 5 Whys root cause analysis for downtime events >120 minutes
- Full downtime traceability with timestamped asset/technician attribution
- On-premise production deployment (~$3,000–$8,000/year cost savings vs. full cloud)

---

## Architecture

### Two-Environment Deployment

| Environment | Infrastructure | Purpose |
|---|---|---|
| **Development/Testing** (Weeks 1–24) | GCP Cloud VM | Full Docker stack, mock/test data, TIA Portal Simulator |
| **Production** (Post Go-Live) | On-Premise Server | Identical Docker stack, live plant data, real S7 PLC connections |

### High-Level Component Map

```
                    ┌─────────────────────────────────────┐
                    │         Plant Floor (OT Network)    │
                    │  ┌──────────┐    ┌───────────────┐  │
                    │  │ Siemens  │    │  Industrial   │  │
                    │  │   PLC    │◄──►│      PC       │  │
                    │  └──────────┘    │  (S7 Poller + │  │
                    │                  │   SMB Sync)   │  │
                    └──────────────────┴───────┬───────┘  │
                                               │ mTLS     │
                    ┌──────────────────────────▼────────┐  │
                    │         Platform (On-Prem / GCP)  │  │
                    │  ┌─────────┐  ┌────────────────┐  │  │
                    │  │ FastAPI │  │  PostgreSQL 15  │  │  │
                    │  │ Backend │  │  + pgvector     │  │  │
                    │  └────┬────┘  └────────────────┘  │  │
                    │       │  ┌──────────────────────┐  │  │
                    │       └──│  Celery + Redis       │  │  │
                    │          │  (Background Tasks)   │  │  │
                    │          └──────────────────────┘  │  │
                    │  ┌─────────────────────────────┐   │  │
                    │  │     React 18 PWA (Vite)     │   │  │
                    │  └─────────────────────────────┘   │  │
                    └────────────────────────────────────┘  │
                              ▲                              │
                    ┌─────────┴──────────┐                  │
                    │  Technician Phone  │                  │
                    │   (QR Code Scan)   │                  │
                    └────────────────────┘                  │
```

---

## Technology Stack

| Layer | Technology |
|---|---|
| **Backend API** | Python 3.12 + FastAPI |
| **ORM / Migrations** | SQLAlchemy 2.0 + Alembic |
| **Task Queue** | Celery + Redis |
| **Validation** | Pydantic v2 |
| **AI / Chatbot** | Google Gemini API (`gemini-2.5-flash` with fallback support) |
| **Database** | PostgreSQL 15 + pgvector |
| **Containerization** | Docker + Docker Compose |
| **IaC** | Terraform (GCP dev/test only) |
| **CI/CD** | GitHub Actions |
| **Frontend** | React 18 + Vite + Tailwind CSS |
| **PWA** | Web App Manifest + Service Worker |
| **Auth** | JWT (4-hour expiry) + phone number authentication |
| **PLC Integration** | python-snap7 (S7 protocol, read-only) |
| **Document Sync** | watchdog + smbprotocol |
| **WAF (Dev)** | GCP Cloud Armor |
| **WAF (Prod)** | NGINX + ModSecurity OWASP CRS |
| **Secrets (Dev)** | GCP Secret Manager |
| **Secrets (Prod)** | Restricted `.env` file |

---

### Where the AI runs

The app, the database and all plant data run on your own server (Docker), and the PLC poller only reads from the PLC. The chatbot and the 5 Whys write-ups call Google's Gemini API, so questions and the document excerpts they cite are sent to the cloud. Every AI call goes through `backend/app/services/ai.py`, so swapping in a local model (for example Ollama) means changing that one file.

---

## Repository Structure

```
├── backend/                    # FastAPI backend application
│   ├── app/
│   │   ├── api/v1/endpoints/   # Route handlers
│   │   ├── core/               # Config, security, logging
│   │   ├── db/                 # Database session, base
│   │   ├── models/             # SQLAlchemy models (8 tables)
│   │   ├── schemas/            # Pydantic v2 schemas
│   │   ├── services/           # Business logic, eMaint API, Gemini AI
│   │   └── tasks/              # Celery tasks (5 Whys, doc indexing)
│   └── tests/
├── frontend/                   # React 18 + Vite PWA
│   └── src/
│       ├── components/         # Reusable UI components
│       ├── pages/              # Route pages (QR scan, sign-on, docs, chatbot)
│       ├── hooks/              # Custom React hooks
│       ├── services/           # API client, auth, document service
│       ├── store/              # State management
│       └── utils/
├── edge-services/              # Windows Services (Industrial PC)
│   ├── plc-poller/             # S7 PLC poller (python-snap7, 5s interval)
│   └── smb-sync/               # SMB document sync (watchdog + smbprotocol)
├── infrastructure/             # Terraform IaC + deployment scripts
│   ├── terraform/
│   │   ├── modules/            # Reusable GCP modules
│   │   └── environments/       # dev / prod configurations
│   └── scripts/                # Deployment, backup, cutover scripts
├── database/                   # Alembic migrations + seed data
│   └── migrations/versions/
├── mock-plc/                   # TIA Portal mock project (2 machines, 8 faults)
├── docs/                       # Architecture, API, deployment, security docs
│   ├── architecture/
│   ├── api/
│   ├── agent-knowledge.md      # Index for persistent Codex context and private operator notes
│   ├── deployment/
│   └── security/
└── .github/workflows/          # CI/CD pipelines
```

---

## Project Phases

### Phase 1 — Foundation & Infrastructure (Weeks 1–8)
- [ ] Terraform IaC for GCP dev/test environment
- [ ] Docker Compose stack (API, DB, Redis, Worker, NGINX)
- [ ] GitHub Actions CI/CD with OWASP ZAP security gate
- [ ] PostgreSQL schema (8 tables) with Alembic migrations
- [ ] TIA Portal mock PLC project (2 machines, 8 fault scenarios)
- [ ] S7 PLC poller Windows Service + SQLite event buffer
- [ ] SMB document sync Windows Service
- [ ] Cybersecurity documentation package

### Phase 2 — Core Platform Development (Weeks 6–16)
- [ ] eMaint API integration (WO CRUD, asset mapping, sign-on/off, inventory)
- [ ] QR code generation and print-ready label output
- [ ] Technician PWA (QR scan → sign-on → document tree → chatbot → sign-off)
- [ ] Document repository (indexed, versioned, access logged)
- [ ] Document admin portal
- [ ] End-to-end workflow validation on GCP

### Phase 3 — AI, Automation & Production Cutover (Weeks 14–24)
- [ ] AI chatbot: Google Gemini API (doc retrieval, inventory, web search)
- [ ] Corrective action refinement workflow
- [ ] Automated 5 Whys generation with eMaint write-back (Celery)
- [ ] Supervisor/management reporting dashboard
- [ ] On-prem production server setup and hardening
- [ ] Pre-production penetration test and remediation
- [ ] Production cutover (4–6 hour window)
- [ ] User training materials
- [ ] 30-day hypercare support

---

## Getting Started (Development)

### Prerequisites
- Docker and Docker Compose
- Python 3.12+
- Node.js 20+
- GCP account with billing enabled (for dev environment)
- Terraform CLI

### Quick Start

```bash
# Clone the repository
git clone https://github.com/markus864/industrial-maintenance-intelligence-platform.git
cd industrial-maintenance-intelligence-platform

# Copy environment template
cp .env.example .env
# Edit .env with your credentials

# Start the full development stack
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Run database migrations
docker compose exec api alembic upgrade head

# Access the application
# API:       http://localhost:8000
# API Docs:  http://localhost:8000/docs
# Frontend:  http://localhost:3000
```

### Environment Variables
See [`.env.example`](.env.example) for all required variables. Key groups:

- `DATABASE_*` — PostgreSQL connection
- `REDIS_URL` — Celery broker
- `GEMINI_API_KEY` — Google Gemini API (Phase 3, Week 14+)
- `EMAINT_*` — eMaint CMMS API credentials
- `DEMO_PLC_*` — prototype PLC bridge settings before eMaint is live
- `JWT_SECRET_KEY` — Auth token signing
- `GCP_*` — Cloud Storage and Secret Manager (dev only)

---

## RBAC Roles

| Role | Permissions |
|---|---|
| **Technician** | View work orders, access documents, use chatbot, sign on/off |
| **Supervisor** | All technician + approve corrective actions, view reports, review 5 Whys |
| **Admin** | All supervisor + user management, system config, document admin |
| **Read-Only** | View dashboards and completed WO history only |

MFA required for Admin and Supervisor roles.

---

## Security

- OT network isolation: Industrial PC is the only OT-to-platform bridge (one-way outbound only)
- mTLS on PLC tunnel, TLS 1.3 on all HTTPS
- JWT authentication with 4-hour expiry
- OWASP ModSecurity CRS (production WAF)
- OWASP ZAP security gate in CI/CD
- Pre-production penetration test required before go-live
- Secrets: GCP Secret Manager (dev) / restricted `.env` (prod, not in repo)

---

## PLC Fault Scenarios (Mock/Test)

Two pilot machines, 8 fault scenarios each:

1. E-Stop triggered
2. Over-temperature alarm
3. Pressure fault
4. Conveyor jam
5. Drive fault
6. Sensor loss
7. Communications timeout
8. Power cycle event

---

## Contributing

This repository follows GitHub Flow. All work happens on feature branches and is merged to `master` via pull request after CI passes.

Branch naming: `feature/`, `fix/`, `chore/`, `docs/`

---

## License

Proprietary. All rights reserved.
