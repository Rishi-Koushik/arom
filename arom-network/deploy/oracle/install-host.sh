#!/usr/bin/env bash
# One AROM host on an Oracle Cloud Ubuntu VM: ORACLE-SETUP.md step 5. Run it on arom-host-1, -2 and -3.
#
#   tar -xzf arom-host.tgz -C ~/arom
#   sudo bash ~/arom/deploy/oracle/install-host.sh https://<name> <morning|evening|night|always> [options]
#   (always = on 24 h: for a single host while the other VMs can't be made; each file then has only 1 copy)
#
# Options:
#   --name arom-host-1     the host's name on the network (default: this VM's hostname)
#   --capacity-gb 30       space to offer (default 30)
#   --net-ip 10.0.0.x      arom-net's PRIVATE address: <name> then points there in /etc/hosts, so this host's
#                          calls to the network stay inside the cloud network (recommended)
#   --vcn 10.0.0.0/16      the cloud network's address range; only it may reach port 9001 (default 10.0.0.0/16)
#
# It asks once for the network key (shown on arom-net) and keeps it in /etc/arom/host.env, readable only by root
# and the arom user. Standard library Python only: nothing is installed with pip. Safe to run again.
set -euo pipefail

URL="${1:-}"; SCHEDULE="${2:-}"
case "$SCHEDULE" in morning|evening|night|always) ;; *)
  echo "usage: sudo bash install-host.sh https://<name> <morning|evening|night|always> [--name N] [--capacity-gb 30] [--net-ip 10.0.0.x]"
  exit 2 ;;
esac
case "$URL" in https://*) ;; *) echo "the network's address must start with https://"; exit 2 ;; esac
URL="${URL%/}"
shift 2
NAME="$(hostname)"; CAP=30; NET_IP=""; VCN="10.0.0.0/16"
while [ $# -gt 0 ]; do
  case "$1" in
    --name) NAME="$2"; shift 2 ;;
    --capacity-gb) CAP="$2"; shift 2 ;;
    --net-ip) NET_IP="$2"; shift 2 ;;
    --vcn) VCN="$2"; shift 2 ;;
    *) echo "unknown option: $1"; exit 2 ;;
  esac
done
[ "$(id -u)" = 0 ] || { echo "run it with sudo"; exit 1; }
SRC="$(cd "$(dirname "$0")/../.." && pwd)"
[ -f "$SRC/provider/__main__.py" ] || { echo "can't find the host agent next to this script ($SRC)"; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "needs Python 3.10 or newer (Ubuntu 24.04 has 3.12)"; exit 1; }
HOSTPART="${URL#https://}"; HOSTPART="${HOSTPART%%:*}"; HOSTPART="${HOSTPART%%/*}"

echo "== 1/6 user and folders"
id arom >/dev/null 2>&1 || useradd --system --home-dir /var/lib/arom --shell /usr/sbin/nologin arom
install -d -m 755 -o root -g root /opt/arom
install -d -m 700 -o arom -g arom /var/lib/arom /var/lib/arom/host
install -d -m 750 -o root -g arom /etc/arom

echo "== 2/6 code (provider, placement, shared)"
rm -rf /opt/arom/host.new
mkdir -p /opt/arom/host.new
cp -a "$SRC/provider" "$SRC/placement" "$SRC/shared" /opt/arom/host.new/
chown -R root:root /opt/arom/host.new
rm -rf /opt/arom/host.old
[ -d /opt/arom/host ] && mv /opt/arom/host /opt/arom/host.old
mv /opt/arom/host.new /opt/arom/host

echo "== 3/6 network key"
if [ ! -s /etc/arom/host.env ]; then
  read -rsp "Paste the network key from arom-net (it won't show), then Enter: " KEY; echo
  [ -n "$KEY" ] || { echo "no key given"; exit 1; }
  umask 077
  printf 'BZ_NETWORK_KEY=%s\n' "$KEY" > /etc/arom/host.env
  umask 022
  unset KEY
fi
chown root:arom /etc/arom/host.env && chmod 640 /etc/arom/host.env

echo "== 4/6 addresses"
PRIV="$(hostname -I | awk '{print $1}')"
echo "   this host is reached at http://$PRIV:9001 (private, inside the cloud network)"
if [ -n "$NET_IP" ]; then
  sed -i "/[[:space:]]$HOSTPART\$/d" /etc/hosts
  printf '%s %s\n' "$NET_IP" "$HOSTPART" >> /etc/hosts
  echo "   $HOSTPART -> $NET_IP in /etc/hosts (calls to the network stay inside the cloud network)"
fi

echo "== 5/6 firewall: port 9001 only from $VCN"
if ! iptables -C INPUT -p tcp -s "$VCN" -m state --state NEW --dport 9001 -j ACCEPT 2>/dev/null; then
  at="$(iptables -L INPUT --line-numbers -n | awk '$2=="REJECT"{print $1; exit}')"
  if [ -n "$at" ]; then
    iptables -I INPUT "$at" -p tcp -s "$VCN" -m state --state NEW --dport 9001 -j ACCEPT
  else
    iptables -A INPUT -p tcp -s "$VCN" -m state --state NEW --dport 9001 -j ACCEPT
  fi
fi
if command -v netfilter-persistent >/dev/null; then netfilter-persistent save >/dev/null; fi

echo "== 6/6 service"
cat > /etc/systemd/system/arom-host.service <<UNIT
[Unit]
Description=AROM host $NAME ($SCHEDULE hours) for $URL
After=network-online.target
Wants=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=10

[Service]
User=arom
Group=arom
WorkingDirectory=/opt/arom/host
EnvironmentFile=/etc/arom/host.env
Environment=PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
ExecStart=/usr/bin/python3 -m provider --coordinator $URL --port 9001 --data-dir /var/lib/arom/host --name $NAME --owner AROM --device server --capacity-gb $CAP --schedule $SCHEDULE --advertise-host $PRIV --yes
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/var/lib/arom
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable arom-host.service >/dev/null
systemctl restart arom-host.service

echo
echo "Waiting for the host to join ..."
ok=""
for _ in $(seq 1 20); do
  if [ -f /var/lib/arom/host/provider.json ] && curl -fsS http://127.0.0.1:9001/health >/dev/null 2>&1; then ok=1; break; fi
  sleep 2
done
if [ -n "$ok" ]; then
  echo "OK: $NAME joined $URL. Its status: curl -s http://127.0.0.1:9001/health"
else
  echo "It hasn't joined yet. Check: sudo journalctl -u arom-host -n 50 --no-pager"
  echo "(a wrong key says 'needs its network key': sudo rm /etc/arom/host.env and run this again)"
fi
