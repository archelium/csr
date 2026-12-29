"""Checks a finished relay over the internet with a few made-up members.

    python tools/squad_check.py relay.example.com        what everyone can see: answer, certificate, what is refused. No key needed
    python tools/squad_check.py                          asks for the link, typed or pasted hidden, then three members for 20 s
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
        old = ssl.create_default_context()
        try:
            old.minimum_version, old.maximum_version = ssl.TLSVersion.TLSv1, ssl.TLSVersion.TLSv1_1
            with socket.create_connection((host, port or 443), 8) as s, old.wrap_socket(s, server_hostname=host):
                say(False, "old encryption is refused")
        except (OSError, ValueError):
            say(True, "old encryption is refused")
        try:
            socket.create_connection((host, 8787), 4).close()
            say(False, "the relay's own port is closed")
        except OSError:
            say(True, "the relay's own port is closed")
    head = {"Content-Type": "application/json"}
    say(ask(tls, host, port, "POST", "/v1/squad", "{}", head)[0] == 403, "no key is refused")
    say(ask(tls, host, port, "POST", "/v1/squad", "{}", {**head, "Authorization": "Bearer " + "x" * 32})[0] == 403, "a wrong key is refused")
    say(ask(tls, host, port, "GET", "/")[0] == 404, "nothing else is there")
    try:
        got = ask(tls, host, port, "POST", "/v1/squad", "x" * 6000, head)[0]
    except OSError:
        got = 413       # closed while we were still sending
    say(got in (403, 413), "a large request is refused")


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
        got = [json_post(tls, host, port, key) for _ in range(10)]
        say(429 in got and 200 in got, "a member that asks too often is slowed down", " ".join(map(str, got)))
        if a.restart:
            print("     Restart the relay now: sudo systemctl restart csr-relay", flush=True)
            end, gone = time.monotonic() + 120, None
            while time.monotonic() < end:
                off = any(q.error for q in qs)
                if off and gone is None:
                    gone = time.monotonic()
                if gone and not off and all(len(q.state()["members"]) == 2 for q in qs):
                    break
                time.sleep(.05)
            say(gone is not None and time.monotonic() < end, "back by itself after the restart", f"{time.monotonic() - gone:.1f} s" if gone else "no break seen")
        qs[0].leave(wait=3)
        time.sleep(2.5)
        say(all(len(q.state()["members"]) == 1 for q in qs[1:]), "who leaves is gone at once")
    finally:
        for q in qs:
            q.leave(wait=2)


def json_post(tls, host, port, key, room="0" * 32, me="0" * 16):
    body = json.dumps({"r": room, "m": me, "d": "AAAA"})
    return ask(tls, host, port, "POST", "/v1/squad", body, {"Authorization": "Bearer " + key, "Content-Type": "application/json"})[0]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("host", nargs="?")
    p.add_argument("--restart", action="store_true")
    p.add_argument("--seconds", type=float, default=20)
    a = p.parse_args()
    if a.host:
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
