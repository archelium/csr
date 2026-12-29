#!/bin/bash
# Installs the squad relay on a fresh Debian 13 or Ubuntu 24.04 VM, see README.md. Run it as root, next to csr_relay.py:
#   bash install.sh relay.example.com
# Run it again for a new version: the relay key stays. It never prints the key, "csr-relay-link" does.
set -euo pipefail

host="${1:-}"
here="$(cd "$(dirname "$0")" && pwd)"
to="${DESTDIR:-}"            # for a test: only write the files, into this folder
say() { printf '\n== %s\n' "$*"; }
die() { printf 'Stopped: %s\n' "$*" >&2; exit 1; }

[[ "$host" =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$ ]] || die "give the subdomain in small letters, for example: bash install.sh relay.example.com"
[[ -f "$here/csr_relay.py" ]] || die "csr_relay.py has to be in the same folder"
if [[ -z "$to" ]]; then
	[[ $EUID -eq 0 ]] || die "run it as root, with sudo"
	command -v apt-get >/dev/null && [[ -d /run/systemd/system ]] || die "this needs Debian or Ubuntu with systemd"
	say "Python, web server, automatic updates"
	apt-get update -q
	DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3 caddy unattended-upgrades curl
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "Python 3.10 or later is needed"

say "Relay"
install -D -m 644 "$here/csr_relay.py" "$to/opt/csr-relay/csr_relay.py"
install -d -m 700 "$to/etc/csr-relay"
if [[ ! -s "$to/etc/csr-relay/relay.key" ]]; then
	(umask 077; python3 -c 'import secrets; print(secrets.token_urlsafe(24))' > "$to/etc/csr-relay/relay.key")
fi

install -d "$to/etc/systemd/system" "$to/etc/caddy" "$to/usr/local/sbin"
cat > "$to/etc/systemd/system/csr-relay.service" <<'UNIT'
[Unit]
Description=Squad relay for CSR
After=network.target

[Service]
ExecStart=/usr/bin/python3 -I /opt/csr-relay/csr_relay.py
LoadCredential=relay.key:/etc/csr-relay/relay.key
DynamicUser=yes
Restart=always
RestartSec=3
MemoryMax=200M
TasksMax=300
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
NoNewPrivileges=yes
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
IPAddressDeny=any
IPAddressAllow=localhost
SystemCallFilter=@system-service

[Install]
WantedBy=multi-user.target
UNIT

caddy="$to/etc/caddy/Caddyfile"
new="$(mktemp)"
trap 'rm -f "$new"' EXIT
cat > "$new" <<CADDY
# written by install.sh of the squad relay
{
	auto_https disable_redirects
	servers {
		protocols h1 h2
		timeouts {
			read_header 5s
			read_body 5s
			idle 60s
		}
	}
}

$host {
	tls {
		issuer acme {
			disable_http_challenge
		}
	}
	request_body {
		max_size 4KB
	}
	reverse_proxy 127.0.0.1:8787
}
CADDY
if [[ -f "$caddy" ]] && ! cmp -s "$new" "$caddy"; then
	cp "$caddy" "$caddy.$(date +%Y%m%d-%H%M%S).old"
fi
install -m 644 "$new" "$caddy"

cat > "$to/usr/local/sbin/csr-relay-link" <<LINK
#!/bin/sh
# the link for your members. It has the key in it
printf 'https://%s#%s\n' "$host" "\$(cat /etc/csr-relay/relay.key)"
LINK
chmod 700 "$to/usr/local/sbin/csr-relay-link"
[[ -z "$to" ]] || { say "Files written to $to"; exit 0; }

say "Start"
systemctl daemon-reload
systemctl enable -q csr-relay caddy
systemctl restart csr-relay caddy
ok=
for _ in $(seq 20); do
	if [[ "$(curl -fsS -m 3 http://127.0.0.1:8787/health 2>/dev/null)" == ok ]]; then ok=1; break; fi
	sleep 1
done
[[ -n "$ok" ]] || die "the relay doesn't answer. Look with: journalctl -u csr-relay -n 30"
echo "The relay runs."

say "Certificate for $host, up to two minutes"
ok=
for _ in $(seq 24); do
	if [[ "$(curl -fsS -m 5 --resolve "$host:443:127.0.0.1" "https://$host/health" 2>/dev/null)" == ok ]]; then ok=1; break; fi
	sleep 5
done
if [[ -n "$ok" ]]; then
	echo "Done. https://$host/health answers with a valid certificate on this VM."
	echo "Now open that address from another network. It has to say: ok"
	echo "The link for your members: csr-relay-link"
else
	echo "No certificate yet. Caddy keeps trying by itself. Check these two:"
	echo "  $host has to point to this VM. It points to: $(getent ahosts "$host" | awk '{print $1}' | sort -u | tr '\n' ' ')"
	echo "  Port 443 TCP has to be open from the internet."
	echo "Then look with: journalctl -u caddy -n 30"
	exit 1
fi
