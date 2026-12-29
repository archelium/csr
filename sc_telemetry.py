"""Star Citizen game-telemetry stream: protobuf decode, schema from the exe, gRPC client.

Stdlib only. The game serves sc.game.telemetry.v1.GameTelemetryService on 127.0.0.1:2942
(cleartext HTTP/2) when Game Telemetry is on (5.0: the Options toggle or
`server.game.telemetry.enabled = 1`; 1.0: `grpc.client.server.enabled = true`). From 5.0
every call sends the passphrase from the game profile as `authorization: Bearer <passphrase>`.

Field names come from the FileDescriptorProtos compiled into StarCitizen.exe, so a patch
that adds or renumbers fields needs no code change here.
"""
import errno
import glob
import gzip
import hashlib
import html
import json
import mmap
import os
import re
import socket
import struct
import sys
import threading
import time
import zlib
from collections import deque
from datetime import datetime, timedelta, timezone

import sc_servers

PKG = "sc.game.telemetry.v1"
STREAM_PATH = f"/{PKG}.GameTelemetryService/TelemetryStream"
RESP_TYPE = PKG + ".TelemetryStreamResponse"
HOST = "127.0.0.1"
PORT = 2942


# --- protobuf wire format ---------------------------------------------------------

def _varint(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 0x7F) << s
        s += 7
        if c < 0x80:
            return r, i


def wire_fields(b):
    """(field_no, wire_type, value) for each field in a serialized message."""
    i, n = 0, len(b)
    while i < n:
        key, i = _varint(b, i)
        f, w = key >> 3, key & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 1:
            v, i = b[i:i + 8], i + 8
        elif w == 2:
            ln, i = _varint(b, i)
            v, i = b[i:i + ln], i + ln
        elif w == 5:
            v, i = b[i:i + 4], i + 4
        else:
            raise ValueError(f"wire type {w}")
        yield f, w, v


# --- schema from the exe ----------------------------------------------------------

T_DOUBLE, T_FLOAT, T_INT64, T_UINT64, T_INT32 = 1, 2, 3, 4, 5
T_BOOL, T_STRING, T_MESSAGE, T_BYTES, T_UINT32, T_ENUM = 8, 9, 11, 12, 13, 14
T_SINT32, T_SINT64 = 17, 18
T_FIXED64, T_FIXED32, T_SFIXED32, T_SFIXED64 = 6, 7, 15, 16
TYPE_NAMES = {1: "double", 2: "float", 3: "int64", 4: "uint64", 5: "int32", 8: "bool",
              9: "string", 11: "msg", 12: "bytes", 13: "uint32", 14: "enum",
              17: "sint32", 18: "sint64",
              6: "fixed64", 7: "fixed32", 15: "sfixed32", 16: "sfixed64"}


def find_exe():
    for drive in ("C:", "D:", "E:", "F:"):
        for chan in ("LIVE", "PTU", "TECH-PREVIEW"):
            p = rf"{drive}\Program Files\Roberts Space Industries\StarCitizen\{chan}\Bin64\StarCitizen.exe"
            if os.path.isfile(p):
                return p
    return None


def descriptor_blobs(exe_path, match=b"telemetry"):
    """Serialized FileDescriptorProtos in the exe whose file name contains `match`.

    Only the game's own protos (sc/game/telemetry/) are kept, the exe also carries
    opentelemetry protos."""
    with open(exe_path, "rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as m:
        out = []
        for x in re.finditer(rb"\x0a([\x05-\x7f])([ -~]*" + match + rb"[ -~]*\.proto)", m):
            if len(x.group(2)) != x.group(1)[0]:
                continue
            if not x.group(2).startswith(b"sc/game/telemetry/"):
                continue
            b = bytes(m[x.start():x.start() + 200000])
            i = 0
            try:   # walk top-level fields until one is not a plausible FileDescriptorProto field
                while i < len(b):
                    key, j = _varint(b, i)
                    f, w = key >> 3, key & 7
                    if f == 0 or f > 12 or w not in (0, 2):
                        break
                    if w == 0:
                        _, j = _varint(b, j)
                    else:
                        ln, j = _varint(b, j)
                        j += ln
                    if j > len(b):
                        break
                    i = j
            except IndexError:
                pass
            out.append((x.group(2).decode(), b[:i]))
        return out


class Schema:
    def __init__(self):
        self.messages = {}   # full name -> {field_no: (name, type, type_name, repeated)}
        self.enums = {}      # full name -> {number: short value name}
        self.services = {}   # full name -> [(rpc, in, out, server_streaming)]
        self.files = []
        self.hash = ""

    @classmethod
    def from_blobs(cls, blobs):
        s = cls()
        sha = hashlib.sha1()
        for fname, blob in blobs:
            s.files.append(fname)
            s._file(blob)
            sha.update(blob)
        s.hash = sha.hexdigest()[:12]
        return s

    @classmethod
    def from_exe(cls, exe_path):
        return cls.from_blobs(descriptor_blobs(exe_path))

    def to_json(self):
        return {
            "hash": self.hash,
            "files": list(self.files),
            "messages": {n: {str(no): list(spec) for no, spec in t.items()} for n, t in self.messages.items()},
            "enums": {n: {str(k): v for k, v in e.items()} for n, e in self.enums.items()},
            "services": {n: [list(r) for r in rpcs] for n, rpcs in self.services.items()},
        }

    @classmethod
    def from_json(cls, d):
        s = cls()
        s.hash = d.get("hash", "")
        s.files = list(d.get("files", []))
        s.messages = {n: {int(no): tuple(spec) for no, spec in t.items()} for n, t in d["messages"].items()}
        s.enums = {n: {int(k): v for k, v in e.items()} for n, e in d["enums"].items()}
        s.services = {n: [tuple(r) for r in rpcs] for n, rpcs in d["services"].items()}
        return s

    def _file(self, b):
        fields = list(wire_fields(b))
        pkg = next((v.decode() for f, _, v in fields if f == 2), "")
        for f, _, v in fields:
            if f == 4:
                self._message(v, pkg)
            elif f == 5:
                self._enum(v, pkg)
            elif f == 6:
                self._service(v, pkg)

    def _message(self, b, scope):
        fields = list(wire_fields(b))
        name = scope + "." + next(v.decode() for f, _, v in fields if f == 1)
        table = self.messages.setdefault(name, {})
        for f, _, v in fields:
            if f == 2:
                d = {ff: vv for ff, _, vv in wire_fields(v)}
                table[d[3]] = (d[1].decode(), d.get(5), d.get(6, b"").decode().lstrip("."),
                               d.get(4) == 3)
            elif f == 3:
                self._message(v, name)
            elif f == 4:
                self._enum(v, name)

    def _enum(self, b, scope):
        fields = list(wire_fields(b))
        name = scope + "." + next(v.decode() for f, _, v in fields if f == 1)
        vals = {}
        for f, _, v in fields:
            if f == 2:
                d = {ff: vv for ff, _, vv in wire_fields(v)}
                vals[d.get(2, 0)] = d[1].decode()
        # ANNUNCIATOR_STATE_MAJOR_ON -> MAJOR_ON
        prefix = os.path.commonprefix([n for n in vals.values()])
        prefix = prefix[:prefix.rfind("_") + 1] if len(vals) > 1 else ""
        self.enums[name] = {k: v[len(prefix):] for k, v in vals.items()}

    def _service(self, b, scope):
        fields = list(wire_fields(b))
        name = scope + "." + next(v.decode() for f, _, v in fields if f == 1)
        rpcs = []
        for f, _, v in fields:
            if f == 2:
                d = {ff: vv for ff, _, vv in wire_fields(v)}
                rpcs.append((d[1].decode(), d[2].decode().lstrip("."), d[3].decode().lstrip("."),
                             bool(d.get(6))))
        self.services[name] = rpcs

    def dump(self, out=sys.stdout):
        for name in sorted(self.services):
            out.write(f"service {name}\n")
            for rpc, i, o, st in self.services[name]:
                out.write(f"  rpc {rpc}({i}) -> {'stream ' if st else ''}{o}\n")
        for name in sorted(self.messages):
            out.write(f"message {name}\n")
            for no, (fname, t, tn, rep) in sorted(self.messages[name].items()):
                kind = tn.replace(PKG + ".", "") or TYPE_NAMES.get(t, t)
                out.write(f"  {no:>3} {fname}: {'repeated ' if rep else ''}{kind}\n")
        for name in sorted(self.enums):
            vals = ", ".join(f"{v}={k}" for k, v in sorted(self.enums[name].items()))
            out.write(f"enum {name}: {vals}\n")

    def decode(self, type_name, b):
        table = self.messages.get(type_name, {})
        out = {}
        for f, w, v in wire_fields(b):
            spec = table.get(f)
            if spec is None:
                out.setdefault("_unknown", []).append(f)
                continue
            name, t, tn, rep = spec
            if rep and w == 2 and t not in (T_STRING, T_BYTES, T_MESSAGE):
                vals = self._packed(t, tn, v)
            else:
                vals = [self._scalar(t, tn, w, v)]
            if rep:
                out.setdefault(name, []).extend(vals)
            else:
                out[name] = vals[-1]
        return out

    def _packed(self, t, tn, b):
        if t in (T_FLOAT,):
            return [round(x, 4) for x in struct.unpack(f"<{len(b) // 4}f", b)]
        if t in (T_DOUBLE,):
            return [round(x, 4) for x in struct.unpack(f"<{len(b) // 8}d", b)]
        if t in (T_FIXED32, T_SFIXED32):
            code = "<i" if t == T_SFIXED32 else "<I"
            return [struct.unpack(code, b[i:i + 4])[0] for i in range(0, len(b) - 3, 4)]
        if t in (T_FIXED64, T_SFIXED64):
            code = "<q" if t == T_SFIXED64 else "<Q"
            return [struct.unpack(code, b[i:i + 8])[0] for i in range(0, len(b) - 7, 8)]
        vals, i = [], 0
        while i < len(b):
            v, i = _varint(b, i)
            vals.append(self._scalar(t, tn, 0, v))
        return vals

    def _scalar(self, t, tn, w, v):
        if t == T_MESSAGE:
            return self.decode(tn, v)
        if t == T_STRING:
            return v.decode("utf-8", "replace")
        if t == T_BYTES:
            return v.hex()
        if t == T_FLOAT:
            return round(struct.unpack("<f", v)[0], 4)
        if t == T_DOUBLE:
            return round(struct.unpack("<d", v)[0], 4)
        if t in (T_FIXED32, T_SFIXED32):
            return struct.unpack("<i" if t == T_SFIXED32 else "<I", v)[0]
        if t in (T_FIXED64, T_SFIXED64):
            return struct.unpack("<q" if t == T_SFIXED64 else "<Q", v)[0]
        if t == T_BOOL:
            return bool(v)
        if t == T_ENUM:
            return self.enums.get(tn, {}).get(v, v)
        if t in (T_INT32, T_INT64) and v >= 1 << 63:
            return v - (1 << 64)
        if t in (T_SINT32, T_SINT64):
            return (v >> 1) ^ -(v & 1)
        return v


def load_schema(exe_path, cache_dir, channel):
    """Schema from the exe, cached in <cache_dir>/schema-<channel>.json keyed by exe size and mtime.
    Exe unreadable or without telemetry blobs: the cached schema if any, else None."""
    cache = os.path.join(cache_dir, f"schema-{channel}.json")
    saved = None
    try:
        with open(cache, encoding="utf-8") as fh:
            saved = json.load(fh)
        Schema.from_json(saved["schema"])
    except (OSError, ValueError, KeyError, TypeError):
        saved = None
    try:
        st = os.stat(exe_path)
        key = {"size": st.st_size, "mtime": int(st.st_mtime)}
    except OSError:
        key = None
    if saved and key and saved.get("size") == key["size"] and saved.get("mtime") == key["mtime"]:
        return Schema.from_json(saved["schema"])
    if key:
        try:
            blobs = descriptor_blobs(exe_path)
        except (OSError, ValueError):
            blobs = []
        if blobs:
            s = Schema.from_blobs(blobs)
            try:
                os.makedirs(cache_dir, exist_ok=True)
                tmp = cache + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump({**key, "schema": s.to_json()}, fh)
                os.replace(tmp, cache)
            except OSError:
                pass
            return s
    return Schema.from_json(saved["schema"]) if saved else None


# --- minimal gRPC client over cleartext HTTP/2 ------------------------------------

DATA, HEADERS, RST_STREAM, SETTINGS, PING, GOAWAY, WINDOW_UPDATE = 0, 1, 3, 4, 6, 7, 8
F_END_STREAM, F_ACK, F_END_HEADERS, F_PADDED, F_PRIORITY = 0x1, 0x1, 0x4, 0x8, 0x20
BIG_WINDOW = (1 << 31) - 1


def _frame(ftype, flags, stream, payload=b""):
    return struct.pack(">I", len(payload))[1:] + bytes([ftype, flags]) + struct.pack(">I", stream) + payload


def _hpack_int(value, prefix_bits, first):
    cap = (1 << prefix_bits) - 1
    if value < cap:
        return bytes([first | value])
    out = [first | cap]
    value -= cap
    while value >= 128:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def _hpack_str(s):
    b = s.encode()
    return _hpack_int(len(b), 7, 0) + b


def _request_headers(authority, path, passphrase=None):
    # Literal header fields without indexing, no Huffman. Static-table names where they exist.
    h = bytes([0x83, 0x86])                       # :method POST, :scheme http
    h += _hpack_int(4, 4, 0) + _hpack_str(path)   # :path
    h += _hpack_int(1, 4, 0) + _hpack_str(authority)
    h += _hpack_int(31, 4, 0) + _hpack_str("application/grpc")
    for k, v in (("te", "trailers"), ("user-agent", "csr-telemetry")):
        h += b"\x00" + _hpack_str(k) + _hpack_str(v)
    if passphrase:                                # 5.0: every call carries the passphrase
        h += b"\x00" + _hpack_str("authorization") + _hpack_str("Bearer " + passphrase)
    return h


_PROFILE_ATTR_RE = re.compile(r'<Attr\s+name="(GameTelemetry\w+)"\s+value="([^"]*)"')


def _profile_file(channel_dir):
    """The newest USER/client/*/Profiles/*/attributes.xml of a channel, or None."""
    paths = glob.glob(os.path.join(channel_dir, "USER", "client", "*", "Profiles", "*", "attributes.xml"))
    best = None
    for p in paths:
        try:
            mt = os.path.getmtime(p)
        except OSError:
            continue
        if best is None or mt > best[0]:
            best = (mt, p)
    return best[1] if best else None


def read_profile(channel_dir):
    """The game's own telemetry options (Options > Comms, FOIP, VR & Head Tracking), from
    the profile's attributes.xml: {"enabled", "actions"} as bools (None without a profile,
    False when the game left the switch out, which it does for off) and "passphrase"
    (None when empty). The game makes the passphrase
    the first time Game Telemetry is turned on."""
    out = {"enabled": None, "actions": None, "passphrase": None}
    path = _profile_file(channel_dir) if channel_dir else None
    if not path:
        return out
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            attrs = dict(_PROFILE_ATTR_RE.findall(fh.read()))
    except OSError:
        return out
    # the game only writes options that aren't at their default: a missing switch is off
    out["enabled"] = attrs.get("GameTelemetryEnabled", "0").strip() == "1"
    out["actions"] = attrs.get("GameTelemetryTriggerActions", "0").strip() == "1"
    out["passphrase"] = html.unescape(attrs.get("GameTelemetryPassphrase", "")).strip() or None
    return out


def read_passphrase(channel_dir):
    """The passphrase the game expects: the one in its profile, else
    server.game.telemetry.passphrase from the channel's user.cfg, else None."""
    if not channel_dir:
        return None
    pp = read_profile(channel_dir)["passphrase"]
    if pp:
        return pp
    try:
        with open(os.path.join(channel_dir, "user.cfg"), encoding="utf-8-sig", errors="replace") as fh:
            for ln in fh:
                m = re.match(r"^\s*server\.game\.telemetry\.passphrase\s*=\s*(\S.*?)\s*$", ln, re.I)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return None


# gRPC status codes the game answers with when it won't stream: 16 UNAUTHENTICATED
# (missing or wrong passphrase), 14 UNAVAILABLE (no passphrase yet, Game Telemetry off).
REFUSED_CODES = (14, 16)


def grpc_status(trailers):
    """The grpc-status number in a raw trailers block, or None. The game sends it as
    plain HPACK text."""
    m = re.search(rb"grpc-status.(\d+)", trailers or b"")
    return int(m.group(1)) if m else None


class GrpcStatusError(ConnectionError):
    """The game ended the call with a gRPC status."""

    def __init__(self, code, text):
        super().__init__(f"stream ended by server, grpc-status {code}, trailers: {text!r}")
        self.code = code
        self.refused = code in REFUSED_CODES


TRIGGER_PATH = f"/{PKG}.GameTelemetryService/TriggerGameAction"
TRIGGER_STATUS = {0: "UNSPECIFIED", 1: "OK", 2: "UNKNOWN_ACTION", 3: "MAP_INACTIVE", 4: "RATE_LIMITED",
                  5: "FAILED", 6: "HOLD_NOT_ALLOWED", 7: "FILTERED"}


def _uvarint(n):
    out = bytearray()
    while True:
        b, n = n & 0x7F, n >> 7
        out.append(b | 0x80 if n else b)
        if not n:
            return bytes(out)


def trigger_request(name, hold_ms=0):
    """TriggerGameActionRequest: 1 action_name, 2 hold_ms."""
    b = name.encode()
    out = b"\x0a" + _uvarint(len(b)) + b
    if hold_ms:
        out += b"\x10" + _uvarint(int(hold_ms))
    return out


def trigger_action(channel_dir, name, hold_ms=0, host=HOST, port=PORT, timeout=3.0):
    """Press a game action once (or hold it hold_ms). {"status", "message"[, "code"]}:
    the game's own status (OK, RATE_LIMITED, FILTERED...), REFUSED (Game Telemetry off or
    wrong passphrase), ERROR (another gRPC status, the game's text kept), OFFLINE (no game
    on the port), TIMEOUT. OK means the game took the action, not that anything changed."""
    try:
        call = GrpcStream(host, port, TRIGGER_PATH, request=trigger_request(name, hold_ms),
                          timeout=timeout, read_timeout=timeout, passphrase=read_passphrase(channel_dir))
    except OSError:
        return {"status": "OFFLINE", "message": ""}
    try:
        for msg in call.messages():
            if msg is None:
                return {"status": "TIMEOUT", "message": ""}
            code, text = 0, ""
            for f, w, v in wire_fields(msg):
                if f == 1 and w == 0:
                    code = v
                elif f == 2 and w == 2:
                    text = v.decode("utf-8", "replace")
            return {"status": TRIGGER_STATUS.get(code, "UNSPECIFIED"), "message": text}
        return {"status": "ERROR", "message": "no reply"}
    except GrpcStatusError as e:
        msg = str(e).split("trailers: ", 1)[-1].strip("'\"")
        return ({"status": "REFUSED", "message": msg, "code": e.code} if e.refused
                else {"status": "ERROR", "message": msg, "code": e.code})
    except (ConnectionError, OSError) as e:
        return {"status": "ERROR", "message": str(e)[:200]}
    finally:
        call.close()


class GrpcStream:
    """One server-streaming call. Yields raw gRPC message payloads.
    With read_timeout set, messages() yields None whenever that long passes without data."""

    def __init__(self, host, port, path, request=b"", timeout=5.0, read_timeout=None, passphrase=None):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(None)
        self.buf = b""
        settings = struct.pack(">HI", 0x2, 0) + struct.pack(">HI", 0x4, BIG_WINDOW)
        out = b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"
        out += _frame(SETTINGS, 0, 0, settings)
        out += _frame(WINDOW_UPDATE, 0, 0, struct.pack(">I", BIG_WINDOW - 65535))
        out += _frame(HEADERS, F_END_HEADERS, 1, _request_headers(f"{host}:{port}", path, passphrase))
        out += _frame(DATA, F_END_STREAM, 1, b"\x00" + struct.pack(">I", len(request)) + request)
        self.sock.sendall(out)
        self.sock.settimeout(read_timeout)
        self.received = 0

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("game closed the connection")
            self.buf += chunk
        b, self.buf = self.buf[:n], self.buf[n:]
        return b

    def _need(self, n):
        """Wait until n bytes are buffered. A timeout leaves the buffer as it was."""
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("game closed the connection")
            self.buf += chunk

    def messages(self):
        grpc_buf = b""
        while True:
            try:
                self._need(9)
                ln = int.from_bytes(self.buf[:3], "big")
                self._need(9 + ln)
            except socket.timeout:
                yield None
                continue
            hdr = self._read(9)
            ftype, flags = hdr[3], hdr[4]
            stream = int.from_bytes(hdr[5:9], "big") & 0x7FFFFFFF
            payload = self._read(ln)
            if ftype == SETTINGS and not flags & F_ACK:
                self.sock.sendall(_frame(SETTINGS, F_ACK, 0))
            elif ftype == PING and not flags & F_ACK:
                self.sock.sendall(_frame(PING, F_ACK, 0, payload))
            elif ftype == GOAWAY:
                code = int.from_bytes(payload[4:8], "big")
                raise ConnectionError(f"GOAWAY code {code}: {payload[8:]!r}")
            elif ftype == RST_STREAM and stream == 1:
                raise ConnectionError(f"stream reset, code {int.from_bytes(payload[:4], 'big')}")
            elif ftype == HEADERS and stream == 1 and flags & F_END_STREAM:
                # Trailers. HPACK may be Huffman-coded, show the printable bits.
                text = re.sub(rb"[^ -~]+", b" ", payload).decode().strip()
                code = grpc_status(payload)
                if code is not None:
                    raise GrpcStatusError(code, text)
                raise ConnectionError(f"stream ended by server, trailers: {text!r}")
            elif ftype == DATA and stream == 1:
                if flags & F_PADDED:
                    payload = payload[1:len(payload) - payload[0]]
                self.received += ln
                if self.received > 1 << 30:   # top the windows back up
                    inc = struct.pack(">I", self.received)
                    self.sock.sendall(_frame(WINDOW_UPDATE, 0, 0, inc) + _frame(WINDOW_UPDATE, 0, 1, inc))
                    self.received = 0
                grpc_buf += payload
                while len(grpc_buf) >= 5:
                    mlen = int.from_bytes(grpc_buf[1:5], "big")
                    if len(grpc_buf) < 5 + mlen:
                        break
                    if grpc_buf[0]:
                        raise ValueError("compressed gRPC message, not supported")
                    yield grpc_buf[5:5 + mlen]
                    grpc_buf = grpc_buf[5 + mlen:]
                if flags & F_END_STREAM:
                    return


# --- recording ---------------------------------------------------------------------

FLOAT_SENTINEL = 1e38   # the game sends ~3.4e38 for "no value"

GROUPS = [
    ("wallet", ("actor.state.uec_balance",)),
    ("vitals", ("actor.vitals.",)),
    ("surroundings", ("actor.environment.",)),
    ("you", ("actor.state.",)),
    ("events", ("events.",)),
    ("settings", ("vehicle.state.flight.settings.", "weapons.settings.")),
    ("flight", ("vehicle.state.flight.instruments.", "vehicle.state.flight.state.")),
    ("ship", ("vehicle.",)),
    ("weapons", ("weapons.",)),
    ("turret", ("turret.",)),
    ("force_feedback", ("force_feedback.",)),
]
DEFAULT_GROUPS = [g for g, _ in GROUPS if g != "force_feedback"] + ["other"]
SMOOTH_SUFFIXES = ("speed", "heading", "altitude", "radar_altitude", "vertical_speed_indicator",
                   "atmospheric_density", "hydrogen_fuel", "quantum_fuel", "g_meter.current",
                   "boost.output", "boost.reserves", "heart_rate", "body_temperature.current",
                   "gravity", "pressure", "external_temperature", "ambient_radiation_rate",
                   "stick_shaker", "gunfire")
DETAIL_SECONDS = {"full": 0.0, "normal": 0.5, "light": 5.0}
FLUSH_SECONDS = 5.0


def _clean(v):
    if isinstance(v, float) and v >= FLOAT_SENTINEL:
        return None
    return v


def flatten(frame):
    """Nested frame dict -> {dotted.path: scalar or list of scalars}. `events` is left out."""
    out = {}

    def walk(prefix, node):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(f"{prefix}.{k}" if prefix else k, v)
        elif isinstance(node, list) and node and all(isinstance(x, dict) for x in node):
            for i, x in enumerate(node):
                walk(f"{prefix}[{i}]", x)
        elif isinstance(node, list):
            out[prefix] = [_clean(x) for x in node]
        else:
            out[prefix] = _clean(node)

    for k, v in frame.items():
        if k != "events":
            walk(k, v)
    return out


def frame_events(frame):
    evs = (frame.get("events") or {}).get("events") or []
    return [str(e.get("type", "UNSPECIFIED")) for e in evs]


def group_of(path):
    for name, prefixes in GROUPS:
        if any(path.startswith(p) if p.endswith(".") else path == p for p in prefixes):
            return name
    return "other"


def is_smooth(path):
    if path.startswith("force_feedback."):
        return True
    return any(path.endswith("." + s) for s in SMOOTH_SUFFIXES)


def _same(a, b):
    return type(a) is type(b) and a == b


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class RecordingWriter:
    """Gzip JSONL writer: header line, then change-only lines.

    Smooth values are sampled at most every DETAIL_SECONDS[detail]. Highs and lows seen
    since the last written sample go out as `path^` / `path_` when they differ from it."""

    def __init__(self, path, header, detail, groups):
        self.detail = detail if detail in DETAIL_SECONDS else "normal"
        self._every = DETAIL_SECONDS[self.detail]
        wanted = set(groups)
        self.groups = [g for g in DEFAULT_GROUPS + ["force_feedback"] if g in wanted]
        self._wanted = wanted
        self._last = {}      # path -> last written value
        self._smooth = {}    # path -> [last_sample_t, hi, lo]
        self._flushed_t = None
        self._t = 0.0
        self._line_t = None   # t of the last written data line
        self._added = False
        self._path = path
        self._fh = gzip.open(path, "wt", encoding="utf-8")
        head = dict(header)
        head["detail"] = self.detail
        head["groups"] = self.groups
        self._fh.write(json.dumps(head, separators=(",", ":")) + "\n")
        self._sync()

    @property
    def bytes_written(self):
        try:
            return os.path.getsize(self._path)
        except OSError:
            return 0

    def _sync(self, fh=None):
        fh = fh or self._fh
        fh.flush()
        fh.buffer.flush(zlib.Z_SYNC_FLUSH)

    def add(self, t, flat, events):
        line = {}
        self._t = t
        self._added = True
        cur = {p: v for p, v in flat.items() if group_of(p) in self._wanted}
        for path, v in cur.items():
            st = self._smooth.get(path)
            if self.detail != "full" and is_smooth(path) and _number(v):
                if st is None:
                    self._smooth[path] = [t, None, None, v]
                    self._put(line, path, v)
                    continue
                st[3] = v
                st[1] = v if st[1] is None else max(st[1], v)
                st[2] = v if st[2] is None else min(st[2], v)
                if t - st[0] < self._every:
                    continue
                if not _same(v, self._last.get(path)):
                    self._put(line, path, v)
                if st[1] != v:
                    line[path + "^"] = st[1]
                if st[2] != v:
                    line[path + "_"] = st[2]
                st[0], st[1], st[2] = t, None, None
            else:
                self._smooth.pop(path, None)
                if path not in self._last or not _same(v, self._last[path]):
                    self._put(line, path, v)
        gone = [p for p in self._last if p not in cur]
        for p in gone:
            last = self._last.pop(p)
            st = self._smooth.pop(p, None)
            if st is not None:
                if st[1] is not None and st[1] != last:
                    line[p + "^"] = st[1]
                if st[2] is not None and st[2] != last:
                    line[p + "_"] = st[2]
        if gone:
            line["-"] = gone
        if events and "events" in self._wanted:
            line["ev"] = list(events)
        if line:
            out = {"t": round(t, 2)}
            out.update(line)
            self._fh.write(json.dumps(out, separators=(",", ":")) + "\n")
            self._line_t = out["t"]
        if self._flushed_t is None:
            self._flushed_t = t
        elif t - self._flushed_t >= FLUSH_SECONDS:
            self._flushed_t = t
            self._sync()

    def _put(self, line, path, v):
        line[path] = v
        self._last[path] = v

    def close(self):
        if self._fh is None:
            return
        fh, self._fh = self._fh, None
        try:
            line = {}
            for path, (_, hi, lo, v) in self._smooth.items():
                if not _same(v, self._last.get(path)):
                    line[path] = v
                if hi is not None and hi != v:
                    line[path + "^"] = hi
                if lo is not None and lo != v:
                    line[path + "_"] = lo
            end_t = round(self._t, 2)
            if line:
                out = {"t": end_t}
                out.update(line)
                fh.write(json.dumps(out, separators=(",", ":")) + "\n")
            elif self._added and (self._line_t is None or end_t > self._line_t):
                fh.write(json.dumps({"t": end_t}, separators=(",", ":")) + "\n")
            self._sync(fh)
        finally:
            fh.close()


def read_recording(path):
    """-> (header, rows). A cut-off gzip or a half-written last line keeps what came before."""
    header, rows = {}, []
    try:
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(obj, dict):
                    continue
                if not header and "t" not in obj:
                    header = obj
                elif "t" in obj:
                    rows.append(obj)
    except (EOFError, OSError, zlib.error):
        pass
    return header, rows


def iter_states(rows):
    """Yield (t, state, events, peaks) per row, with the row applied to a running state.
    peaks is {path: (lo, hi)} from that row's `^` / `_` keys."""
    state = {}
    for row in rows:
        peaks = {}
        for p in row.get("-") or ():
            state.pop(p, None)
        for k, v in row.items():
            if k in ("t", "-", "ev"):
                continue
            if k.endswith("^") or k.endswith("_"):
                base = k[:-1]
                lo, hi = peaks.get(base, (None, None))
                peaks[base] = (lo, v) if k.endswith("^") else (v, hi)
            else:
                state[k] = v
        for base, (lo, hi) in list(peaks.items()):
            cur = state.get(base)
            peaks[base] = (cur if lo is None else lo, cur if hi is None else hi)
        yield row.get("t", 0.0), dict(state), list(row.get("ev") or ()), peaks


# --- recorder thread ---------------------------------------------------------------

RETRY_S = 5.0          # between connect attempts while the game runs
OFF_AFTER_S = 180.0    # refused this long in a row -> state "off"
PORT_LOOKS_S = (60.0, 120.0, 180.0, 480.0, 1080.0)     # refused this long: look who has the port, no other times
POLL_S = 1.0           # how often the game and the record flag are re-checked while live
IDLE_S = 1.0           # re-check interval while the game is not running
ERROR_BACKOFF_S = 5.0  # after an unexpected error
CONNECT_TIMEOUT_S = 2.0
SILENT_S = 15.0        # connected but no frames this long -> drop and reconnect
EVENT_KEEP = 50
LOCK_NAME = "recorder.lock"


class ProcessLock:
    """Exclusive lock on a file, held across processes. The OS releases it when the
    process dies. acquire() never blocks."""

    def __init__(self, path):
        self.path = path
        self._fd = None

    def acquire(self):
        if self._fd is not None:
            return True
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        except OSError:
            return True     # no lock file possible: a write would fail the same way
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._fd = fd
        return True

    def release(self):
        fd, self._fd = self._fd, None
        if fd is None:
            return
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        os.close(fd)


# gives the port back to the game, in PowerShell as administrator. CSR only shows it. The same line is in KNOWN_ISSUES.md
PORT_FIX = ("net stop winnat; netsh int ipv4 add excludedportrange protocol=tcp startport=%d numberofports=1 "
            "store=persistent; net start winnat" % PORT)


def port_look(port=PORT, host=HOST):
    """Why nothing answers on the port: "reserved" (Windows keeps it for WSL, Docker or Hyper-V, the game can't open it),
    "used" (a program has it), "free" (nobody opened it), "" (something else). Takes the port for an instant and gives it
    back, so never call it while the game is starting."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):      # else Windows lets two programs share a port
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind((host, port))
        return "free"
    except OSError as e:
        return {10013: "reserved", 10048: "used", errno.EADDRINUSE: "used"}.get(getattr(e, "winerror", None) or e.errno, "")
    finally:
        s.close()


class Recorder:
    """Background thread: connects to the game's telemetry port while the game runs and
    writes one recording file per connected stretch.

    status()["reason"]: "port" (state off, refused for OFF_AFTER_S), "schema" (state off, no
    schema from the exe or cache), "other" (state off, another process holds the recorder
    lock in root), "channel" (state waiting, pick_channel found nothing), "error" (state
    waiting, unexpected error in the loop), "write" (state live, record on, the file write
    failed). Empty otherwise. status()["file"] is the open recording, "" when none.
    status()["streamed"]: frames came in since the game started. status()["why"]: port_look() while the port refuses,
    "" before the first look.

    Locking: `_lock` guards status and live data (`_st`, `_live`, `_events`, `_stream`,
    `_writer`). Only the recorder thread uses the writer. stop() sets `_stop` and closes the
    open stream from the calling thread, which ends the blocking read."""

    def __init__(self, root, get_settings, game_running, pick_channel, on_close,
                 host=HOST, port=PORT):
        self.root = root
        self.get_settings = get_settings
        self.game_running = game_running
        self.pick_channel = pick_channel
        self.on_close = on_close
        self.host = host
        self.port = port
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._stream = None
        self._writer = None
        self._schema_try = None   # (key, schema or None)
        self._plock = ProcessLock(os.path.join(root, LOCK_NAME))
        self._st = {"state": "idle", "reason": "", "channel": "", "file": "", "bytes": 0,
                    "since": time.time(), "frames": 0, "streamed": False, "why": ""}
        self._looks = 0           # how often port_look ran since the port refuses
        self._live = {"t": 0.0, "snapshot": {}}
        self._events = deque(maxlen=EVENT_KEEP)
        self._stays = sc_servers.Stays()

    # -- public ---------------------------------------------------------------

    def start(self):
        old = self._thread
        if old and old.is_alive():
            if not self._stop.is_set():
                return
            old.join(CONNECT_TIMEOUT_S + 2.0)
            if old.is_alive():
                return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="tlm-recorder", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        with self._lock:
            stream = self._stream
        if stream is not None:
            try:
                stream.close()
            except Exception:
                pass
        t = self._thread
        if t and t is not threading.current_thread():
            t.join(CONNECT_TIMEOUT_S + 2.0)

    @property
    def connected(self):
        with self._lock:
            return self._stream is not None

    def status(self):
        with self._lock:
            out = dict(self._st)
            w = self._writer
        out["bytes"] = w.bytes_written if w is not None else 0
        return out

    def live(self):
        with self._lock:
            out = dict(self._live)
            out["state"] = self._st["state"]
            out["channel"] = self._st["channel"]
            out["reason"] = self._st["reason"]
            out["why"] = self._st["why"]
            out["streamed"] = self._st["streamed"]
            out["events"] = list(self._events)
            out["stay"] = self._stays.live()
            return out

    # -- internals ------------------------------------------------------------

    def _set(self, state=None, reason=None, **kw):
        with self._lock:
            if state is not None and state != self._st["state"]:
                self._st["state"] = state
                self._st["since"] = time.time()
            if reason is not None:
                self._st["reason"] = reason
            self._st.update(kw)

    def _run(self):
        refused = [None]
        while not self._stop.is_set():
            try:
                delay = self._cycle(refused)
            except Exception:
                delay = ERROR_BACKOFF_S
                try:
                    self._set("waiting", "error")
                except Exception:
                    pass
            self._stop.wait(delay)
        self._plock.release()
        self._set("idle", "")

    def _schema_for(self, label, cdir):
        exe = os.path.join(cdir, "Bin64", "StarCitizen.exe")
        try:
            st = os.stat(exe)
            sig = (st.st_size, int(st.st_mtime))
        except OSError:
            sig = None
        key = (label, cdir, sig)
        if self._schema_try and self._schema_try[0] == key:
            return self._schema_try[1]
        schema = load_schema(exe, self.root, label)
        self._schema_try = (key, schema)
        return schema

    @staticmethod
    def _build_of(cdir):
        try:
            with open(os.path.join(cdir, "build_manifest.id"), encoding="utf-8") as fh:
                return str(json.load(fh)["Data"]["Version"])
        except (OSError, ValueError, KeyError, TypeError):
            return ""

    def _cycle(self, refused):
        if not self._plock.acquire():
            refused[0] = None
            self._set("off", "other", file="", frames=0)
            return RETRY_S
        if self.game_running() is False:
            refused[0] = None
            self._answered()
            with self._lock:
                self._stays = sc_servers.Stays()    # the next start of the game counts its own
            self._set("idle", "", file="", frames=0, streamed=False)
            return IDLE_S
        picked = self.pick_channel()
        if not picked:
            self._set("waiting", "channel", file="", frames=0)
            return IDLE_S
        label, cdir = picked
        self._set(channel=label)
        if self._stop.is_set():
            return 0
        schema = self._schema_for(label, cdir)
        if self._stop.is_set():
            return 0
        if schema is None:
            self._set("off", "schema")
            return RETRY_S
        if self._st["state"] == "idle" or self._st["reason"] in ("channel", "other"):
            self._set("waiting", "")
        try:
            stream = GrpcStream(self.host, self.port, STREAM_PATH, timeout=CONNECT_TIMEOUT_S,
                                read_timeout=POLL_S, passphrase=read_passphrase(cdir))
        except OSError:
            now = time.monotonic()
            if refused[0] is None:
                refused[0] = now
            gone = now - refused[0]
            if self._looks < len(PORT_LOOKS_S) and gone >= PORT_LOOKS_S[self._looks]:
                self._looks = sum(gone >= t for t in PORT_LOOKS_S)
                self._set(why=port_look(self.port, self.host))
            if gone >= OFF_AFTER_S or self._st["why"] == "reserved":        # waiting doesn't help then
                self._set("off", "port")
            else:
                self._set("waiting", "")
            return RETRY_S
        refused[0] = None
        self._answered()
        with self._lock:
            self._stream = stream
            self._st["frames"] = 0
        if self._st["reason"] != "pass":    # keep a refusal on screen until a frame arrives
            self._set("waiting", "")
        refusal = False
        try:
            if not self._stop.is_set():
                self._read(stream, schema, label, cdir)
        except GrpcStatusError as e:
            refusal = e.refused
        except Exception:
            pass
        finally:
            self._close_file()
            with self._lock:
                self._stream = None
            try:
                stream.close()
            except Exception:
                pass
        if self.game_running() is False:
            self._set("idle", "", file="", frames=0, streamed=False)
            return IDLE_S
        if refusal:                         # Game Telemetry off, or the passphrase changed
            self._set("off", "pass")
            return RETRY_S
        self._set("waiting", "")
        return RETRY_S

    def _answered(self):
        """The port answers or the game is closed: the next refusal is looked at anew."""
        self._looks = 0
        self._set(why="")

    def _close_file(self):
        with self._lock:
            w, self._writer = self._writer, None
            path = self._st["file"]
            self._st["file"] = ""
        if w is None:
            return
        try:
            w.close()
        except Exception:
            pass
        try:
            self.on_close(path)
        except Exception:
            pass

    def _open_file(self, label, cdir, schema, settings):
        folder = os.path.join(self.root, label)
        os.makedirs(folder, exist_ok=True)
        now = datetime.now(timezone.utc).replace(microsecond=0).astimezone()
        while True:
            path = os.path.join(folder, now.strftime("%Y%m%d-%H%M%S") + ".jsonl.gz")
            if not os.path.exists(path):
                break
            now += timedelta(seconds=1)
        header = {"v": 1, "csr": settings.get("csr"), "channel": label,
                  "build": self._build_of(cdir),
                  "started": now.replace(tzinfo=None).isoformat(),
                  "started_utc": now.astimezone(timezone.utc).replace(tzinfo=None).isoformat(),
                  "schema": schema.hash}
        w = RecordingWriter(path, header, settings.get("detail", "normal"),
                            settings.get("groups") or DEFAULT_GROUPS)
        with self._lock:
            self._writer = w
            self._st["file"] = path
        return w

    def _read(self, stream, schema, label, cdir):
        settings = self.get_settings() or {}
        last_check = last_frame = time.monotonic()
        file_t0 = 0.0
        broken = False   # a write failed: no more files on this connection
        for raw in stream.messages():
            if self._stop.is_set():
                return
            mono = time.monotonic()
            if raw is not None:
                if mono - last_frame >= SILENT_S and self._writer is not None:
                    self._close_file()      # resumed after sleep: a file is one unbroken stream
                last_frame = mono
            elif mono - last_frame >= SILENT_S:
                return
            if raw is None or mono - last_check >= POLL_S:
                last_check = mono
                if self.game_running() is False:
                    return
                settings = self.get_settings() or {}
                if not settings.get("record"):
                    if self._writer is not None:
                        self._close_file()
                    if broken:
                        broken = False      # off and on again tries a new file
                        self._set(reason="")
            if raw is None:
                continue
            try:
                frame = schema.decode(RESP_TYPE, raw)
                flat = flatten(frame)
                evs = frame_events(frame)
            except Exception:
                continue
            now = time.time()
            snap = {k: v for k, v in frame.items() if k != "events"}
            with self._lock:
                self._live["t"] = now
                self._live["snapshot"] = snap
                self._stays.step(now, flat.get)
                for e in evs:
                    self._events.append({"t": now, "type": e})
                self._st["frames"] += 1
                self._st["streamed"] = True
            if self._st["state"] != "live":
                self._set("live", "")
            if settings.get("record") and not broken:
                try:
                    w = self._writer
                    if w is None:
                        w = self._open_file(label, cdir, schema, settings)
                        file_t0 = mono
                    w.add(mono - file_t0, flat, evs)
                except Exception:
                    broken = True
                    self._close_file()
                    self._set(reason="write")
