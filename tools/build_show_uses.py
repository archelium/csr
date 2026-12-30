"""Which textures every 3D model needs, for Settings > Downloads (sc_downloads.py). Run it after every change of sc_show.json,
tests/test_downloads.py fails until then.

    py -3 tools/build_show_uses.py D:/packs          folder with the pack files sc_show.json names

sc_show_uses.json.gz: {"tex": [texture], "of": {first 16 of the model's SHA-256: [number in tex]}, "look": {the same of a ship: {paint:
[number in tex]}}}. of has all paints of a model, look only the ones a ship leaves the factory in. The same textures as need() in
sc_csr_show_gl.py loads."""
import gzip
import json
import os
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = ("ship", "gun", "hand", "armor")
sys.path.insert(0, ROOT)
import sc_optics  # noqa: E402


def head(blob):
    """The JSON at the start of a packed model, without unpacking the rest."""
    d = zlib.decompressobj(31)
    b = d.decompress(blob, 1 << 16)
    n = int.from_bytes(b[4:8], "little")
    if b[:4] != b"SG1\0":
        raise ValueError("not a model")
    while len(b) < 8 + n and d.unconsumed_tail:
        b += d.decompress(d.unconsumed_tail, 8 + n - len(b))
    return json.loads(b[8:8 + n])


def need(J, paint):
    """need() of sc_csr_show_gl.py."""
    out, var, some = set(), (paint or {}).get("var") or {}, lambda x: x if isinstance(x, dict) else {}
    for d in J["draws"]:
        v = var.get(str(d[0]))
        m = some(J["mats"][d[0] if v is None else v])
        out.update(m.get(k) for k in ("d", "n", "s", "h", "st", "blend", "wm", "hal", "dec", "eg"))
        out.update(some(m.get("bl")).get(k) for k in "mdns")
        out.add(some(m.get("ir")).get("d"))
        for layer in (m.get("B") or []) + (m.get("W") or []):
            out.update(some(layer).get(k) for k in ("d", "n", "s", "b", "det"))
    out.add(some((paint or {}).get("pal")).get("dt"))
    return {x for x in out if x and isinstance(x, str)}


def build(m, blob):
    """blob(n) gives the bytes of a piece of sc_show.json."""
    known = m["items"]["tex"]
    of, look = {}, {}
    for kind in MODELS:
        for key, n in m["items"].get(kind, {}).items():
            sha = m["blobs"][n][3][:16]
            if sha not in of:
                J = head(blob(n))
                paints = J.get("paints") or [None]
                of[sha] = set().union(*(need(J, p) for p in paints))
                if kind == "hand":
                    of[sha] |= sc_optics.pictures(key)
                if kind == "ship":
                    look[sha] = {(p or {}).get("tag") or "Default": need(J, p) for p in paints}
    wear = {}
    for key, n in m["items"].get("ship", {}).items():
        wear.setdefault(m["blobs"][n][3][:16], {"Default"}).add(m.get("look", {}).get(key) or "Default")
    for sha, tags in look.items():
        first = next(iter(tags))
        look[sha] = {t: tags[t] for t in tags if t in wear[sha] or t == first}
    tex = sorted(set().union(*of.values()) & set(known))
    at = {t: i for i, t in enumerate(tex)}
    nums = lambda s: sorted(at[t] for t in s if t in at)
    return {"tex": tex, "of": {k: nums(v) for k, v in of.items()}, "look": {k: {t: nums(s) for t, s in v.items()} for k, v in look.items()}}


def main():
    folder = sys.argv[1]
    with open(os.path.join(ROOT, "sc_show.json"), encoding="utf-8") as fh:
        m = json.load(fh)

    def blob(n):
        pack, first, size, _ = m["blobs"][n]
        with open(os.path.join(folder, m["packs"][pack]["file"]), "rb") as fh:
            fh.seek(first)
            return fh.read(size)
    out = build(m, blob)
    path = os.path.join(ROOT, "sc_show_uses.json.gz")
    with open(path, "wb") as fh:
        fh.write(gzip.compress(json.dumps(out, separators=(",", ":")).encode(), 9, mtime=0))
    print(len(out["of"]), "models,", len(out["tex"]), "textures,", os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
