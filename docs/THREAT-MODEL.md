# 🎯 Threat Model — Zero Trust Access Gateway

An honest assessment of what this architecture protects against,
and where its current limitations are. Understanding the boundaries
of a security control is as important as understanding the control
itself.

---

## What This Architecture Protects Against

### 1. Unauthenticated access to protected resources

**Threat:** An attacker (or an unauthenticated user) attempts to
access `/dashboard` or `/audit-log` directly, hoping the application
trusts requests based on network location or lack of any other
control.

**Mitigation:** Every protected route is wrapped in the
`require_auth_and_role` decorator, which checks for a valid session
on every single request — not just once at the network perimeter.
There is no "trusted zone" inside the application; every request is
independently verified.

---

### 2. Privilege escalation via forged role claims

**Threat:** A malicious or compromised client attempts to manipulate
their own role to gain access to a resource they should not have
(e.g. tampering with a cookie or local storage value to claim
`admin`).

**Mitigation:** Role data is fetched server-side, directly from the
Auth0 Management API, by the Post-Login Action — entirely outside
the browser's control. The role claim embedded in the signed JWT is
cryptographically protected (RS256 signature); any tampering with
the token invalidates the signature and Authlib rejects it.

---

### 3. Stale or expired token reuse

**Threat:** An attacker captures a valid token and attempts to reuse
it after it should have expired, hoping the application doesn't
check expiry.

**Mitigation:** Authlib validates the `exp` claim against current
time on every token exchange. Tokens are short-lived (1 hour by
default in Auth0). There is no indefinite trust window.

---

### 4. Silent or invisible access decisions

**Threat:** An attacker probes the application repeatedly, relying
on the absence of monitoring to avoid detection.

**Mitigation:** Every single request to a protected route — whether
granted or denied — produces a structured JSON log entry containing
timestamp, user, source IP, path, and method. The `/audit-log`
endpoint surfaces this data for review. Nothing happens unobserved.

---

## What This Architecture Does NOT Yet Protect Against

Being explicit about gaps is a core part of mature security
engineering — overstating a control's coverage is itself a risk.

### 1. Device posture / endpoint compliance

**Gap:** The gateway currently makes no distinction between a
request from a fully patched, encrypted, managed laptop and a
request from an unknown, potentially compromised device. Identity
and role are verified; the device itself is not.

**Why this matters:** A stolen but valid session token, used from
an unmanaged device, would currently be indistinguishable from
legitimate use.

**Roadmap:** See Roadmap item — device posture simulation via a
custom header check, with the eventual goal of integrating real MDM
attestation data (the same pattern as Okta Device Assurance).

---

### 2. Network-based adaptive policies

**Gap:** There is no IP reputation checking, no geo-velocity
detection (e.g. flagging a login from Pune followed five minutes
later by a login from a different country), and no distinction
between a request from a known corporate network versus an unknown
network.

**Why this matters:** Okta's adaptive authentication uses exactly
these signals to step up MFA requirements or block access outright.
This gateway currently treats all network origins identically once
a valid session exists.

**Roadmap:** See Roadmap item — adaptive risk scoring based on IP
history per user.

---

### 3. Token replay within the validity window

**Gap:** If a valid, non-expired token were intercepted (e.g. via a
network-level attack, despite this being mitigated by using HTTPS in
production — this lab currently runs HTTP for simplicity), it could
be replayed by an attacker until expiry.

**Why this matters:** Short token lifetimes reduce — but do not
eliminate — this risk. Production systems typically pair this with
HTTPS everywhere, token binding, or mTLS for additional defence.

**Roadmap:** See Roadmap item — HTTPS via Let's Encrypt is the
direct mitigation for the network interception vector specifically.

---

### 4. Compromised Auth0 tenant credentials

**Gap:** This architecture's entire trust model rests on the
integrity of the Auth0 tenant itself. If an attacker gained
administrative access to the Auth0 dashboard, they could modify the
Post-Login Action, alter role assignments, or extract the
Management API credentials directly.

**Why this matters:** No single-IdP architecture is immune to a
fully compromised IdP. This is precisely why enterprise IAM
practices mandate strong admin account protection (hardware MFA,
PAM tooling) for the identity platform itself — the IdP is the
highest-value target in the entire system.

**Mitigation in production (not yet implemented in this lab):**
hardware-key MFA on all Auth0 admin accounts, IP allowlisting for
the Auth0 dashboard, and regular access reviews of who holds
administrative privileges on the tenant.

---

## Summary Table

| Threat | Status | Mitigation |
|--------|--------|------------|
| Unauthenticated access | ✅ Mitigated | Session check on every request |
| Forged role claims | ✅ Mitigated | Server-side role fetch + signed JWT |
| Expired token reuse | ✅ Mitigated | Authlib expiry validation |
| Invisible access decisions | ✅ Mitigated | Structured audit logging |
| Device posture | ⚠️ Not yet implemented | Roadmap: header-based simulation |
| Adaptive network risk | ⚠️ Not yet implemented | Roadmap: IP history scoring |
| Token replay in-window | ⚠️ Partially mitigated | Roadmap: HTTPS via Let's Encrypt |
| Compromised IdP admin | ⚠️ Out of scope for this lab | Documented as an architectural boundary |
