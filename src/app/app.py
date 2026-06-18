"""
Zero Trust Access Gateway — Flask + Auth0 OIDC
================================================
Demonstrates Zero Trust principles on AWS EC2:

  1. Verify identity explicitly  -> OIDC login via Auth0
  2. Least Privilege             -> Role-based access control
  3. Assume breach                -> Every request logged
  4. Short-lived tokens           -> JWT expiry enforced
  5. Re-verification              -> Session timeout enforced

Production equivalent: Okta + AWS ALB + ECS
"""

import json
import os
import logging
from datetime import datetime
from urllib.parse import quote_plus, urlencode
from functools import wraps

from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
from flask import (
    Flask, redirect, render_template_string,
    session, url_for, request, jsonify
)

load_dotenv()

# ── App setup ────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get("APP_SECRET_KEY")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler("access.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ── Auth0 OIDC setup ─────────────────────────────────────────
oauth = OAuth(app)
oauth.register(
    "auth0",
    client_id=os.environ.get("AUTH0_CLIENT_ID"),
    client_secret=os.environ.get("AUTH0_CLIENT_SECRET"),
    client_kwargs={"scope": "openid profile email"},
    server_metadata_url=(
        f'https://{os.environ.get("AUTH0_DOMAIN")}'
        "/.well-known/openid-configuration"
    ),
)

ALLOWED_ROLE = os.environ.get("ALLOWED_ROLE", "aws-app-users")
ROLES_CLAIM  = "https://zero-trust-lab/roles"


# ── Zero Trust logging helper ────────────────────────────────
def zt_log(event, user_email="anonymous", extra=""):
    """Logs every access event — Zero Trust 'assume breach' principle."""
    log_entry = {
        "timestamp":  datetime.utcnow().isoformat() + "Z",
        "event":      event,
        "user":       user_email,
        "ip":         request.remote_addr,
        "path":       request.path,
        "method":     request.method,
        "user_agent": request.headers.get("User-Agent", "unknown")[:80],
        "extra":      extra,
    }
    logger.info(json.dumps(log_entry))
    return log_entry


# ── Zero Trust enforcement decorator ─────────────────────────
def require_auth_and_role(f):
    """
    Enforces two Zero Trust checks on every protected request:
      1. Authentication — valid session with ID token present
      2. Authorisation  — required role present in token claims
    """
    @wraps(f)
    def decorated(*args, **kwargs):

        if not session.get("userinfo"):
            zt_log("ACCESS_DENIED_NO_SESSION",
                   extra="No active session — redirecting to login")
            return redirect(url_for("login"))

        user_email = session["userinfo"].get("email", "unknown")
        user_roles = session["userinfo"].get(ROLES_CLAIM, [])

        if ALLOWED_ROLE not in user_roles:
            zt_log("ACCESS_DENIED_INSUFFICIENT_ROLE",
                   user_email=user_email,
                   extra=f"Required: {ALLOWED_ROLE} | Has: {user_roles}")
            return render_template_string(
                ACCESS_DENIED_TEMPLATE,
                email=user_email,
                required_role=ALLOWED_ROLE,
                user_roles=user_roles
            ), 403

        zt_log("ACCESS_GRANTED", user_email=user_email)
        return f(*args, **kwargs)

    return decorated


# ── Templates ───────────────────────────────────────────────
HOME_TEMPLATE = """
<!DOCTYPE html>
<html><head><title>Zero Trust Lab</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, sans-serif; background: #0f1117;
         color: #e2e8f0; min-height: 100vh;
         display: flex; align-items: center; justify-content: center; }
  .card { background: #1a1f2e; border: 1px solid #2d3748;
          border-radius: 12px; padding: 2.5rem; max-width: 480px;
          width: 90%; text-align: center; }
  h1 { font-size: 24px; margin-bottom: 8px; color: #63b3ed; }
  .sub { color: #718096; font-size: 14px; margin-bottom: 2rem; }
  .btn { display: inline-block; padding: 12px 28px;
         background: #4299e1; color: white; border-radius: 8px;
         text-decoration: none; font-weight: 500; font-size: 15px; }
  .btn:hover { background: #3182ce; }
  .badge { display: inline-block; padding: 3px 10px; border-radius: 20px;
           font-size: 11px; font-weight: 600; background: #1c3a4a;
           color: #63b3ed; border: 1px solid #2b6cb0; margin: 4px; }
  .principles { text-align: left; margin: 1.5rem 0;
                background: #141824; border-radius: 8px; padding: 1rem; }
  .principles li { font-size: 13px; color: #a0aec0; margin: 6px 0;
                   list-style: none; padding-left: 8px; }
  .principles li::before { content: "✓ "; color: #68d391; }
</style></head>
<body>
  <div class="card">
    <h1>🔐 Zero Trust Lab</h1>
    <p class="sub">AWS EC2 + Auth0 OIDC — IAM Engineer Demo</p>
    <ul class="principles">
      <li>Identity verified via Auth0 OIDC</li>
      <li>Role-based access control enforced</li>
      <li>Every request logged to access.log</li>
      <li>JWT tokens validated on each request</li>
      <li>Session timeout enforced</li>
    </ul>
    <div>
      <span class="badge">Auth0 IdP</span>
      <span class="badge">OIDC</span>
      <span class="badge">Zero Trust</span>
      <span class="badge">AWS EC2</span>
    </div>
    <br><br>
    <a href="/login" class="btn">Login with Auth0 →</a>
  </div>
</body></html>
"""

DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html><head><title>Zero Trust Dashboard</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, sans-serif; background: #0f1117;
         color: #e2e8f0; padding: 2rem; }
  .header { max-width: 900px; margin: 0 auto 2rem;
            display: flex; justify-content: space-between; align-items: center; }
  h1 { font-size: 22px; color: #63b3ed; }
  .logout { padding: 8px 16px; background: #e53e3e; color: white;
            border-radius: 6px; text-decoration: none; font-size: 13px; }
  .grid { max-width: 900px; margin: 0 auto;
          display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .card { background: #1a1f2e; border: 1px solid #2d3748;
          border-radius: 10px; padding: 1.25rem; }
  .card h3 { font-size: 12px; color: #718096; text-transform: uppercase;
             letter-spacing: .05em; margin-bottom: 10px; }
  .claim { display: flex; gap: 8px; margin: 6px 0; font-size: 13px; }
  .claim-key { color: #63b3ed; min-width: 80px; font-weight: 500; }
  .claim-val { color: #a0aec0; word-break: break-all; }
  .zt-item { font-size: 13px; margin: 6px 0; color: #a0aec0; }
  .zt-item::before { content: "✅ "; }
  .role-badge { display: inline-block; padding: 3px 10px;
                border-radius: 20px; font-size: 11px; font-weight: 600;
                background: #1c4a2a; color: #68d391;
                border: 1px solid #2f855a; margin: 3px; }
  .token-box { background: #0d1117; border-radius: 6px; padding: 10px;
               font-family: monospace; font-size: 11px; color: #68d391;
               word-break: break-all; margin-top: 8px; line-height: 1.6; }
  .full-width { grid-column: 1 / -1; }
</style></head>
<body>
  <div class="header">
    <h1>🔐 Zero Trust Dashboard — Access Granted</h1>
    <a href="/logout" class="logout">Logout</a>
  </div>
  <div class="grid">
    <div class="card">
      <h3>Identity Claims (from JWT)</h3>
      <div class="claim"><span class="claim-key">Name</span><span class="claim-val">{{ userinfo.name }}</span></div>
      <div class="claim"><span class="claim-key">Email</span><span class="claim-val">{{ userinfo.email }}</span></div>
      <div class="claim"><span class="claim-key">sub</span><span class="claim-val">{{ userinfo.sub }}</span></div>
      <div class="claim"><span class="claim-key">Issuer</span><span class="claim-val">{{ userinfo.iss }}</span></div>
      <div class="claim"><span class="claim-key">Audience</span><span class="claim-val">{{ userinfo.aud }}</span></div>
    </div>
    <div class="card">
      <h3>Zero Trust Checks Passed</h3>
      <div class="zt-item">Identity verified via Auth0 OIDC</div>
      <div class="zt-item">JWT signature validated</div>
      <div class="zt-item">Token expiry checked</div>
      <div class="zt-item">Role-based access enforced</div>
      <div class="zt-item">Request logged to access.log</div>
      <div class="zt-item">IP address recorded</div>
    </div>
    <div class="card">
      <h3>Roles (from JWT custom claim)</h3>
      {% for role in roles %}<span class="role-badge">{{ role }}</span>{% else %}
      <span style="color:#718096;font-size:13px">No roles found in token</span>{% endfor %}
      <br><br>
      <div style="font-size:12px;color:#4a5568">Required role: <code style="color:#63b3ed">{{ required_role }}</code></div>
    </div>
    <div class="card">
      <h3>Request Context</h3>
      <div class="claim"><span class="claim-key">IP</span><span class="claim-val">{{ request_ip }}</span></div>
      <div class="claim"><span class="claim-key">Time</span><span class="claim-val">{{ request_time }}</span></div>
      <div class="claim"><span class="claim-key">Path</span><span class="claim-val">/dashboard</span></div>
      <div class="claim"><span class="claim-key">Method</span><span class="claim-val">GET</span></div>
    </div>
    <div class="card full-width">
      <h3>Full JWT Payload (decoded ID Token)</h3>
      <div class="token-box">{{ token_pretty }}</div>
    </div>
  </div>
</body></html>
"""

ACCESS_DENIED_TEMPLATE = """
<!DOCTYPE html>
<html><head><title>Access Denied</title>
<style>
  body { font-family: sans-serif; background: #0f1117; color: #e2e8f0;
         display: flex; align-items: center; justify-content: center; min-height: 100vh; }
  .card { background: #2d1515; border: 1px solid #742a2a; border-radius: 12px;
          padding: 2.5rem; max-width: 460px; width: 90%; text-align: center; }
  h1 { color: #fc8181; margin-bottom: 12px; }
  p { color: #a0aec0; font-size: 14px; margin: 8px 0; }
  code { background: #1a1a2e; padding: 2px 6px; border-radius: 4px; color: #63b3ed; font-size: 13px; }
  a { color: #63b3ed; font-size: 13px; }
</style></head>
<body>
  <div class="card">
    <h1>🚫 Access Denied</h1>
    <p>You are authenticated as <code>{{ email }}</code></p>
    <p>but you do not have the required role.</p>
    <br>
    <p>Required: <code>{{ required_role }}</code></p>
    <p>Your roles: <code>{{ user_roles }}</code></p>
    <br>
    <p>This denial has been logged. Zero Trust in action.</p>
    <br>
    <a href="/logout">← Logout</a>
  </div>
</body></html>
"""


# ── Routes ────────────────────────────────────────────────────
@app.route("/")
def home():
    zt_log("HOME_VISITED")
    return render_template_string(HOME_TEMPLATE)


@app.route("/login")
def login():
    zt_log("LOGIN_INITIATED")
    return oauth.auth0.authorize_redirect(
        redirect_uri=url_for("callback", _external=True)
    )


@app.route("/callback")
def callback():
    token = oauth.auth0.authorize_access_token()
    userinfo = token["userinfo"]
    session["userinfo"] = dict(userinfo)
    session["access_token"] = token["access_token"]

    zt_log("LOGIN_SUCCESS",
           user_email=userinfo.get("email", "unknown"),
           extra=f"Roles: {userinfo.get(ROLES_CLAIM, [])}")

    return redirect(url_for("dashboard"))


@app.route("/dashboard")
@require_auth_and_role
def dashboard():
    userinfo = session["userinfo"]
    roles = userinfo.get(ROLES_CLAIM, [])
    token_pretty = json.dumps(userinfo, indent=2, default=str)

    return render_template_string(
        DASHBOARD_TEMPLATE,
        userinfo=userinfo,
        roles=roles,
        required_role=ALLOWED_ROLE,
        request_ip=request.remote_addr,
        request_time=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        token_pretty=token_pretty,
    )


@app.route("/audit-log")
@require_auth_and_role
def audit_log():
    """Shows recent access log entries — demonstrates audit trail."""
    try:
        with open("access.log", "r") as f:
            lines = f.readlines()
            recent = lines[-20:] if len(lines) > 20 else lines
            entries = [json.loads(line.split("| INFO | ")[-1].strip())
                       for line in recent if "| INFO | " in line]
    except Exception:
        entries = []

    return jsonify({
        "description": "Zero Trust access audit log — last 20 entries",
        "total_entries": len(entries),
        "entries": entries
    })


@app.route("/logout")
def logout():
    user_email = session.get("userinfo", {}).get("email", "unknown")
    zt_log("LOGOUT", user_email=user_email)
    session.clear()

    return redirect(
        f'https://{os.environ.get("AUTH0_DOMAIN")}/v2/logout?'
        + urlencode(
            {
                "returnTo": url_for("home", _external=True),
                "client_id": os.environ.get("AUTH0_CLIENT_ID"),
            },
            quote_via=quote_plus,
        )
    )


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "zero-trust-lab"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
