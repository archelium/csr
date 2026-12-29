"""Checks a finished relay over the internet with a few made-up members.

    python tools/squad_check.py relay.example.com        what everyone can see: answer, certificate, what is refused. No key needed
    python tools/squad_check.py                          asks for the link, typed or pasted hidden, then three members for 20 s
    python tools/squad_check.py --direct 203.0.113.7      whether the VM behind a proxy can be reached past it
    python tools/squad_check.py --restart                the same, and waits while you restart the relay

The link stays in memory. Nothing printed has the address or the key in it. Never more than four connections."""
import argparse
import getpass
import http.client
import json
import os
import socket
import ssl
import statistics
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import sc_squad  # noqa: E402
from squad_sim import Walk  # noqa: E402

BAD = []


def say(ok, what, more=""):
    print(f"{'ok  ' if ok else 'BAD '} {what}{': ' + str(more) if more != '' else ''}", flush=True)
    if not ok:
        BAD.append(what)


def ask(tls, host, port, method, path, body=None, head=None):
    c = http.client.HTTPSConnection(host, port, timeout=8, context=ssl.create_default_context()) if tls else http.client.HTTPConnection(host, port, timeout=8)
    try:
        c.request(method, path, body, head or {})
        r = c.getresponse()
        return r.status, r.read(200)
    finally:
        c.close()


def public(tls, host, port):
    """What a stranger gets."""
    try:
        t = time.monotonic()
        got = ask(tls, host, port, "GET", "/health")
        say(got == (200, b"ok"), "answers", f"{got[0]}, {(time.monotonic() - t) * 1000:.0f} ms with a new connection")
    except ssl.SSLCertVerificationError as e:
        return say(False, "certificate", e.verify_message)
    except OSError as e:
        return say(False, "answers", type(e).__name__)
    if tls:
        with socket.create_connection((host, port or 443), 8) as s, ssl.create_default_context().wrap_socket(s, server_hostname=host) as w:
            days = (ssl.cert_time_to_seconds(w.getpeercert()["notAfter"]) - time.time()) / 86400
            say(days > 14, "certificate", f"{days:.0f} days left, {w.version()}")
        try:
            socket.create_connection((host, 8787), 4).close()
            say(False, "the relay's own port is closed")
        except OSError:
            say(True, "the relay's own port is closed")
    head = {"Content-Type": "application/json", "User-Agent": "CSR-Squad"}
    got = ask(tls, host, port, "POST", "/v1/squad", "{}", head)
    say(got == (403, b"{}"), "no key is refused, by the relay itself", "" if got == (403, b"{}") else f"{got[0]}, something in between answers")
    say(ask(tls, host, port, "POST", "/v1/squad", "{}", {**head, "Authorization": "Bearer " + "x" * 32})[0] == 403, "a wrong key is refused")
    say(ask(tls, host, port, "GET", "/")[0] == 404, "nothing else is there")
    try:
        got = ask(tls, host, port, "POST", "/v1/squad", "x" * 6000, head)[0]
    except OSError:
        got = 413       # closed while we were still sending
    say(got in (403, 413, 502), "a large request is refused")       # Caddy 2.6 cuts it off and says 502


def direct(ip):
    """Behind a proxy the VM itself must not talk to anyone else."""
    ctx = ssl._create_unverified_context()      # it is about whether anything answers at all, nothing is sent
    try:
        with socket.create_connection((ip, 443), 6) as s, ctx.wrap_socket(s) as w:
            w.sendall(b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n")
            got = w.recv(200)
        say(not got, "the VM answers only the proxy", "it answered us" if got else "")
    except OSError as e:
        say(True, "the VM answers only the proxy", type(e).__name__)


def squad(link, a):
    tls, host, port, key = sc_squad.parse_link(link)
    code = sc_squad.new_code()
    walks = [Walk(i, i) for i in range(3)]
    qs = [sc_squad.Squad(link, code, w) for w in walks]
    names, waits, seen, trips, errors = {w.name: w for w in walks}, [], set(), [], set()
    for q in qs:
        q.start()
    try:
        time.sleep(3)
        t0 = time.monotonic()
        say(all(len(q.state()["members"]) == 2 for q in qs), "three members see each other")
        while time.monotonic() - t0 < a.seconds:
            for i, q in enumerate(qs):
                for m in q.state()["members"]:
                    made = names[m["name"]].made.get((m["x"], m["y"]))
                    if made and made > t0 and (i, m["name"], made) not in seen:
                        seen.add((i, m["name"], made))
                        waits.append(time.monotonic() - made)
            trips += [q.trip for q in qs if q.trip]
            errors |= {q.error for q in qs if q.error}
            time.sleep(.02)
        say(not errors, "no errors", ", ".join(sorted(errors)))
        if waits:
            say(sorted(waits)[int(len(waits) * .95)] < 3, "position to the others", f"middle {statistics.median(waits):.2f} s, 95 % {sorted(waits)[int(len(waits) * .95)]:.2f} s, most {max(waits):.2f} s")
        trips = trips or [0]
        say(statistics.median(trips) < .5, "one exchange", f"middle {statistics.median(trips) * 1000:.0f} ms, most {max(trips) * 1000:.0f} ms")
        got = quick(tls, host, port, key)
        say(429 in got and 200 in got, "a member that asks too often is slowed down", " ".join(map(str, got)))
        if a.restart:
            # a restart takes less than a second, often nobody is asking just then. So: how long was anyone without the others
            t0, worst, since, done = time.monotonic(), 0, None, threading.Event()
            print("     Restart the relay now: sudo systemctl restart csr-relay", flush=True)
            threading.Thread(target=lambda: (input("     Then press Enter here. "), done.set()), daemon=True).start()
            end = t0 + 300
            while time.monotonic() < end:
                if done.is_set() and end > time.monotonic() + 8:
                    end = time.monotonic() + 8
                t = time.monotonic()
                if any(q.error for q in qs) or not all(len(q.state()["members"]) == 2 for q in qs):
                    since = since or t
                    worst = max(worst, t - since)
                else:
                    since = None
                time.sleep(.05)
            say(done.is_set() and since is None, "back by itself after the restart", f"{worst:.1f} s without the others" if worst else "nobody noticed it")
        qs[0].leave(wait=3)
        time.sleep(2.5)
        say(all(len(q.state()["members"]) == 1 for q in qs[1:]), "who leaves is gone at once")
    finally:
        for q in qs:
            q.leave(wait=2)


def quick(tls, host, port, key, n=20):
    """One member asks n times as fast as it can, over one connection: with a new one each time it would be too slow to be too fast."""
    body = json.dumps({"r": "0" * 32, "m": "0" * 16, "d": "AAAA"})
    head = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "CSR-Squad"}
    c = http.client.HTTPSConnection(host, port, timeout=8, context=ssl.create_default_context()) if tls else http.client.HTTPConnection(host, port, timeout=8)
    got = []
    try:
        for _ in range(n):
            c.request("POST", "/v1/squad", body, head)
            a = c.getresponse()
            a.read()
            got.append(a.status)
    finally:
        c.close()
    return got


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("host", nargs="?")
    p.add_argument("--direct", metavar="IP")
    p.add_argument("--restart", action="store_true")
    p.add_argument("--seconds", type=float, default=20)
    a = p.parse_args()
    if a.direct:
        direct(a.direct)
    elif a.host:
        public(True, a.host.removeprefix("https://").split("/")[0].split("#")[0], None)
    else:
        link = getpass.getpass("Relay link, stays hidden: ").strip()
        at = sc_squad.parse_link(link)
        if not at:
            sys.exit("That's not a relay link. It looks like https://host#key.")
        public(*at[:3])
        if not BAD:
            squad(link, a)
    print("All good." if not BAD else f"{len(BAD)} to look at.")
    return bool(BAD)


if __name__ == "__main__":
    sys.exit(main())
