#!/bin/bash
# ============================================================
# Zero Trust Gateway — EC2 Bootstrap Script
# ============================================================
# Run this on a fresh Amazon Linux 2023 EC2 instance to install
# all dependencies needed for the Zero Trust Flask gateway.
#
# Usage:
#   chmod +x setup-ec2.sh
#   ./setup-ec2.sh
# ============================================================

set -e  # exit immediately if any command fails

echo "=================================================="
echo "  Zero Trust Gateway — EC2 Setup"
echo "=================================================="

echo "[1/5] Updating system packages..."
sudo dnf update -y

echo "[2/5] Installing Python, Nginx, Git, Screen..."
sudo dnf install -y python3 python3-pip nginx git screen

echo "[3/5] Installing Python dependencies..."
pip3 install flask python-dotenv authlib requests boto3

echo "[4/5] Creating application directory..."
mkdir -p ~/zero-trust-app
echo "  -> Created ~/zero-trust-app"
echo "  -> Copy app.py and .env into this directory next"

echo "[5/5] Verifying installations..."
python3 --version
nginx -v

echo "=================================================="
echo "  Setup complete!"
echo ""
echo "  Next steps:"
echo "  1. cd ~/zero-trust-app"
echo "  2. nano .env          (paste your Auth0 credentials)"
echo "  3. nano app.py         (paste application code)"
echo "  4. sudo nano /etc/nginx/conf.d/zero-trust.conf"
echo "  5. sudo nginx -t && sudo systemctl start nginx"
echo "  6. screen -S flask-app -> python3 app.py"
echo "=================================================="
