#!/bin/bash
# Installs the squad relay on a fresh Debian 13 or Ubuntu 24.04 VM, see README.md. Run it as root, next to csr_relay.py:
#   bash install.sh relay.example.com                 the VM answers players itself, certificate from Let's Encrypt
#   bash install.sh --cloudflare relay.example.com    behind Cloudflare's proxy, certificate from Cloudflare
# Run it again for a new version: the relay key stays. It never prints the key, "csr-relay-link" does.
set -euo pipefail

cf=
if [[ "${1:-}" == --cloudflare ]]; then cf=1; shift; fi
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
	DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3 caddy unattended-upgrades curl openssl
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "Python 3.10 or later is needed"

say "Relay"
install -D -m 644 "$here/csr_relay.py" "$to/opt/csr-relay/csr_relay.py"
install -d -m 700 "$to/etc/csr-relay"
if [[ ! -s "$to/etc/csr-relay/relay.key" ]]; then
	(umask 077; python3 -c 'import secrets; print(secrets.token_hex(20))' > "$to/etc/csr-relay/relay.key")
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

# Cloudflare signs a request, the private key never leaves this VM
if [[ -n "$cf" ]]; then
	pem="$to/etc/caddy/origin.pem" key="$to/etc/caddy/origin.key" csr="$to/etc/caddy/origin.csr"
	fits() { [[ -s "$1" ]] && [[ "$(openssl x509 -in "$1" -noout -pubkey 2>/dev/null)" == "$(openssl pkey -in "$key" -pubout 2>/dev/null)" ]] \
		&& openssl x509 -in "$1" -noout -checkend 2592000 >/dev/null && openssl x509 -in "$1" -noout -checkhost "$host" | grep -q "does match"; }
	if [[ ! -s "$key" || ! -s "$csr" ]] || ! openssl req -in "$csr" -noout -subject | grep -Eq "CN ?= ?$host\$"; then
		(umask 077; openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$host" -addext "subjectAltName=DNS:$host" -keyout "$key" -out "$csr" 2>/dev/null)
	fi
	if ! fits "$pem"; then
		say "Certificate from Cloudflare"
		echo "In Cloudflare: SSL/TLS > Origin Server > Create Certificate > Use my private key and CSR. Paste this there:"
		echo
		cat "$csr"
		echo
		echo "Hostname $host, valid 15 years, Create. Then paste the Origin Certificate here and press Enter:"
		got="$(mktemp)"
		while IFS= read -r line; do
			line="${line%$'\r'}"
			printf '%s\n' "$line" >> "$got"
			[[ "$line" == "-----END CERTIFICATE-----" ]] && break
		done
		fits "$got" || { rm -f "$got"; die "that certificate doesn't belong to this request or to $host. Run the same command again"; }
		install -m 644 "$got" "$pem"
		rm -f "$got"
		echo "The certificate fits."
	fi
	if [[ -z "$to" ]]; then chown root:caddy "$key"; chmod 640 "$key"; fi
fi

caddy="$to/etc/caddy/Caddyfile"
new="$(mktemp)"
trap 'rm -f "$new"' EXIT
if [[ -n "$cf" ]]; then
cat > "$new" <<CADDYCF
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
	tls /etc/caddy/origin.pem /etc/caddy/origin.key
	# only Cloudflare, https://www.cloudflare.com/ips-v4
	@stranger not remote_ip 127.0.0.1/32 ::1/128 173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 141.101.64.0/18 108.162.192.0/18 190.93.240.0/20 188.114.96.0/20 197.234.240.0/22 198.41.128.0/17 162.158.0.0/15 104.16.0.0/13 104.24.0.0/14 172.64.0.0/13 131.0.72.0/22
	abort @stranger
	request_body {
		max_size 4KB
	}
	reverse_proxy 127.0.0.1:8787 {
		header_up X-Forwarded-For {header.CF-Connecting-IP}
	}
}
CADDYCF
else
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
fi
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

cat > "$to/usr/local/sbin/csr-relay-newkey" <<'NEWKEY'
#!/bin/sh
# a new relay key: everyone who only has the old one is out
set -eu
umask 077
python3 -c 'import secrets; print(secrets.token_hex(20))' > /etc/csr-relay/relay.key.new
mv /etc/csr-relay/relay.key.new /etc/csr-relay/relay.key
systemctl restart csr-relay
echo "New key. Running squads have ended for everyone."
echo "Enter the new link in your own CSR: csr-relay-link"
echo "Your friends get it with your next invite."
NEWKEY
chmod 700 "$to/usr/local/sbin/csr-relay-newkey"
[[ -z "$to" ]] || { say "Files written to $to"; exit 0; }

say "Start"
caddy validate --adapter caddyfile --config "$caddy" >/dev/null 2>"$new" || { tail -3 "$new" >&2; die "the web server doesn't take its configuration"; }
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

if [[ -n "$cf" ]]; then
	say "Web server"
	ok=
	for _ in $(seq 10); do
		# -k: only Cloudflare knows this certificate
		if [[ "$(curl -kfsS -m 5 --resolve "$host:443:127.0.0.1" "https://$host/health" 2>/dev/null)" == ok ]]; then ok=1; break; fi
		sleep 1
	done
	[[ -n "$ok" ]] || die "the web server doesn't answer. Look with: journalctl -u caddy -n 30"
	echo "Done on this VM. Now set the DNS record for $host in Cloudflare, proxied (orange cloud), then open https://$host/health in a browser."
	echo "It has to say: ok"
	echo "The link for your members: csr-relay-link"
	exit 0
fi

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
