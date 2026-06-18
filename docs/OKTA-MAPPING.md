# 🗺️ Okta Equivalence Guide — Zero Trust Gateway

Auth0 is owned by Okta (acquired 2021). This document maps every
component built in this lab to its Okta equivalent for a production
enterprise deployment.

---

## Component Mapping

| This Project (Auth0) | Production Equivalent (Okta) | Notes |
|------------------------|----------------------------------|-------|
| Auth0 Regular Web App | Okta Application (OIDC, Web) | Same OIDC Authorization Code flow |
| Auth0 Roles | Okta Groups | Both are the unit of access-grouping for RBAC |
| Post-Login Action (custom claim injection) | Okta custom Authorization Server claim | Both add data to the issued token at login time |
| Auth0 Management API | Okta API (`/api/v1/users`, `/api/v1/groups`) | Same purpose — programmatic directory access |
| Machine-to-Machine app | Okta API Service App / API token | Same machine-to-machine authentication pattern |
| Flask `@require_auth_and_role` decorator | API Gateway Lambda Authorizer / Okta-protected resource server | Both enforce per-request authorisation |
| Structured JSON access log | Okta System Log | Both provide an immutable audit trail of access decisions |
| Nginx reverse proxy | AWS ALB + Okta-aware authentication | Both sit in front of the application as the entry point |

---

## Conceptual Equivalence — Adaptive Access

This lab's `aws-app-users` role check is a simplified version of
what Okta's full sign-on policy engine evaluates. In a Cohesity-style
production Okta environment, the same decision point would also
incorporate:

```
Okta Sign-On Policy evaluates (in addition to role membership):

  ├── Network Zone        → is the request from a trusted IP range?
  ├── Device Assurance    → is the device managed and compliant?
  ├── ThreatInsight        → is this IP associated with known attacks?
  ├── Behavioural Detection → impossible travel, unusual login time
  └── Group Membership     → equivalent to the role check in this lab
```

This project deliberately implements only the group/role-membership
layer to keep the lab achievable on free-tier infrastructure, while
documenting (see `THREAT-MODEL.md`) exactly which additional layers
a production Okta deployment would add.

---

## Migrating This Project to Okta — What Would Change

| Step | Auth0 (current) | Okta (migration) |
|------|--------------------|----------------------|
| 1. Create app | Regular Web Application | OIDC Web Application in Okta Admin Console |
| 2. Define access groups | Auth0 Role: `aws-app-users` | Okta Group: `aws-app-users` |
| 3. Inject claim | Post-Login Action with Management API call | Okta custom Authorization Server → Claims → groups claim (built-in, no code needed) |
| 4. Application code | Flask + Authlib (unchanged) | Flask + Authlib (unchanged — OIDC is a standard) |
| 5. Audit log | Custom JSON file logging | Okta System Log (built-in, queryable via API) |

**Key insight:** the Flask application code itself requires **zero
changes** to migrate from Auth0 to Okta — both are OIDC-compliant
identity providers. Only the IdP-side configuration (where the
`server_metadata_url` points, and how the roles/groups claim gets
into the token) would change. This is the practical proof that OIDC
skills are portable across IdP vendors.

---

## Interview Talking Point

> "I built this Zero Trust gateway using Auth0 because it's free for
> students and I don't have access to an enterprise Okta tenant yet.
> Architecturally, it is identical to what I'd build with Okta — same
> OIDC flow, same JWT validation, same role-based authorisation
> pattern. The only difference is where the role/group claim gets
> added to the token: I had to write a Post-Login Action to call the
> Management API explicitly, whereas Okta's Authorization Server has
> a built-in groups claim you can enable with a checkbox. I'm
> confident this would take me under a day to port to a real Okta
> tenant because the application-layer code — Flask, Authlib, the
> authorisation decorator — needs no changes at all."
