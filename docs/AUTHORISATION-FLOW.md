# 🔄 Authorisation Flow — Deep Dive

A detailed breakdown of every step in the Zero Trust authorisation
flow, including the JWT claims and validation logic involved.

---

## Full Sequence Diagram

```
┌──────────┐          ┌───────────┐          ┌────────────┐         ┌─────────────┐
│  Browser │          │   Nginx   │          │   Flask    │         │    Auth0    │
└────┬─────┘          └─────┬─────┘          └─────┬──────┘         └──────┬──────┘
     │   GET /dashboard      │                       │                       │
     │──────────────────────>│                       │                       │
     │                       │  proxy_pass            │                       │
     │                       │──────────────────────>│                       │
     │                       │                       │  session check         │
     │                       │                       │  -> no session found   │
     │                       │                       │                       │
     │              302 redirect to /login            │                       │
     │<───────────────────────────────────────────────│                       │
     │                                                 │                       │
     │   GET /authorize?client_id=...&scope=openid     │                       │
     │─────────────────────────────────────────────────────────────────────>│
     │                                                 │                       │
     │                  Login page rendered             │                       │
     │<─────────────────────────────────────────────────────────────────────│
     │                                                 │                       │
     │   POST credentials                              │                       │
     │─────────────────────────────────────────────────────────────────────>│
     │                                                 │     Post-Login Action │
     │                                                 │     fires:             │
     │                                                 │     1. Get Mgmt token  │
     │                                                 │     2. Fetch roles     │
     │                                                 │     3. Inject claim    │
     │                                                 │                       │
     │   302 redirect to /callback?code=AUTH_CODE       │                       │
     │<─────────────────────────────────────────────────────────────────────│
     │                       │                       │                       │
     │   GET /callback?code=...                        │                       │
     │──────────────────────>│──────────────────────>│                       │
     │                       │                       │  POST /oauth/token     │
     │                       │                       │  (exchange code)       │
     │                       │                       │─────────────────────>│
     │                       │                       │  { id_token,           │
     │                       │                       │    access_token }      │
     │                       │                       │<─────────────────────│
     │                       │                       │                       │
     │                       │                       │  decode JWT            │
     │                       │                       │  store in session      │
     │                       │                       │                       │
     │              302 redirect to /dashboard         │                       │
     │<───────────────────────────────────────────────│                       │
     │                                                 │                       │
     │   GET /dashboard (with session cookie)          │                       │
     │──────────────────────>│──────────────────────>│                       │
     │                       │                       │  @require_auth_and_role│
     │                       │                       │  -> session exists ✓   │
     │                       │                       │  -> read roles claim   │
     │                       │                       │  -> check == required  │
     │                       │                       │  -> log decision       │
     │                       │                       │                       │
     │            200 dashboard rendered                │                       │
     │<───────────────────────────────────────────────│                       │
```

---

## The JWT — What's Actually Inside

After login, the ID Token (decoded) looks like this:

```json
{
  "sub": "auth0|64abc123def456",
  "name": "Test User",
  "email": "testuser@example.com",
  "email_verified": true,
  "iss": "https://dev-xxxx.us.auth0.com/",
  "aud": "your_client_id",
  "iat": 1718625600,
  "exp": 1718629200,
  "https://zero-trust-lab/roles": ["aws-app-users"]
}
```

| Claim | Meaning | Validated By |
|-------|---------|---------------|
| `sub` | Permanent unique user identifier | Used as the primary key for the user — never the email |
| `iss` | Which Auth0 tenant issued this token | Authlib verifies this matches the configured domain |
| `aud` | Which application this token is for | Authlib verifies this matches the app's Client ID |
| `iat` / `exp` | Issued-at and expiry timestamps | Authlib rejects tokens where `exp` has passed |
| `https://zero-trust-lab/roles` | Custom claim — role-based access data | Read directly by the Flask decorator for authorisation |

**Why a namespaced claim name?** OIDC reserves short claim names
(`name`, `email`, `roles` without a prefix) for standard use. Custom
claims must use a fully-qualified URI namespace to avoid collisions
with current or future standard claims — `https://zero-trust-lab/roles`
rather than just `roles`.

---

## The Authorisation Decorator — Line by Line

```python
def require_auth_and_role(f):
    @wraps(f)
    def decorated(*args, **kwargs):

        # CHECK 1 — Authentication
        if not session.get("userinfo"):
            zt_log("ACCESS_DENIED_NO_SESSION", ...)
            return redirect(url_for("login"))
```

This is the **"verify identity explicitly"** check. No session data
in Flask's signed session cookie means the user has not completed
the OIDC flow. There is no fallback, no implicit trust — straight to
the login redirect, and the denial is logged before the redirect
happens.

```python
        user_roles = session["userinfo"].get(ROLES_CLAIM, [])

        # CHECK 2 — Authorisation (Least Privilege)
        if ALLOWED_ROLE not in user_roles:
            zt_log("ACCESS_DENIED_INSUFFICIENT_ROLE", ...)
            return render_template_string(ACCESS_DENIED_TEMPLATE, ...), 403
```

This is the **Least Privilege** check. Authentication alone (a valid
login) is treated as necessary but not sufficient. The specific role
required for this resource must be present in the token's roles
claim. If `user_roles` is empty or doesn't contain the required role,
access is explicitly denied with an HTTP 403 — not a silent failure,
not a generic error page, an explicit, logged denial.

```python
        zt_log("ACCESS_GRANTED", user_email=user_email)
        return f(*args, **kwargs)
```

Only after both checks pass does the original route function
execute. The grant decision is logged with equal priority to the
denial decisions — under Zero Trust, successful access is just as
important to audit as failed access, because it proves the control
was actually exercised and not bypassed.

---

## Why Role Data Comes From the Management API, Not the Client

A critical security design decision in this project: role
information is fetched **server-side**, by the Auth0 Action calling
the Management API — never trusted from anything the client
(browser) could influence.

If role claims were instead set based on data the browser sent
(a hidden form field, a query parameter, a client-side JavaScript
variable), a user could trivially forge `role=admin` and bypass
authorisation entirely. By having the Post-Login Action — which runs
entirely on Auth0's server infrastructure — independently query the
Management API for the authoritative role assignment, there is no
client-controlled input anywhere in the authorisation decision chain.

This is the same principle behind why Okta Workflows and Okta Groups
work the way they do: **authorisation data must originate from a
trusted, server-side source of truth**, never from client-supplied
claims that weren't independently verified.
