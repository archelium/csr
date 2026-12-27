"""Developer runs of CSR and Kestrel with surface pictures that aren't in a release yet. Never part of the app.

  python tools/body_dev.py D:/SC-Extract/csr-pics-body --serve --port 7921 --allow-second --no-browser   CSR, everything after the folder goes to it
  python tools/slate_dev.py --bodies D:/SC-Extract/csr-pics-body ...                                     Kestrel

add() puts the files of the folder's index.json into a running store, as if sc_assets.json listed them."""
import hashlib
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def add(store, folder):
    with open(os.path.join(folder, "index.json"), encoding="utf-8") as fh:
        index = json.load(fh)
    items, blobs = store.m.setdefault("items", {}), store.m.setdefault("blobs", [])
    files, plain = {}, store._range
    for kind, rows in index.items():
        for key, sizes in rows.items():
            for size, f in sizes.items():
                with open(os.path.join(folder, f), "rb") as fh:
                    b = fh.read()
                pack = "dev:" + f
                files[pack] = b
                items.setdefault(f"{kind}-{size}", {})[key.lower()] = len(blobs)
                blobs.append([pack, 0, len(b), hashlib.sha256(b).hexdigest()])
    store._range = lambda pack, first, size: files[pack][first:first + size] if pack in files else plain(pack, first, size)


def main():
    import sc_assets
    import sc_stats
    folder, setup = sys.argv.pop(1), sc_assets.setup

    def with_bodies(*a, **k):
        store = setup(*a, **k)
        add(store, folder)
        return store
    sc_assets.setup = with_bodies
    sc_stats._APP_DIR = os.environ.get("CSR_DEV_DATA") or tempfile.mkdtemp(prefix="csrdev")      # its own data, never the installed one's
    sc_stats.main()


if __name__ == "__main__":
    main()
