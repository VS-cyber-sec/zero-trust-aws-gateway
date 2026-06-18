# 🐛 Debugging Journal — Zero Trust Gateway

Real issues encountered during development, root causes, and fixes.

---

## Issue 1 — Role assigned in Auth0, but JWT shows `Roles: []`

### Symptom

```json
{
  "event": "LOGIN_SUCCESS",
  "user": "testuser@example.com",
  "extra": "Roles: []"
}
```

The user has the role visibly assigned under **Users → Roles tab** in
the Auth0 Dashboard, yet the application's `/dashboard` route returns
403 Access Denied, and the logged JWT shows an empty roles array.

### Root Cause

The Post-Login Action responsible for injecting roles into the token
was misconfigured in one of two ways:

1. **Wrong module dependency** — using the `auth0` npm SDK with
   incorrect casing, an unpinned version, or relying on
   `event.authorization.roles` (which requires RBAC to be explicitly
   enabled on a custom API — not the default state in a fresh tenant).

2. **Silent failure in the Management API call** — the Action's
   `try/catch` caught an error (wrong credentials, missing
   permissions) but the catch block did not surface it clearly,
   making the empty roles array look like "no roles assigned" rather
   than "the lookup failed."

### Fix

Replaced the dependency on the `auth0` SDK and `event.authorization`
entirely. Used a direct `axios` HTTP call instead:

```javascript
const axios = require("axios");

// 1. Get Management API token (client_credentials grant)
const tokenResponse = await axios.post(
  `https://${event.secrets.DOMAIN}/oauth/token`,
  {
    client_id:     event.secrets.CLIENT_ID,
    client_secret: event.secrets.CLIENT_SECRET,
    audience:      `https://${event.secrets.DOMAIN}/api/v2/`,
    grant_type:    "client_credentials",
  }
);

// 2. Explicitly fetch the user's roles
const rolesResponse = await axios.get(
  `https://${event.secrets.DOMAIN}/api/v2/users/${event.user.user_id}/roles`,
  { headers: { Authorization: `Bearer ${tokenResponse.data.access_token}` } }
);

// 3. Inject into both tokens
api.idToken.setCustomClaim("https://zero-trust-lab/roles",
  rolesResponse.data.map(r => r.name));
```

### Diagnostic Method Used

Isolated the problem layer by layer instead of guessing:

1. Confirmed the role assignment existed in Auth0's Users UI (ruled
   out a data problem)
2. Checked `Actions → Flows → Login` to confirm the Action was
   actually attached to the flow (ruled out a wiring problem)
3. Tested the Action in isolation using Auth0's built-in test panel
   with a **real** user ID copied from the dashboard — not a
   synthetic placeholder — to rule out a 404 masking the real error
4. Added explicit `console.log` statements after each async step to
   pinpoint exactly which API call was failing
5. Only after confirming the token request succeeded and the roles
   request returned data did I trust the claim injection step

### Lesson

When a security control "silently" fails (returns empty/denied
instead of throwing a visible error), the instinct should be to
**add logging at every step**, not to assume the data source is at
fault. Auth0 Actions execute server-side and their console output is
the only window into what actually happened — verbose logging during
development is not optional, it is the primary debugging tool.

---

## Issue 2 — npm module added but Action still fails

### Symptom

Module appeared correctly in the Modules panel, but `require()`
still failed at runtime.

### Root Cause

Module name had incorrect casing (`Auth0` instead of `auth0`), or the
version field was left blank / set to `latest`, which Auth0 Actions
does not resolve reliably.

### Fix

Module names and versions must be specified exactly:
```
Name:    axios
Version: 0.27.2
```

Always pin an exact version. Delete and re-add the module rather
than editing an existing misconfigured entry — partial edits in the
Modules panel have been unreliable.

### Lesson

Treat the Modules panel as a strict dependency manifest, not a
suggestion. Exact casing and pinned versions avoid an entire class
of "works in test, fails in production" bugs.

---

## Issue 3 — 404 on Management API role lookup during testing

### Symptom

```
Failed to fetch/set roles: 404
{ message: "The user does not exist." }
```

### Root Cause

The Action's built-in test panel was run with a synthetic user ID
(`auth0|test123`) that does not exist in the tenant's user directory.
The Management API performs a real lookup — fake IDs return 404
regardless of how correct the rest of the Action code is.

### Fix

Always copy a **real** user ID from Auth0 Dashboard → Users → click
a user → copy the `user_id` field shown on that page, and use it in
the test payload.

### Lesson

In production, the Post-Login Action only ever fires for users who
have just successfully authenticated — they always exist. The 404 is
exclusively a test-mode artefact and should not be mistaken for a
production-affecting bug.
