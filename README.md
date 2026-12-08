# Industrial Maintenance Intelligence Platform

When a machine goes down, a lot of the downtime goes to finding things: the prints, the manual, what happened the last time it faulted. This platform puts all of that one QR-code scan away.

A technician scans the code on a machine's panel and their phone shows that machine's drawings, manuals and past work orders. They can ask the AI what a fault means, and it answers from that machine's own documents, with references. A read-only poller collects fault data from Siemens S7 PLCs. When downtime runs long, the platform drafts a 5 Whys for the technician to review.

It ships with a practice PLC project (2 machines, 8 faults), so you can try it without a plant.

## Features

- **QR code per machine** that opens its drawings, manuals and work-order history on a phone or tablet (installable PWA)
- **AI troubleshooting chat** that answers from the machine's own documents and cites them
- **Read-only S7 PLC poller** (python-snap7) that logs fault events with timestamps
- **Automatic 5 Whys draft** for long downtime events, for a technician or supervisor to review
- **Document sync** from a plant file share (SMB) into a searchable, versioned repository
- **Role-based access**: technician, supervisor, admin, read-only

You don't need all of it. The QR-code-to-documents part on its own saves time at most plants.

---

## Architecture

```
          Plant floor (OT network)
  ┌───────────────┐      ┌──────────────────────┐
  │ Siemens S7    │◄────►│ Edge PC              │
  │ PLC           │ read │ PLC poller + SMB sync│
  └───────────────┘ only └──────────┬───────────┘
                                    │ outbound only (mTLS)
          Platform (your server, Docker)
  ┌─────────────────────────────────▼───────────┐
  │ FastAPI backend   PostgreSQL 15 + pgvector  │
  │ Celery + Redis (5 Whys, document indexing)  │
  │ React 18 PWA (Vite)                         │
  └─────────────────────────────▲───────────────┘
                                │
                     Technician phone (QR scan)
```

The edge PC is the only bridge between the OT network and the platform, and it only sends data outward.

### Where the AI runs

The app, the database and all plant data run on your own server (Docker), and the PLC poller only reads from the PLC. The chatbot and the 5 Whys write-ups call Google's Gemini API, so questions and the document excerpts they cite are sent to the cloud. Every AI call goes through `backend/app/services/ai.py`, so swapping in a local model (for example Ollama) means changing that one file.

---

## Technology stack

| Layer | Technology |
|---|---|
| Backend API | Python 3.12 + FastAPI |
| ORM / migrations | SQLAlchemy 2.0 + Alembic |
| Task queue | Celery + Redis |
| Validation | Pydantic v2 |
| AI | Google Gemini API (`gemini-2.5-flash`, with fallback) |
| Database | PostgreSQL 15 + pgvector |
| Containers | Docker + Docker Compose |
| Infrastructure as code | Terraform (optional cloud dev environment) |
| CI/CD | GitHub Actions |
| Frontend | React 18 + Vite + Tailwind CSS, installable PWA |
| Auth | JWT (4-hour expiry) |
| PLC integration | python-snap7 (S7 protocol, read-only) |
| Document sync | watchdog + smbprotocol |
| Production WAF | NGINX + ModSecurity OWASP CRS |

---

## Repository structure

```
├── backend/            # FastAPI app: API routes, models, services, Celery tasks
├── frontend/           # React 18 + Vite PWA (QR scan, assets, work orders, reports)
├── edge-services/
│   ├── plc-poller/     # Read-only S7 poller (python-snap7, 5 s interval)
│   └── smb-sync/       # File-share document sync
├── mock-plc/           # Practice TIA Portal project: 2 machines, 8 faults
├── database/           # Alembic migrations + seed data
├── infrastructure/     # Terraform + deployment scripts (optional)
├── docs/               # Architecture, API, deployment and security notes
└── .github/workflows/  # CI/CD
```

---

## Getting started

### Prerequisites
- Docker and Docker Compose
- Python 3.12+
- Node.js 20+
- A Google Gemini API key (for the chat and 5 Whys features)

### Quick start

```bash
git clone https://github.com/Markus864/Industrial-Maintenance-Intelligence-Platform.git
cd Industrial-Maintenance-Intelligence-Platform

cp .env.example .env
# Edit .env with your settings

docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
docker compose exec api alembic upgrade head

# API:       http://localhost:8000
# API docs:  http://localhost:8000/docs
# Frontend:  http://localhost:3000
```

### Environment variables
See [`.env.example`](.env.example). Main groups:

- `DATABASE_*`: PostgreSQL connection
- `REDIS_URL`: Celery broker
- `GEMINI_API_KEY`: Google Gemini API
- `DEMO_PLC_*`: practice PLC connection
- `JWT_SECRET_KEY`: auth token signing
- `EMAINT_*`: CMMS connection (only if you connect a CMMS; see the roadmap)
- `GCP_*`: optional cloud dev environment

### Practice faults (mock PLC)

The mock project has 2 machines with 8 faults each:

1. E-Stop triggered
2. Over-temperature alarm
3. Pressure fault
4. Conveyor jam
5. Drive fault
6. Sensor loss
7. Communications timeout
8. Power cycle event

---

## Roles

| Role | Can do |
|---|---|
| Technician | View work orders, open documents, use the chat, sign on and off a job |
| Supervisor | Everything a technician can, plus approve corrective actions, view reports, review 5 Whys |
| Admin | Everything a supervisor can, plus users, settings and document admin |
| Read-only | Dashboards and completed work-order history |

MFA is required for admin and supervisor accounts.

---

## Security

- The edge PC is the only OT-to-platform bridge, and it sends data outward only
- The PLC poller only reads; it never writes to the PLC
- mTLS from the edge PC, TLS 1.3 on all HTTPS
- JWT authentication with 4-hour expiry
- OWASP ModSecurity CRS in production, OWASP ZAP scan in CI
- Secrets stay out of the repository (`.env`, not committed)

---

## Roadmap

- CMMS connector to write corrective actions and 5 Whys back to work orders (eMaint first)
- Supervisor reporting dashboard
- Print-ready QR label sheets
- Local-model option for plants that need all AI on site

---

## Contributing

GitHub Flow: work on a feature branch (`feature/`, `fix/`, `chore/`, `docs/`) and open a pull request to `master` once CI passes.

## License

Proprietary. All rights reserved.
