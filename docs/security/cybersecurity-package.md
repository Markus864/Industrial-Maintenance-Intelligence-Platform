# Cybersecurity Documentation Package
## Industrial Maintenance Intelligence Platform v1.0

**Classification:** Internal — Restricted  
**Version:** 1.0  
**Date:** April 2026  
**Status:** Phase 1 Deliverable

---

## 1. Executive Summary

The Industrial Maintenance Intelligence Platform connects plant-floor OT equipment (Siemens S7-300 PLCs, intranet document shares) to a web-accessible application used by maintenance technicians. This document describes the security architecture, controls, threat model, and operational security requirements for IT/OT security review and approval.

**Key security principle:** The platform is strictly read-only from the OT network's perspective. No data flows from the platform into the OT network. The Industrial PC is the sole, hardened bridge between environments.

---

## 2. Network Architecture & Security Boundaries

### 2.1 Environment Zones

```
┌─────────────────────────────────────────────────────────────┐
│  ZONE 1: OT Network (Plant Floor)                           │
│  ┌──────────────┐    ┌─────────────────────────────────┐   │
│  │ Siemens PLCs │    │ Industrial PC (Windows)          │   │
│  │ S7-300 CPUs  │◄──►│  - S7 Poller (read-only)        │   │
│  │ (read-only)  │    │  - SMB Sync (read-only)          │   │
│  └──────────────┘    │  - Isolated from corporate LAN   │   │
│                      └──────────────┬────────────────────┘  │
│  ┌───────────────────┐              │ Outbound only          │
│  │ Intranet SMB Share│─────────────►│ mTLS tunnel           │
│  └───────────────────┘              │                        │
└─────────────────────────────────────┼────────────────────────┘
                                      │
                    ┌─────────────────▼────────────────────────┐
                    │  ZONE 2: Platform (GCP Dev / On-Prem Prod)│
                    │  ┌──────────┐  ┌──────┐  ┌───────────┐  │
                    │  │ NGINX    │  │ API  │  │ PostgreSQL│  │
                    │  │ WAF      │  │      │  │ + Redis   │  │
                    │  └────┬─────┘  └──────┘  └───────────┘  │
                    └───────┼──────────────────────────────────┘
                            │ HTTPS TLS 1.3
                    ┌───────▼──────────────────────────────────┐
                    │  ZONE 3: IT Network (Technician Devices)  │
                    │  iOS/Android phones, rugged iPads         │
                    │  Plant Wi-Fi, intranet-connected          │
                    └──────────────────────────────────────────┘
```

### 2.2 Data Flow Rules

| Direction | Protocol | Allowed | Notes |
|---|---|---|---|
| OT → Platform | S7 TCP/IP (port 102) | Read-only | PLC data only |
| OT → Platform | SMB → HTTPS | Read-only | PDF documents only |
| Platform → OT | Any | **NEVER** | Hard architectural rule |
| Technician → Platform | HTTPS TLS 1.3 | Authenticated | JWT required |
| Platform → eMaint | HTTPS | API calls only | WO write-back |
| Platform → Internet | HTTPS port 443 | Controlled | Claude API, web search |

---

## 3. Authentication & Authorization

### 3.1 Technician Authentication
- **Method:** Phone number entry → JWT issued
- **Token expiry:** 4 hours (per SOW requirement)
- **No passwords stored** — phone number is the identifier
- **Sign-on timestamped** on work order at token issuance
- **Sign-off timestamped** on explicit QR scan confirmation

### 3.2 Role-Based Access Control (RBAC)

| Role | Permissions |
|---|---|
| **Technician** | View assigned WOs, access asset documents, use AI chatbot, sign on/off |
| **Supervisor** | All Technician + view all WOs, review corrective actions, view 5 Whys reports, view downtime dashboard |
| **Admin** | All Supervisor + user management, system configuration, document admin portal, sync management |
| **Read-Only** | View dashboards and completed WO history only |

### 3.3 Multi-Factor Authentication
- **Required for:** Admin, Supervisor roles
- **Not required for:** Technician, Read-Only (speed-of-access requirement — sign-on target <15 seconds)

### 3.4 Edge Service Authentication
- Industrial PC → Platform API: **API key** in request header (`X-API-Key`)
- API key stored in Windows Credential Manager (not in plaintext config files)
- Separate keys for PLC poller and SMB sync services

### 3.5 JWT Configuration
```
Algorithm:  HS256
Expiry:     240 minutes (4 hours)
Claims:     user_id, role, asset_id (scoped to active WO)
Storage:    HTTP-only cookie (not localStorage)
Rotation:   On each sign-on; invalidated on sign-off
```

---

## 4. Transport Security

### 4.1 All External Communication
- **Protocol:** TLS 1.3 minimum
- **Cipher suites:** ECDHE + AES-256-GCM, ECDHE + CHACHA20 only
- TLS 1.0 and 1.1 explicitly disabled
- HTTP (port 80) redirects to HTTPS only; no plain HTTP content served

### 4.2 Industrial PC Tunnel (OT → Platform)
- **Protocol:** Mutual TLS (mTLS)
- Client certificate issued to Industrial PC only
- Certificate pinned — rejected if not exact match
- Outbound port 443 only from OT network
- Platform never initiates connection into OT network

### 4.3 Certificate Management
- **Dev (GCP):** Google-managed SSL via Cloud Load Balancer
- **Production (on-prem):** Let's Encrypt or internal CA certificate
- Certificate renewal automated (certbot or equivalent)
- Expiry monitoring with 30-day alert

---

## 5. Web Application Security

### 5.1 Web Application Firewall (WAF)

| Environment | WAF Solution |
|---|---|
| Development (GCP) | GCP Cloud Armor — OWASP Core Rule Set |
| Production (On-Prem) | NGINX + ModSecurity OWASP CRS v3.3 |

**Enabled rule sets:**
- SQLi protection (CRS 942xxx)
- XSS protection (CRS 941xxx)
- Remote Code Execution (CRS 932xxx)
- Local File Inclusion (CRS 930xxx)
- Anomaly scoring mode — block at threshold 5

### 5.2 OWASP Top 10 Controls

| Threat | Control |
|---|---|
| A01 Broken Access Control | RBAC enforced at API layer; JWT scoped to role |
| A02 Cryptographic Failures | TLS 1.3, AES-256, no sensitive data in logs |
| A03 Injection | Pydantic v2 input validation; SQLAlchemy ORM (parameterized queries only) |
| A04 Insecure Design | Read-only OT access; principle of least privilege throughout |
| A05 Security Misconfiguration | Hardened Docker images; no default credentials; secrets in Secret Manager |
| A06 Vulnerable Components | pip-audit + npm audit in CI/CD; weekly automated scans |
| A07 Auth Failures | JWT with short expiry; MFA for admin roles; rate limiting on auth endpoint |
| A08 Software Integrity | GitHub Actions with signed commits; Docker image digests pinned |
| A09 Logging Failures | Structured logging on all requests; audit log for document access |
| A10 SSRF | No user-controlled URLs; web search via allowlisted API only |

### 5.3 API Security
- All endpoints require valid JWT (except `/health`)
- Rate limiting: 100 req/min per token (auth endpoint: 10 req/min)
- Request size limit: 10MB (document uploads: 50MB)
- CORS: explicit allowlist only (no wildcard origins)
- Security headers enforced by NGINX:
  ```
  Strict-Transport-Security: max-age=31536000; includeSubDomains
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Content-Security-Policy: default-src 'self'
  Referrer-Policy: strict-origin-when-cross-origin
  ```

---

## 6. Secrets Management

### 6.1 Development (GCP)

| Secret | Storage |
|---|---|
| Database credentials | GCP Secret Manager |
| JWT signing key | GCP Secret Manager |
| Anthropic API key | GCP Secret Manager |
| eMaint API key | GCP Secret Manager |
| Edge service API keys | GCP Secret Manager |
| GCP service account key | GCP IAM Workload Identity |

### 6.2 Production (On-Premises)

| Secret | Storage |
|---|---|
| All application secrets | Restricted `.env` file |
| File permissions | `chmod 600 .env` — readable by service user only |
| Edge service API keys | Windows Credential Manager |
| No secrets in: | Git repository, Docker images, logs, environment variables visible to other users |

### 6.3 Secret Rotation Policy
- JWT signing key: rotate every 90 days
- Edge service API keys: rotate every 180 days
- Database passwords: rotate every 90 days
- Anthropic/eMaint API keys: rotate per vendor recommendation

---

## 7. OT/ICS Security

### 7.1 PLC Interface — Read-Only Guarantee
- python-snap7 `db_get()` is a read operation only — no write functions called
- No OPC-UA, no write-capable protocols in use
- PLC program not modified — existing integrated code untouched
- Poller connects, reads DB1, disconnects — no persistent connection maintained
- PLC performance impact: negligible (5-second poll, single DB read, <1ms)

### 7.2 Industrial PC Hardening Checklist
- [ ] Windows 11 Pro — fully patched, auto-updates enabled
- [ ] Local firewall: block all inbound; allow outbound port 443 only
- [ ] No remote desktop (RDP) exposed to OT network
- [ ] No browser, email client, or office software installed
- [ ] Only required services running: S7 Poller, SMB Sync, Windows Defender
- [ ] Windows Defender real-time protection enabled
- [ ] USB ports disabled in BIOS
- [ ] Auto-login disabled; dedicated service account (no admin rights)
- [ ] Drive encrypted (BitLocker)
- [ ] mTLS certificate stored in Windows Certificate Store

### 7.3 Network Segmentation Requirements
- Industrial PC is the **only** device with access to both OT network and outbound internet
- No direct route between OT VLAN and corporate/IT LAN
- OT VLAN firewall: permit outbound TCP/443 from Industrial PC IP only
- IT review required before any changes to OT firewall rules

---

## 8. Data Classification & Privacy

| Data Type | Classification | Storage | Retention |
|---|---|---|---|
| Work order content | Internal | eMaint + PostgreSQL | Per eMaint policy |
| Chatbot transcripts | Internal — Confidential | PostgreSQL | 7 years |
| 5 Whys reports | Internal — Confidential | eMaint + PostgreSQL | 7 years |
| Document access logs | Internal | PostgreSQL | 3 years |
| PLC fault events | Internal | PostgreSQL | 2 years |
| PDF documents | Internal | GCP Storage / Docker volume | Until superseded |
| Technician phone numbers | PII — Restricted | PostgreSQL (hashed) | Duration of employment |
| JWT tokens | Transient | HTTP-only cookie | 4-hour expiry |

**No plant IP, PLC ladder logic, or proprietary process data leaves the on-premises network in production.**

---

## 9. Logging & Audit Trail

### 9.1 What Is Logged
- Every API request (method, endpoint, user_id, response code, latency)
- Every document view/download (user, document, timestamp, WO context)
- Every chatbot session (full transcript, citations, token usage)
- Every authentication event (success, failure, sign-on, sign-off)
- Every eMaint write-back (WO ID, action, success/failure)
- Every PLC fault event received

### 9.2 What Is Never Logged
- JWT token values
- API keys
- Full request bodies on auth endpoints
- PDF document content

### 9.3 Log Retention
- Application logs: 90 days (GCP Cloud Logging / local file rotation)
- Audit logs (document access, auth events): 3 years (PostgreSQL)
- Security scan results: retained in GitHub Actions artifacts (90 days)

---

## 10. CI/CD Security Pipeline

Every commit to `master` triggers:

1. **Dependency scan** — `pip-audit` (Python), `npm audit` (Node)
2. **Secret scan** — Gitleaks (prevents accidental credential commits)
3. **SAST** — ruff + mypy (Python static analysis)
4. **OWASP ZAP API scan** — dynamic security test against running API
5. **Docker image build** — no root user in production image

**Deployment gate:** OWASP ZAP scan must pass before deploy workflow runs.

---

## 11. Incident Response

### 11.1 Security Incident Classification

| Severity | Definition | Response Time |
|---|---|---|
| P1 Critical | Unauthorized OT network access or PLC write attempt | Immediate — isolate Industrial PC |
| P2 High | Authentication bypass, data exfiltration, WAF bypass | 1 hour |
| P3 Medium | Brute force attempt, anomalous API usage | 4 hours |
| P4 Low | Failed auth attempts within normal range | Next business day |

### 11.2 Immediate Response — OT Security Event
1. Physically disconnect Industrial PC from OT network
2. Preserve logs before any remediation
3. Notify plant manager and IT/OT security team
4. Document timeline and scope
5. Root cause analysis before reconnection

### 11.3 Platform Compromise Response
1. Revoke all active JWT tokens (rotate JWT_SECRET_KEY)
2. Rotate all API keys (eMaint, Claude, edge services)
3. Take platform offline if data exfiltration suspected
4. Review audit logs for scope
5. Notify affected users

---

## 12. Pre-Production Security Requirements

Before go-live, the following must be completed:

- [ ] **Penetration test** by qualified third party (Week 22-23 per SOW)
- [ ] All Critical and High findings from pen test remediated
- [ ] OWASP ZAP scan passing in CI/CD pipeline
- [ ] Industrial PC hardening checklist completed and signed off
- [ ] IT/OT security team VPN/tunnel approval obtained
- [ ] mTLS certificates issued and installed
- [ ] Production `.env` file permissions verified (`chmod 600`)
- [ ] GCP Secret Manager access scoped to service account only
- [ ] Backup and restore procedure tested
- [ ] Incident response contacts documented and distributed

---

## 13. IT/OT Security Review Checklist

*For plant IT/security team sign-off:*

- [ ] Network diagram reviewed and approved
- [ ] OT firewall rule reviewed (outbound TCP/443 from Industrial PC IP only)
- [ ] Industrial PC hardening verified
- [ ] mTLS certificate authority and issuance process approved
- [ ] Data classification and retention policy accepted
- [ ] Incident response procedure reviewed
- [ ] No PLC write access confirmed (read-only architecture review complete)
- [ ] Change management process for future updates agreed

**Security Contact:** [Project Lead]  
**Review Date:** [Week 2 per SOW]  
**Next Review:** Post go-live + annually

---

*This document is a living artifact. Updates require Change Order approval per SOW v3.0.*
