# Squad Relay

The server behind **Squad Uplink** in CSR's settings.

Passes sealed positions between the members of a squad. It can't read them: the key stays on the members' PCs.
Nothing is written to disk. A position is forgotten after 15 seconds.

One file, Python 3.10 or later, no packages. Measured with 160 members in 20 squads: under 5 % of one core, 31 MB of memory.

## What You Need

- A Linux VM of its own, Debian 13 or Ubuntu 24.04. 1 CPU core, 512 MB of memory and 5 GB of disk are enough.
- A subdomain with an A record on the VM's address. The guide uses `relay.example.com`. Add an AAAA record only if the VM has IPv6.
- Port **443 TCP** open to the internet. No other port. Outgoing 80 and 443 TCP, DNS and time stay open, for packages and the certificate.

Reach SSH only through your provider's console, a VPN or your own address.

## Install

Copy `csr_relay.py` and `install.sh` to the VM, then run this in the folder with the two files, with your own subdomain:

```bash
sudo bash install.sh relay.example.com
```

It installs everything below, waits for the certificate and says what is missing. Run it again for a new version, the key stays.

**The same by hand:** run these as root in the folder with `csr_relay.py`.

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
install -d -m 700 /etc/csr-relay && (umask 077; python3 -c "import secrets; print(secrets.token_hex(20))" > /etc/csr-relay/relay.key)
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

## Behind Cloudflare

Cloudflare's proxy hides the VM's address and takes attacks. It decrypts the connection, so it sees the relay key and the players' addresses.
Names and positions stay sealed.

**On the VM:**

```bash
sudo bash install.sh --cloudflare relay.example.com
```

The script shows a certificate request. Cloudflare signs it under SSL/TLS > Origin Server > Create Certificate > Use my private key and CSR.
Paste the certificate back. The web server then answers only Cloudflare and gives the relay the address in `CF-Connecting-IP`.

**In Cloudflare:**

| Where | Set |
|---|---|
| DNS | A record to the VM, **Proxied** |
| Rules > Configuration Rules, for this hostname | SSL: **Full (strict)**. Browser Integrity Check: **Off** |
| Bot Fight Mode | **Off**. It can't be turned off for one hostname, and it can block CSR |
| Managed Transforms | "Remove visitor IP headers" stays off |

**In the VM's firewall:** 443 TCP only from [Cloudflare's addresses](https://www.cloudflare.com/ips-v4).

Check from another network that the VM answers nobody else: `python tools/squad_check.py --direct <the VM's address>`.

## Behind a Load Balancer

Skip this when the VM has a public address of its own. The relay counts members and requests per address. Behind a load balancer it sees one
address for everyone, and stops at 32 members and 40 requests a second in total. One of these passes the real address on.

Both need a newer Caddy than Debian and Ubuntu ship (2.6). Install it from [Caddy's own repository](https://caddyserver.com/docs/install#debian-ubuntu-raspbian),
2.8 or later, and check with `caddy version`. In the examples, `10.0.0.5/32` is the load balancer.

**TLS ends on the VM.** The load balancer passes TCP on and sends the PROXY protocol. Add this inside `servers { }`:

```
listener_wrappers {
	proxy_protocol {
		allow 10.0.0.5/32
		fallback_policy reject
	}
	tls
}
```

**TLS ends on the load balancer.** It has to add the player's address to `X-Forwarded-For`. Add this inside `servers { }`:

```
trusted_proxies static 10.0.0.5/32
trusted_proxies_strict
```

and replace the block of the subdomain. Caddy then listens on port 80, open it for the load balancer only:

```
http://relay.example.com {
	request_body {
		max_size 4KB
	}
	reverse_proxy 127.0.0.1:8787 {
		header_up X-Forwarded-For {client_ip}
	}
}
```

Leave out neither `trusted_proxies_strict` nor `header_up`. Without the first one a player can make up an address, without the second one the relay
reads the load balancer's. The way from the load balancer to the VM is not encrypted here, it has to be a private network: the relay key is in
every request.

Keep Caddy on the VM in both cases: the relay believes `X-Forwarded-For` only from its own machine. Never put two running relays behind one load
balancer. Squads are in memory, the members of one squad have to meet on the same relay.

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

`sudo csr-relay-link` shows it on the VM (installed by hand: `cat /etc/csr-relay/relay.key` shows the key). Enter it once in your own CSR under Settings > Kestrel > Squad Uplink.

Your friends don't need the link: **COPY TO PC** on Kestrel's SQUAD tab makes an invite with the uplink in it. They tap PASTE FROM PC, their CSR
asks once and keeps it. Send invites to your group only, never to a public channel.

## Upkeep

| Task | How |
|---|---|
| New version | Copy the new files, run `install.sh` again |
| New key, when an invite got around | `sudo csr-relay-newkey`, see below |
| Turn it off | `systemctl disable --now csr-relay caddy` |
| Look for errors | `journalctl -u csr-relay -u caddy` |

## Lock People Out

```bash
sudo csr-relay-newkey
```

Everyone with the old key is out at once, running squads end. Then:

1. Enter the new link in your own CSR. `sudo csr-relay-link` shows it.
2. Create a squad and send the invite. Your friends' CSR asks whether to replace the uplink, one tap, nothing in Settings.

An old invite can use the server until then. It shows nobody's position: every squad has a new code.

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
