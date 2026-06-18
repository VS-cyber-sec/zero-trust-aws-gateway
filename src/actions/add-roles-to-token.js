/**
 * ============================================================
 * Add Roles to Token — Auth0 Post-Login Action
 * ============================================================
 *
 * Trigger:  Login / Post Login
 * Runtime:  Node.js 22
 * Module:   axios 0.27.2 (add via Modules panel)
 *
 * What this does:
 *   1. Fires after every successful login
 *   2. Gets a Management API token (client_credentials grant)
 *   3. Fetches the logged-in user's assigned roles
 *   4. Injects role names into a custom claim on BOTH the
 *      ID Token and Access Token
 *
 * Why this is needed:
 *   By default, Auth0 does not include role assignments inside
 *   the JWT. Applications that need to make authorisation
 *   decisions based on role must explicitly add this claim.
 *
 * Required Secrets (add via 🔑 Secrets panel):
 *   DOMAIN          — dev-xxxx.us.auth0.com (no https://, no slash)
 *   CLIENT_ID        — Machine-to-Machine app Client ID
 *   CLIENT_SECRET    — Machine-to-Machine app Client Secret
 *
 * M2M app must be authorized for Auth0 Management API with:
 *   ☑ read:users
 *   ☑ read:roles
 *
 * Production equivalent: Okta custom Authorization Server claim
 * ============================================================
 */

const axios = require("axios");

exports.onExecutePostLogin = async (event, api) => {
  const namespace = "https://zero-trust-lab/";

  console.log("Action triggered for user:", event.user.email);
  console.log("User ID:", event.user.user_id);

  try {
    // ── Step 1: Get Management API token ────────────────────────
    const tokenResponse = await axios.post(
      `https://${event.secrets.DOMAIN}/oauth/token`,
      {
        client_id:     event.secrets.CLIENT_ID,
        client_secret: event.secrets.CLIENT_SECRET,
        audience:      `https://${event.secrets.DOMAIN}/api/v2/`,
        grant_type:    "client_credentials",
      },
      { headers: { "Content-Type": "application/json" } }
    );

    const mgmtToken = tokenResponse.data.access_token;
    console.log("Management API token obtained successfully ✓");

    // ── Step 2: Fetch user's roles ──────────────────────────────
    const rolesResponse = await axios.get(
      `https://${event.secrets.DOMAIN}/api/v2/users/${event.user.user_id}/roles`,
      { headers: { Authorization: `Bearer ${mgmtToken}` } }
    );

    const roleNames = rolesResponse.data.map((role) => role.name);
    console.log("Roles fetched for user:", roleNames);

    // ── Step 3: Add roles to both tokens ────────────────────────
    api.idToken.setCustomClaim(`${namespace}roles`, roleNames);
    api.accessToken.setCustomClaim(`${namespace}roles`, roleNames);

    console.log("Roles successfully added to token ✓");

  } catch (err) {
    console.error(
      "Failed to fetch/set roles:",
      err.response?.status,
      err.response?.data || err.message
    );

    // Fail safe: explicitly set an empty roles array so the
    // application's authorisation check fails closed (deny),
    // not open (silently grant access).
    api.idToken.setCustomClaim(`${namespace}roles`, []);
  }
};
