#!/usr/bin/env bash
# AROM network (coordinator) on an Oracle Cloud Ubuntu VM: ORACLE-SETUP.md step 4.
#
#   tar -xzf arom-server.tgz -C ~/arom
#   sudo bash ~/arom/deploy/oracle/install-net.sh <name>            e.g. 140-238-10-20.sslip.io
#   sudo bash ~/arom/deploy/oracle/install-net.sh <name> --test-cert  (Let's Encrypt staging: untrusted, for a dry run)
#   sudo bash ~/arom/deploy/oracle/install-net.sh <name> --agree-tos [--email you@example.com]
#        (no questions: only when the owner has agreed to Let's Encrypt's Subscriber Agreement. Without --email
#         certbot registers with no email, so there are no expiry reminders; renewal is automatic either way.)
#
# Safe to run again: it updates the code and keeps the config, the network key, the certificate and the data.
# Installs (Ubuntu packages): python3-venv, certbot. Python packages, in /opt/arom/venv only: the four in
# requirements.txt (fastapi, uvicorn, httpx, cryptography). Opens ports 80 (certificate renewals) and 443.
set -euo pipefail

NAME="${1:-}"
[ -n "$NAME" ] || { echo "usage: sudo bash install-net.sh <name, e.g. 140-238-10-20.sslip.io> [--test-cert]"; exit 2; }
shift
CERT_FLAGS=()
TEST_CERT=""
AGREE=""
EMAIL=""
while [ $# -gt 0 ]; do
  case "$1" in
    --test-cert) TEST_CERT=1; CERT_FLAGS+=(--test-cert); shift ;;
    --agree-tos) AGREE=1; shift ;;
    --email) [ $# -ge 2 ] || { echo "--email needs an address"; exit 2; }; EMAIL="$2"; shift 2 ;;
    *) echo "unknown option: $1"; exit 2 ;;
  esac
done
if [ -n "$AGREE" ]; then
  CERT_FLAGS+=(--non-interactive --agree-tos)
  if [ -n "$EMAIL" ]; then CERT_FLAGS+=(--email "$EMAIL"); else CERT_FLAGS+=(--register-unsafely-without-email); fi
elif [ -n "$EMAIL" ]; then
  CERT_FLAGS+=(--email "$EMAIL")
fi
[ "$(id -u)" = 0 ] || { echo "run it with sudo"; exit 1; }

SRC="$(cd "$(dirname "$0")/../.." && pwd)"      # the unpacked bundle
[ -f "$SRC/coordinator/__main__.py" ] || { echo "can't find the network's code next to this script ($SRC)"; exit 1; }

echo "== 1/8 packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q python3-venv certbot iptables-persistent curl

echo "== 2/8 user and folders"
id arom >/dev/null 2>&1 || useradd --system --home-dir /var/lib/arom --shell /usr/sbin/nologin arom
install -d -m 755 -o root -g root /opt/arom
install -d -m 700 -o arom -g arom /var/lib/arom /var/lib/arom/data /var/backups/arom
install -d -m 750 -o root -g arom /etc/arom /etc/arom/tls

echo "== 3/8 code"
rm -rf /opt/arom/app.new
mkdir -p /opt/arom/app.new
cp -a "$SRC"/. /opt/arom/app.new/
chown -R root:root /opt/arom/app.new
rm -rf /opt/arom/app.old
[ -d /opt/arom/app ] && mv /opt/arom/app /opt/arom/app.old
mv /opt/arom/app.new /opt/arom/app
install -m 755 /opt/arom/app/deploy/oracle/arom-backup.py /usr/local/bin/arom-backup

echo "== 4/8 Python packages (requirements.txt only)"
[ -x /opt/arom/venv/bin/python ] || python3 -m venv /opt/arom/venv
/opt/arom/venv/bin/pip install -q --upgrade pip
/opt/arom/venv/bin/pip install -q -r /opt/arom/app/requirements.txt

echo "== 5/8 config and network key"
if [ ! -f /etc/arom/config.json ]; then
  cat > /etc/arom/config.json <<'JSON'
{
  "data_dir": "/var/lib/arom/data",
  "demo_mode": false,
  "coordinator": {"host": "0.0.0.0", "port": 443},
  "auth_limits": {"login_fails_per_name": 10, "login_fails_per_source": 10, "login_window_min": 15,
                  "signups_per_source_per_hour": 10}
}
JSON
fi
chown root:arom /etc/arom/config.json && chmod 640 /etc/arom/config.json
if [ ! -f /etc/arom/coordinator.env ]; then
  umask 077
  printf 'BZ_NETWORK_KEY=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" > /etc/arom/coordinator.env
  umask 022
  echo "   made a new network key (hosts need it)"
fi
chown root:arom /etc/arom/coordinator.env && chmod 640 /etc/arom/coordinator.env

echo "== 6/8 firewall (this VM's own iptables; the VCN security list is set in the Oracle console)"
open_port() {
  if ! iptables -C INPUT -p tcp -m state --state NEW --dport "$1" -j ACCEPT 2>/dev/null; then
    local at
    at="$(iptables -L INPUT --line-numbers -n | awk '$2=="REJECT"{print $1; exit}')"
    if [ -n "$at" ]; then
      iptables -I INPUT "$at" -p tcp -m state --state NEW --dport "$1" -j ACCEPT
    else
      iptables -A INPUT -p tcp -m state --state NEW --dport "$1" -j ACCEPT
    fi
  fi
}
open_port 80
open_port 443
netfilter-persistent save >/dev/null

echo "== 7/8 HTTPS certificate for $NAME"
mkdir -p /etc/letsencrypt/renewal-hooks/deploy
cat > /etc/letsencrypt/renewal-hooks/deploy/arom.sh <<HOOK
#!/bin/sh
# Copies the renewed certificate where the network (user arom) can read it, then restarts the network.
set -e
install -m 640 -o root -g arom /etc/letsencrypt/live/$NAME/fullchain.pem /etc/arom/tls/fullchain.pem
install -m 640 -o root -g arom /etc/letsencrypt/live/$NAME/privkey.pem /etc/arom/tls/privkey.pem
systemctl try-restart arom-coordinator.service 2>/dev/null || true
HOOK
chmod 755 /etc/letsencrypt/renewal-hooks/deploy/arom.sh
if [ ! -f "/etc/letsencrypt/live/$NAME/fullchain.pem" ]; then
  systemctl stop arom-coordinator.service 2>/dev/null || true
  [ -n "$AGREE" ] || echo "   certbot asks for an email address (for expiry notices) and for your OK to Let's Encrypt's terms."
  # RSA, not certbot's default ECDSA: the ECDSA chain runs through ISRG Root X2, and Python on Windows also
  # trusts an old X2 cross-sign that expired in 2025, so Windows host agents failed with "certificate has
  # expired". The RSA chain (YR1 -> Root YR -> ISRG Root X1) works there. Renewals keep the key type.
  certbot certonly --standalone -d "$NAME" --key-type rsa --rsa-key-size 2048 "${CERT_FLAGS[@]}"
fi
sh /etc/letsencrypt/renewal-hooks/deploy/arom.sh

echo "== 8/8 services"
cat > /etc/systemd/system/arom-coordinator.service <<'UNIT'
[Unit]
Description=AROM network (coordinator), HTTPS on 443, real mode
After=network-online.target
Wants=network-online.target

[Service]
User=arom
Group=arom
WorkingDirectory=/opt/arom/app
EnvironmentFile=/etc/arom/coordinator.env
Environment=PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/arom/venv/bin/python -m coordinator --host 0.0.0.0 --port 443 --config /etc/arom/config.json --ssl-certfile /etc/arom/tls/fullchain.pem --ssl-keyfile /etc/arom/tls/privkey.pem
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/var/lib/arom
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

cat > /etc/systemd/system/arom-backup.service <<'UNIT'
[Unit]
Description=AROM network: nightly backup of its data (keeps 7 days)

[Service]
Type=oneshot
User=arom
Group=arom
ExecStart=/usr/bin/python3 /usr/local/bin/arom-backup
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/arom /var/backups/arom
UNIT

cat > /etc/systemd/system/arom-backup.timer <<'UNIT'
[Unit]
Description=AROM network: run the backup every night at 03:30 IST (22:00 UTC)

[Timer]
OnCalendar=*-*-* 22:00:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
UNIT

systemctl daemon-reload
systemctl enable --now arom-backup.timer >/dev/null
systemctl enable arom-coordinator.service >/dev/null
systemctl restart arom-coordinator.service

echo
echo "Waiting for the network to answer on https://$NAME/ ..."
ok=""
for _ in $(seq 1 30); do
  if curl -fsS ${TEST_CERT:+--insecure}"https://$NAME/api/status" >/dev/null 2>&1; then ok=1; break; fi
  sleep 2
done
if [ -n "$ok" ]; then
  echo "OK: the network answers at https://$NAME/api/status (real mode, network key on)."
else
  echo "The network didn't answer yet. Check: sudo journalctl -u arom-coordinator -n 50 --no-pager"
  echo "and that port 443 is open in the VCN security list (ORACLE-SETUP.md step 2)."
fi
echo
echo "Next:"
echo "  - The hosts need the network key. Show it with:  sudo grep BZ_NETWORK_KEY /etc/arom/coordinator.env"
echo "    Paste it only into the host setup prompt. Don't send it in chat or email."
echo "  - Each host: sudo bash ~/arom/deploy/oracle/install-host.sh https://$NAME <morning|evening|night> --net-ip $(hostname -I | awk '{print $1}')"
