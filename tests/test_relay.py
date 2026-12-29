"""The squad relay's limits: size, rate, squads, and that it forgets."""
import base64
import http.client
import ipaddress
import json
import os
import socket
import sys
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "relay"))
import csr_relay as cr  # noqa: E402

KEY = "test-relay-key-0123456789"
R, D = "a" * 32, base64.b64encode(b"x" * 284).decode()


def mid(i):
    return f"{i:016x}"


class RoomTests(unittest.TestCase):
    def setUp(self):
        self.t = 0.0
        self.r = cr.Rooms(now=lambda: self.t)

    def refused(self, status, *a):
        with self.assertRaises(cr.Refused) as e:
            self.r.swap(*a)
        self.assertEqual(e.exception.status, status)

    def test_forgets(self):
        self.r.swap(R, mid(1), D, "1")
        self.t = 14
        self.assertEqual(self.r.swap(R, mid(2), D, "1"), {mid(1): [14000, D]})
        self.t = 16
        self.assertEqual(self.r.swap(R, mid(3), D, "1"), {mid(2): [2000, D]})
        self.t = 100
        self.r.clean()
        self.assertEqual((self.r.rooms, self.r.buckets), ({}, {}))

    def test_member_rate(self):
        for _ in range(cr.MEMBER_RATE[1]):
            self.r.swap(R, mid(1), D, "1")
        self.refused(429, R, mid(1), D, "1")
        self.t = 1
        self.r.swap(R, mid(1), D, "1")

    def test_full_squad_full_relay_and_one_address(self):
        for i in range(cr.MEMBERS_MAX):
            self.r.swap(R, mid(i), D, "1")
        self.refused(409, R, mid(99), D, "2")
        self.r.swap(R, mid(1), D, "1")          # who is in stays in
        for i in range(cr.IP_MEMBERS_MAX - cr.MEMBERS_MAX):
            self.r.swap(f"{i:032x}", mid(i), D, "1")
        self.refused(429, "f" * 32, mid(1), D, "1")
        for i in range(500, 500 + cr.ROOMS_MAX - len(self.r.rooms)):
            self.r.swap(f"{i:032x}", mid(i), D, f"ip{i}")
        self.refused(503, "f" * 32, mid(1), D, "3")

    def test_address_groups(self):
        self.assertEqual(cr.ip_group("2001:db8:1:2:3::4"), cr.ip_group("2001:db8:1:2:ffff::1"))
        self.assertNotEqual(cr.ip_group("2001:db8:1:2::1"), cr.ip_group("2001:db8:1:3::1"))
        self.assertEqual(cr.ip_group("::ffff:192.0.2.7"), "192.0.2.7")
        self.assertEqual(cr.ip_group("junk"), "?")


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.srv = cr.Server(("127.0.0.1", 0), KEY)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def ask(self, body=None, key=KEY, path="/v1/squad", method="POST", **head):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        body = json.dumps({"r": R, "m": mid(1), "d": D}) if body is None else body
        c.request(method, path, body, {"Authorization": "Bearer " + key, **{k.replace("_", "-"): v for k, v in head.items()}})
        r = c.getresponse()
        return r.status, r.read()

    def test_answers(self):
        self.assertEqual(self.ask(), (200, b'{"m":{}}'))
        self.assertEqual(self.ask(method="GET", path="/health", body=""), (200, b"ok"))
        self.assertEqual(self.ask(method="GET", body="")[0], 404)
        self.assertEqual(self.ask(path="/other")[0], 404)

    def test_wrong_key(self):
        for key in ("", "wrong", KEY + "x", KEY[:-1], "\xe9" * 25):
            self.assertEqual(self.ask(key=key)[0], 403)
        self.assertEqual(self.srv.rooms.rooms, {})

    def test_bad_requests(self):
        ok = {"r": R, "m": mid(1), "d": D}
        for change in ({"r": "A" * 32}, {"r": R + "a"}, {"m": "1"}, {"m": None}, {"d": None}, {"d": ""}, {"d": "%%%"}, {"d": 5},
                       {"d": base64.b64encode(b"x" * 1201).decode()}):
            self.assertEqual(self.ask(json.dumps(dict(ok, **change)))[0], 400, change)
        for body in ("", "[]", "nope", "[" * 1000, "null"):
            self.assertEqual(self.ask(body)[0], 400, body)
        self.assertEqual(self.ask("x" * 2049)[0], 413)
        self.assertEqual(self.srv.rooms.rooms, {})

    def test_rate_counts_the_real_address_behind_the_web_server(self):
        self.srv.rooms.now = lambda: 0.0
        for _ in range(cr.IP_RATE[1]):
            self.ask(key="wrong", X_Forwarded_For="198.51.100.1, 192.0.2.5")
        self.assertEqual(self.ask(X_Forwarded_For="198.51.100.9, 192.0.2.5")[0], 429)
        self.assertEqual(self.ask(X_Forwarded_For="192.0.2.6")[0], 200)

    def test_a_refused_body_is_not_read_as_the_next_request(self):
        s = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        self.addCleanup(s.close)
        inner = b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n"
        s.sendall(b"POST /v1/squad HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % len(inner) + inner)
        got = b""
        try:
            while part := s.recv(4096):
                got += part
        except ConnectionError:
            pass
        self.assertEqual(got.count(b"HTTP/1.1 "), 1)
        self.assertTrue(got.startswith(b"HTTP/1.1 403"))

    def test_short_key_is_refused(self):
        with self.assertRaises(ValueError):
            cr.Server(("127.0.0.1", 0), "short")


class InstallTests(unittest.TestCase):
    def test_the_script_and_the_guide_write_the_same_files(self):
        here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "relay")
        with open(os.path.join(here, "install.sh"), encoding="utf-8", newline="") as f:
            sh = f.read()
        with open(os.path.join(here, "README.md"), encoding="utf-8") as f:
            guide = f.read()
        self.assertNotIn("\r", sh)
        self.assertIn(sh.split("<<'UNIT'\n")[1].split("UNIT\n")[0], guide)
        self.assertIn(sh.split("<<CADDY\n")[1].split("CADDY\n")[0].split("\n", 1)[1].replace("$host", "relay.example.com"), guide)

    def test_behind_cloudflare_only_it_gets_in_and_names_the_player(self):
        here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "relay")
        with open(os.path.join(here, "install.sh"), encoding="utf-8") as f:
            conf = f.read().split("<<CADDYCF\n")[1].split("CADDYCF\n")[0]
        only = next(line for line in conf.splitlines() if "not remote_ip" in line)
        self.assertEqual(len(only.split("remote_ip ")[1].split()), 17)         # Cloudflare's 15 and this VM itself
        for part in only.split("remote_ip ")[1].split():
            ipaddress.ip_network(part)
        self.assertIn("abort @stranger", conf)
        self.assertIn("header_up X-Forwarded-For {header.CF-Connecting-IP}", conf)


if __name__ == "__main__":
    unittest.main()
