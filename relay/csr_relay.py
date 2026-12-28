#!/usr/bin/env python3
"""The squad relay: passes sealed positions between the members of a squad. Runs on a small Linux server, see README.md.

It can't read what it passes on. Everything is in memory, nothing goes to disk, a position is gone after KEEP_S.
Python's standard library only. It speaks plain HTTP on 127.0.0.1, a web server with a certificate stands in front.

POST /v1/squad   Authorization: Bearer <relay key>
  {"r": squad id (32 hex), "m": member id (16 hex), "d": sealed position (base64)}
  -> {"m": {member id: [age in ms, sealed position]}}, everyone else in the squad
GET /health answers "ok"."""
import argparse
import base64
import binascii
import hmac
import http.server
import ipaddress
import json
import os
import re
import socket
import sys
import threading
import time

KEEP_S = 15             # a position is forgotten after this
BODY_MAX = 2048         # bytes of one request
SEAL_MAX = 1200          # bytes of one sealed position
MEMBERS_MAX = 16        # in one squad
ROOMS_MAX = 200
IP_MEMBERS_MAX = 32     # members from one address
IP_RATE = (40, 80)      # requests per second and burst, one address
MEMBER_RATE = (3, 6)    # the same, one member
THREADS_MAX = 256
KEY_MIN = 20
ROOM_RE = re.compile(r"[0-9a-f]{32}")
MEMBER_RE = re.compile(r"[0-9a-f]{16}")


class Refused(Exception):
    def __init__(self, status):
        super().__init__(status)
        self.status = status


def ip_group(text):
    """One home counts as one: an IPv4 address, or the first 64 bits of an IPv6 one."""
    try:
        ip = ipaddress.ip_address((text or "").strip())
    except ValueError:
        return "?"
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return str(ip) if ip.version == 4 else str(ipaddress.ip_network((ip, 64), strict=False).network_address)


class Rooms:
    """Who is in which squad, with their last sealed position."""

    def __init__(self, now=time.monotonic):
        self.now = now
        self.lock = threading.Lock()
        self.rooms = {}         # room: {member: [t, sealed, ip]}
        self.buckets = {}       # who: [tokens, t]
        self.swept = now()

    def _allow(self, who, rate, t):
        per_s, burst = rate
        left, last = self.buckets.get(who, (burst, t))
        left = min(burst, left + (t - last) * per_s)
        ok = left >= 1
        self.buckets[who] = (left - 1 if ok else left, t)
        return ok

    def sweep(self, t=None):
        t = self.now() if t is None else t
        self.swept = t
        for r in list(self.rooms):
            room = self.rooms[r]
            for m in [m for m, v in room.items() if t - v[0] > KEEP_S]:
                del room[m]
            if not room:
                del self.rooms[r]
        for who in [w for w, v in self.buckets.items() if t - v[1] > 60]:
            del self.buckets[who]

    def clean(self):
        with self.lock:
            self.sweep()

    def knock(self, ip):
        """Counts every request of an address, also the wrong ones."""
        with self.lock:
            if not self._allow(("ip", ip), IP_RATE, self.now()):
                raise Refused(429)

    def swap(self, r, m, sealed, ip):
        """Leave a position and take everyone else's."""
        with self.lock:
            t = self.now()
            if t - self.swept > 1:
                self.sweep(t)
            room = self.rooms.get(r)
            if room is None or m not in room:
                if room is None and len(self.rooms) >= ROOMS_MAX:
                    raise Refused(503)
                if room is not None and len(room) >= MEMBERS_MAX:
                    raise Refused(409)
                if sum(v[2] == ip for q in self.rooms.values() for v in q.values()) >= IP_MEMBERS_MAX:
                    raise Refused(429)
            if not self._allow((r, m), MEMBER_RATE, t):
                raise Refused(429)
            room = self.rooms.setdefault(r, {})
            room[m] = [t, sealed, ip]
            return {k: [int((t - v[0]) * 1000), v[1]] for k, v in room.items() if k != m and t - v[0] <= KEEP_S}


def read_request(raw):
    try:
        q = json.loads(raw)
        r, m, d = q["r"], q["m"], q["d"]
        if not (isinstance(r, str) and ROOM_RE.fullmatch(r) and isinstance(m, str) and MEMBER_RE.fullmatch(m)):
            raise ValueError
        if not isinstance(d, str) or not 0 < len(base64.b64decode(d, validate=True)) <= SEAL_MAX:
            raise ValueError
    except (ValueError, KeyError, TypeError, binascii.Error, RecursionError):
        raise Refused(400) from None
    return r, m, d


def make_handler(rooms, key):
    want = ("Bearer " + key).encode()

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "relay"
        sys_version = ""
        timeout = 20
        disable_nagle_algorithm = True

        def log_message(self, *a):
            pass                # no addresses, no times

        def _ip(self):
            peer = self.client_address[0]
            if peer in ("127.0.0.1", "::1"):        # the web server in front names the real one, last in the list
                peer = (self.headers.get("X-Forwarded-For") or peer).split(",")[-1]
            return ip_group(peer)

        def _send(self, status, body, kind="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if status != 200:
                self.close_connection = True        # an unread body must not become the next request
                self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, b"ok", "text/plain")
            else:
                self._send(404, b"{}")

        def _body(self):
            """(body, None) or (None, why it's refused). Read before anything is refused: closing a connection with
            unread bytes can throw away the answer too."""
            size = self.headers.get("Content-Length") or ""
            if self.headers.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,6}", size):
                return None, 411
            raw = self.rfile.read(min(int(size), 8 * BODY_MAX))
            return (raw, None) if int(size) <= BODY_MAX else (None, 413)

        def do_POST(self):
            raw, bad = self._body()
            try:
                ip = self._ip()
                rooms.knock(ip)
                if not hmac.compare_digest((self.headers.get("Authorization") or "").encode("latin-1", "replace"), want):
                    raise Refused(403)
                if self.path != "/v1/squad":
                    raise Refused(404)
                if bad:
                    raise Refused(bad)
                r, m, d = read_request(raw)
                out = rooms.swap(r, m, d, ip)
            except Refused as e:
                return self._send(e.status, b"{}")
            self._send(200, json.dumps({"m": out}, separators=(",", ":")).encode())

    return Handler


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64
    # Windows lets two servers share a port with this on. Linux needs it for a quick restart
    allow_reuse_address = os.name != "nt"

    def __init__(self, addr, key, rooms=None):
        if len(key) < KEY_MIN:
            raise ValueError(f"The relay key needs {KEY_MIN} characters or more.")
        self.rooms = rooms or Rooms()
        self.slots = threading.BoundedSemaphore(THREADS_MAX)
        self.stopped = threading.Event()
        super().__init__(addr, make_handler(self.rooms, key))
        threading.Thread(target=self._sweeper, daemon=True).start()

    def _sweeper(self):
        while not self.stopped.wait(2):         # an idle relay forgets too
            self.rooms.clean()

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        # a line without the address. A closed connection is no error
        e = sys.exc_info()[1]
        if not isinstance(e, (ConnectionError, socket.timeout)):
            print("error:", type(e).__name__, file=sys.stderr, flush=True)

    def server_close(self):
        self.stopped.set()
        super().server_close()


def read_key():
    path = os.environ.get("CSR_RELAY_KEY_FILE")
    if not path and os.environ.get("CREDENTIALS_DIRECTORY"):
        path = os.path.join(os.environ["CREDENTIALS_DIRECTORY"], "relay.key")
    if not path:
        sys.exit("Set CSR_RELAY_KEY_FILE to the file with the relay key.")
    with open(path, encoding="ascii") as f:
        return f.read().strip()


def main():
    p = argparse.ArgumentParser(description="Squad relay for CSR")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8787)
    a = p.parse_args()
    try:
        srv = Server((a.host, a.port), read_key())
    except ValueError as e:
        sys.exit(str(e))
    print(f"relay on {a.host}:{srv.server_address[1]}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
