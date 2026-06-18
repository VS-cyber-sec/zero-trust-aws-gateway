# 🛡️ Zero Trust Access Gateway — AWS + Auth0 OIDC

### Identity-Aware Application Access on AWS EC2 with Role-Based Authorisation

[![AWS](https://img.shields.io/badge/AWS-EC2-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)](https://aws.amazon.com)
[![Auth0](https://img.shields.io/badge/Auth0-OIDC-EB5424?style=for-the-badge&logo=auth0&logoColor=white)](https://auth0.com)
[![Okta](https://img.shields.io/badge/Okta-Platform-007DC1?style=for-the-badge&logo=okta&logoColor=white)](https://okta.com)
[![Python](https://img.shields.io/badge/Python-Flask-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://flask.palletsprojects.com)
[![Nginx](https://img.shields.io/badge/Nginx-Reverse_Proxy-009639?style=for-the-badge&logo=nginx&logoColor=white)](https://nginx.org)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Zero Trust Principles Implemented](#-zero-trust-principles-implemented)
- [Architecture](#-architecture)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Setup Guide](#-setup-guide)
- [Authorisation Flow](#-authorisation-flow)
- [Testing Scenarios](#-testing-scenarios)
- [Audit Logging](#-audit-logging)
- [Debugging Journal](#-debugging-journal)
- [Threat Model](#-threat-model)
- [JD Alignment](#-jd-alignment)
- [Roadmap](#-roadmap)

---

## 🎯 Overview

This project implements a **Zero Trust access gateway** on AWS EC2, using
**Auth0 as the OIDC Identity Provider** to protect a Flask application
behind Nginx. Every request is authenticated, authorised by role, and
logged — demonstrating the core Zero Trust mandate:

> **"Never trust, always verify — regardless of network location."**

Unlike traditional perimeter security (VPN + firewall = trusted interior),
this gateway re-verifies identity and authorisation **on every single
request**, with zero implicit trust granted by network position alone.

> **Note:** Auth0 is built on the Okta platform (Okta acquired Auth0 in
> 2021). The OIDC concepts, token validation, and RBAC patterns
> demonstrated here transfer directly to Okta + AWS environments.

---

## 🔐 Zero Trust Principles Implemented

| # | Principle | Implementation |
|---|-----------|-----------------|
| 1 | **Verify identity explicitly** | Every protected route checks for a valid OIDC session — no session, no access, regardless of source IP |
| 2 | **Least Privilege access** | Role-based authorisation (`aws-app-users`) — valid login alone is insufficient; the correct role is mandatory |
| 3 | **Assume breach** | Every request (granted or denied) is logged with timestamp, user, IP, path, and method to a structured audit log |
| 4 | **Short-lived credentials** | Auth0-issued JWTs expire after 1 hour; no permanent trust tokens |
| 5 | **Continuous re-verification** | Session expiry forces re-authentication; no infinite trust window |
| 6 | **Deny by default** | Unknown roles and missing sessions return explicit denial (403/redirect), never silent pass-through |

---

## 🏗️ Architecture

```
                              ┌─────────────────────────────┐
                              │         Auth0 (IdP)         │
                              │   ───────────────────────   │
                              │   • OIDC Authorization       │
                              │   • Login + credential check │
                              │   • Post-Login Action:        │
                              │     fetch roles via Mgmt API  │
                              │   • Issues signed JWT          │
                              │     (ID Token + Access Token) │
                              └───────────┬─────────────────┘
                                          │
                          ③ Auth code  ④ Token exchange
                                          │
┌─────────────────────────────────────────┼─────────────────────────┐
│                    AWS EC2 (t2.micro — Free Tier)                  │
│                                          │                          │
│  ┌────────────────────────────────────┐ │                          │
│  │     Nginx — Reverse Proxy (:80)     │ │                          │
│  │  ────────────────────────────────   │ │                          │
│  │  • Logs every inbound request       │ │                          │
│  │  • Forwards to Flask on :5000       │ │                          │
│  └─────────────────┬────────────────────┘ │                          │
│                    │ proxy_pass            │                          │
│                    ▼                       │                          │
│  ┌────────────────────────────────────┐   │                          │
│  │   Flask App — Zero Trust Gateway    │◄──┘                          │
│  │  ────────────────────────────────   │                              │
│  │  ① No session → redirect to Auth0   │                              │
│  │  ⑤ Validate JWT signature + expiry  │                              │
│  │  ⑥ Check role claim == required     │                              │
│  │  ⑦ Grant / Deny + log every event   │                              │
│  │                                      │                              │
│  │  @require_auth_and_role decorator   │                              │
│  │  enforces checks on every route     │                              │
│  └─────────────────┬────────────────────┘                              │
│                    │                                                  │
│                    ▼                                                  │
│         /home/ec2-user/.../access.log                                  │
│         (structured JSON audit trail)                                  │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 🛠️ Tech Stack

| Layer | Technology | Role | Production Equivalent |
|-------|-----------|------|------------------------|
| Identity Provider | Auth0 (Free Tier) | OIDC authentication | Okta Workforce Identity Cloud |
| Token Enrichment | Auth0 Actions (Post-Login) | Inject role claims into JWT | Okta custom authorization server claims |
| Authorisation Logic | Python Flask decorator | Per-request RBAC enforcement | API Gateway + Lambda authorizer |
| Reverse Proxy | Nginx | Request routing + access logs | AWS ALB + WAF |
| Compute | AWS EC2 (t2.micro) | Application hosting | AWS ECS / EKS |
| Audit Trail | Structured JSON file logging | Tamper-evident event record | AWS CloudWatch / SIEM |
| Token Format | JWT (RS256 signed) | Identity + role assertion | Identical in Okta |

---

## 📁 Project Structure

```
zero-trust-aws-gateway/
│
├── README.md                          ← You are here
├── LICENSE
├── .env.example
├── .gitignore
│
├── src/
│   ├── app/
│   │   └── app.py                     ← Flask Zero Trust gateway
│   ├── nginx/
│   │   └── zero-trust.conf            ← Reverse proxy config
│   └── actions/
│       └── add-roles-to-token.js      ← Auth0 Post-Login Action
│
├── scripts/
│   ├── setup-ec2.sh                   ← One-shot EC2 bootstrap script
│   └── test-action-payload.json       ← Auth0 Action test payload
│
├── docs/
│   ├── SETUP.md                       ← Full setup walkthrough
│   ├── AUTHORISATION-FLOW.md          ← Token + RBAC deep dive
│   ├── DEBUGGING.md                   ← Real errors + fixes
│   ├── THREAT-MODEL.md                ← What this protects against
│   └── OKTA-MAPPING.md                ← Auth0 → Okta equivalence
│
└── .github/
    └── ISSUE_TEMPLATE/
        └── bug-report.md
```

---

## ⚙️ Setup Guide

### Prerequisites

```
✓ AWS Free Tier account (console.aws.amazon.com)
✓ Auth0 Free account (auth0.com)
✓ SSH client (PowerShell / Terminal)
```

### Step 1 — Launch EC2 instance

```
Instance type:     t2.micro (Free Tier eligible)
AMI:                Amazon Linux 2023
Security group:    SSH (22, My IP) · HTTP (80, Anywhere) · Custom TCP (5000, Anywhere)
Key pair:          Create new → download .pem
```

### Step 2 — Connect and bootstrap

```bash
ssh -i your-key.pem ec2-user@YOUR_EC2_IP

sudo dnf update -y
sudo dnf install -y python3 python3-pip nginx git screen
pip3 install flask python-dotenv authlib requests
```

### Step 3 — Configure Auth0

1. Create **Regular Web Application**: `Zero Trust AWS Lab`
2. Set Allowed Callback URL: `http://YOUR_EC2_IP/callback`
3. Create Role: `aws-app-users`
4. Assign role to your test user
5. Create **Machine-to-Machine app** authorized for Management API with `read:users`, `read:roles`

### Step 4 — Deploy the Post-Login Action

Auth0 Dashboard → **Actions → Library → Create Action**

```
Name:     Add Roles to Token
Trigger:  Login / Post Login
Runtime:  Node 22
```

Add module: `axios` v`0.27.2`
Add secrets: `DOMAIN`, `CLIENT_ID`, `CLIENT_SECRET`

Paste code from `src/actions/add-roles-to-token.js` → **Deploy**

Attach to **Actions → Flows → Login** (drag between Start/Complete) → **Apply**

### Step 5 — Deploy the application

```bash
mkdir ~/zero-trust-app && cd ~/zero-trust-app
nano .env          # paste your Auth0 credentials
nano app.py         # paste src/app/app.py contents
```

### Step 6 — Configure Nginx

```bash
sudo nano /etc/nginx/conf.d/zero-trust.conf  # paste src/nginx/zero-trust.conf
sudo nginx -t
sudo systemctl start nginx && sudo systemctl enable nginx
```

### Step 7 — Run persistently

```bash
screen -S flask-app
cd ~/zero-trust-app && python3 app.py
# Detach: Ctrl+A then D
```

Full walkthrough with explanations: [`docs/SETUP.md`](docs/SETUP.md)

---

## 🔄 Authorisation Flow

```
1. User → GET /dashboard
2. Flask checks session → no session found
3. Flask redirects → Auth0 /authorize endpoint
4. Auth0 → login page → credentials verified
5. Auth0 Action fires (Post-Login):
     → calls Management API
     → fetches user's roles
     → injects roles into ID Token + Access Token custom claim
6. Auth0 redirects → /callback with authorization code
7. Flask exchanges code for tokens (ID Token + Access Token)
8. Flask decodes JWT → reads "https://zero-trust-lab/roles" claim
9. @require_auth_and_role decorator checks:
     a) Is there a valid session?           → Authentication
     b) Does role list contain "aws-app-users"? → Authorisation
10. PASS  → render dashboard, log ACCESS_GRANTED
    FAIL  → render 403 page, log ACCESS_DENIED_INSUFFICIENT_ROLE
```

Full breakdown of JWT claims and validation logic: [`docs/AUTHORISATION-FLOW.md`](docs/AUTHORISATION-FLOW.md)

---

## 🧪 Testing Scenarios

| # | Scenario | Expected Result | Zero Trust Principle Demonstrated |
|---|----------|------------------|-------------------------------------|
| 1 | Visit `/dashboard` with no session | Redirect to Auth0 login | Verify identity explicitly |
| 2 | Login with role-assigned user | Dashboard renders, JWT claims visible | Successful authentication + authorisation |
| 3 | Login with user lacking the role | 403 Access Denied page | Least Privilege enforcement |
| 4 | Visit `/audit-log` while authenticated | JSON log of last 20 access events | Continuous monitoring / assume breach |
| 5 | Wait past token expiry, retry | Forced re-authentication | Short-lived credentials |
| 6 | Inspect JWT at `/dashboard` | `sub`, `iss`, `aud`, custom `roles` claim all visible | Token-based identity assertion |

---

## 📊 Audit Logging

Every request — granted or denied — produces a structured JSON log entry:

```json
{
  "timestamp": "2026-06-17T13:00:29.060947Z",
  "event": "ACCESS_DENIED_INSUFFICIENT_ROLE",
  "user": "chavanvaishu1484@gmail.com",
  "ip": "127.0.0.1",
  "path": "/dashboard",
  "method": "GET",
  "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)...",
  "extra": "Required: aws-app-users | Has: []"
}
```

**Why this matters for compliance:**

| Framework | Requirement | How this satisfies it |
|-----------|-------------|------------------------|
| SOC 2 CC6 | Logical access control evidence | Every grant/deny decision logged with full context |
| ISO 27001 A.9 | Access control monitoring | Immutable timestamped record of all access attempts |
| Zero Trust (NIST 800-207) | Continuous monitoring | Every request — not just logins — generates a log entry |

Query the live audit trail at runtime: `GET /audit-log` (authenticated, role-protected)

---

## 🐞 Debugging Journal

Real issues hit during development — documented for transparency and learning.

### Issue: Role assigned in Auth0 but JWT shows `Roles: []`

```json
"extra": "Roles: []"
```

**Root cause:** The Post-Login Action's npm module (`auth0` SDK) was
misconfigured — wrong package name casing / version not pinned —
so `event.authorization.roles` never populated, and the Management
API call silently failed before reaching the token claim assignment.

**Fix:** Replaced the `auth0` SDK dependency with a direct `axios`
HTTP call to the Management API — `client_credentials` grant → fetch
token → `GET /api/v2/users/{id}/roles` → inject into both ID and
Access Token via `api.idToken.setCustomClaim()`.

**Verification method:** Tested the Action in isolation using Auth0's
built-in test panel with a **real** user ID (not a synthetic one) before
re-testing against the live application — isolating Action-layer bugs
from application-layer bugs.

Full debugging log with all errors and resolutions: [`docs/DEBUGGING.md`](docs/DEBUGGING.md)

---

## 🎯 Threat Model

What this architecture protects against, and its current limitations:

**Protects against:**
- Unauthenticated access to protected resources
- Privilege escalation via role spoofing (roles fetched server-side via Management API, never trusted from client)
- Stale/expired token reuse (expiry validated by Authlib on every callback)
- Silent access — every decision (grant or deny) is logged

**Does NOT yet protect against (roadmap items):**
- Device posture / endpoint compliance checks
- Network-based adaptive policies (IP reputation, geo-velocity)
- Token replay within the validity window
- Compromised Auth0 tenant credentials (defence-in-depth gap)

Full threat model: [`docs/THREAT-MODEL.md`](docs/THREAT-MODEL.md)

---

## 🗺️ JD Alignment

| Cohesity JD Requirement | Demonstrated By |
|---------------------------|-------------------|
| Zero Trust identity principles | Full architecture built around explicit verification + Least Privilege |
| OIDC / OAuth 2.0 | Authorization Code flow via Authlib, JWT validation |
| Adaptive and risk-based access policies | Role-based authorisation decorator, extensible to device/network signals |
| Audit and compliance support | Structured JSON audit log, SOC 2 / ISO 27001 mapping |
| AI tool usage | Claude AI used throughout design, debugging, and documentation |
| Device Posture (future) | Architected for extension — see Roadmap |

---

## 🔮 Roadmap

- [ ] **Device posture simulation** — custom header check simulating MDM compliance status
- [ ] **Adaptive risk scoring** — flag logins from new IPs, require step-up verification
- [ ] **CloudWatch integration** — ship `access.log` to CloudWatch Logs for centralised SIEM-style querying
- [ ] **Step-up authentication** — re-verify with stronger factor before sensitive routes
- [ ] **Okta migration** — replicate this gateway using Okta as IdP when tenant access is available
- [ ] **HTTPS via Let's Encrypt** — currently HTTP-only for lab simplicity

---

## 📄 License

MIT License — see [LICENSE](LICENSE)

---

## 👤 Author

**Vaishnavi Chavan**
Final-year Computer Engineering student · Minor in Cybersecurity
Aspiring IAM Engineer — Okta & Microsoft Entra

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0077B5?style=flat-square&logo=linkedin)](https://linkedin.com/in/YOUR-PROFILE)
[![GitHub](https://img.shields.io/badge/GitHub-Follow-181717?style=flat-square&logo=github)](https://github.com/VS-cyber-sec)

---

<div align="center">

**Built as hands-on preparation for an IAM Engineer interview — demonstrating Zero Trust architecture on real cloud infrastructure**

*Auth0 is owned by Okta. Concepts and patterns shown here transfer directly to Okta + AWS environments.*

</div>
