# 🛠️ Full Setup Guide — Zero Trust Access Gateway

Complete walkthrough from zero to a working Zero Trust gateway on AWS.

---

## Stage 1 — Launch AWS EC2 Instance

### 1.1 — Create the instance

AWS Console → EC2 → **Launch instance**

| Setting | Value |
|---------|-------|
| Name | `zero-trust-lab` |
| AMI | Amazon Linux 2023 |
| Instance type | `t2.micro` (Free Tier eligible) |
| Key pair | Create new → `.pem` format → **save the file** |
| Storage | 8 GiB gp3 (default) |

### 1.2 — Configure security group

| Type | Protocol | Port | Source | Purpose |
|------|----------|------|--------|---------|
| SSH | TCP | 22 | My IP | Admin access |
| HTTP | TCP | 80 | Anywhere | Public app access |
| Custom TCP | TCP | 5000 | Anywhere | Flask direct testing |

### 1.3 — Connect via SSH

```bash
# Windows: fix key permissions first
icacls your-key.pem /inheritance:r /grant:r "%USERNAME%:R"

# Connect
ssh -i your-key.pem ec2-user@YOUR_EC2_PUBLIC_IP
```

---

## Stage 2 — Bootstrap the Instance

Run the provided script, or manually:

```bash
sudo dnf update -y
sudo dnf install -y python3 python3-pip nginx git screen
pip3 install flask python-dotenv authlib requests boto3
```

---

## Stage 3 — Configure Auth0

### 3.1 — Create the application

Auth0 Dashboard → Applications → **+ Create Application**

```
Name:              Zero Trust AWS Lab
Application type:  Regular Web Applications
```

### 3.2 — Set callback URLs

Settings tab → Application URIs:

```
Allowed Callback URLs:   http://YOUR_EC2_IP/callback
Allowed Logout URLs:     http://YOUR_EC2_IP
Allowed Web Origins:     http://YOUR_EC2_IP
```

### 3.3 — Create the role

User Management → Roles → **+ Create Role**

```
Name:   aws-app-users
```

### 3.4 — Assign role to test user

Users → click your test user → Roles tab → Assign Roles → `aws-app-users`

### 3.5 — Create the Machine-to-Machine app

Applications → **+ Create Application** → **Machine to Machine Applications**

```
Name:   Zero Trust M2M
API:    Auth0 Management API
Scopes: read:users, read:roles
```

---

## Stage 4 — Deploy the Post-Login Action

### 4.1 — Create the Action

Actions → Library → **Create Action**

```
Name:     Add Roles to Token
Trigger:  Login / Post Login
Runtime:  Node 22
```

### 4.2 — Add the module

Click 📦 Modules → Add Module:
```
Name:    axios
Version: 0.27.2
```

### 4.3 — Add secrets

Click 🔑 Secrets → add:
```
DOMAIN:        dev-xxxx.us.auth0.com
CLIENT_ID:     (from Zero Trust M2M app)
CLIENT_SECRET: (from Zero Trust M2M app)
```

### 4.4 — Paste the code

Copy from `src/actions/add-roles-to-token.js` → Deploy

### 4.5 — Attach to the Login flow

Actions → Flows → **Login** → drag **Add Roles to Token** between Start and Complete → **Apply**

---

## Stage 5 — Deploy the Application

```bash
mkdir ~/zero-trust-app && cd ~/zero-trust-app
nano .env
```

Paste (using your real values):

```
AUTH0_DOMAIN=dev-xxxx.us.auth0.com
AUTH0_CLIENT_ID=your_web_app_client_id
AUTH0_CLIENT_SECRET=your_web_app_client_secret
APP_SECRET_KEY=any_long_random_string_here
ALLOWED_ROLE=aws-app-users
```

Save (`Ctrl+X`, `Y`, `Enter`), then:

```bash
nano app.py
```

Paste the full contents of `src/app/app.py`.

---

## Stage 6 — Configure Nginx

```bash
sudo nano /etc/nginx/conf.d/zero-trust.conf
```

Paste contents of `src/nginx/zero-trust.conf`.

```bash
sudo nginx -t
sudo systemctl start nginx
sudo systemctl enable nginx
```

---

## Stage 7 — Run the Application Persistently

```bash
screen -S flask-app
cd ~/zero-trust-app
python3 app.py
```

Detach without stopping: `Ctrl+A` then `D`

Reattach later: `screen -r flask-app`

---

## Stage 8 — Verify Everything Works

1. Visit `http://YOUR_EC2_IP` → home page loads
2. Visit `http://YOUR_EC2_IP/dashboard` directly → redirected to Auth0 login
3. Log in with role-assigned user → dashboard renders with JWT claims
4. Log in with a user lacking the role → 403 Access Denied page
5. Visit `/audit-log` while authenticated → JSON log of recent events

If any step fails, see [`DEBUGGING.md`](DEBUGGING.md).
