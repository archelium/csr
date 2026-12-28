# Squad Relay

Passes sealed positions between the members of a squad. It can't read them: the key stays on the members' PCs.
Nothing is written to disk. A position is forgotten after 15 seconds.

One file, Python 3.10 or later, no packages. Measured with 160 members in 20 squads: under 5 % of one core, 31 MB of memory.

## What You Need

- A Linux VM of its own, Debian 13 or Ubuntu 24.04. 1 CPU core, 512 MB of memory and 5 GB of disk are enough.
- A subdomain with an A record on the VM's address. The guide uses `relay.example.com`. Add an AAAA record only if the VM has IPv6.
- Port **443 TCP** open to the internet. No other port.

Reach SSH only through your provider's console, a VPN or your own address.

## Install

Copy `csr_relay.py` to the VM, then run these as root in the folder with the file.

**1. Python, the web server and updates**

```bash
apt update && apt install -y python3 caddy unattended-upgrades
```

**2. The relay**

```bash
install -D -m 644 csr_relay.py /opt/csr-relay/csr_relay.py
```

**3. The relay key**

```bash
install -d -m 700 /etc/csr-relay && (umask 077; python3 -c "import secrets; print(secrets.token_urlsafe(24))" > /etc/csr-relay/relay.key)
```

**4. The service.** Create `/etc/systemd/system/csr-relay.service`:

```ini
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
```

```bash
systemctl daemon-reload && systemctl enable --now csr-relay
```

**5. The web server.** Replace `/etc/caddy/Caddyfile`, with your own subdomain:

```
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

relay.example.com {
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
```

```bash
systemctl restart caddy
```

Caddy gets the certificate itself, over port 443. Access logs are off. While the relay is down, Caddy writes failed
requests with their IP address to the system log.

**6. The firewall.** Open 443 TCP in your provider's firewall and close the rest.

## Check It

From any PC, the answer is `ok`:

```bash
curl https://relay.example.com/health
```

## Link for the Members

The link is the address and the key together:

```
https://relay.example.com#THE-KEY
```

`cat /etc/csr-relay/relay.key` shows the key. Send the link to your group only, never to a public channel. Each member enters it once in CSR.

## Upkeep

| Task | How |
|---|---|
| New version | Repeat step 2, then `systemctl restart csr-relay` |
| New key | Repeat step 3, then `systemctl restart csr-relay`. Everyone needs the new link |
| Turn it off | `systemctl disable --now csr-relay caddy` |
| Look for errors | `journalctl -u csr-relay -u caddy` |

## Limits

| | |
|---|---|
| Members in a squad | 16 |
| Squads | 200 |
| Members from one address | 32 |
| Requests from one address | 40 a second |
| Requests from one member | 3 a second |
| Size of a request | 2 KB |

## What Others Can Do

| Who | Can | Can't |
|---|---|---|
| Knows the address | See that a server is there. Flood it until it stops answering | Join, see squads or positions |
| Has the link too | Use up the 200 squads or their own share of requests | See squads or positions without a squad code |
| Has a squad code and the link | See the squad's positions and send made-up ones, under any name | See other squads |
| Runs the server | See IP addresses, when a squad is active, how many are in it, and stop or delay messages | Read names or positions, change a message |

Codes have 10 characters and are new for every squad. Trying them out takes far longer than a squad lasts.
Whoever kept a squad's messages and later learns its code can read them.
