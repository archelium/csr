"""The scripts of Kestrel's MAIN page that are served on their own: /live/scene.js and /live/main.js.
The page asks for them with a version made from their content. A browser keeps that copy for a year, an update changes the address."""
import gzip
import hashlib
import json
import threading

import sc_slate_atlas
import sc_slate_k2
import sc_slate_main
import sc_slate_scene

CTYPE = "text/javascript; charset=utf-8"
CACHE = "private, max-age=31536000, immutable"
_LOCK = threading.Lock()
_BUILT = {}


def _scene():
    s = sc_slate_scene.SCENE_JS.replace("__SPIN__", sc_slate_scene.SPIN_JS)
    return s.replace("(()=>{\n", "(()=>{\n" + sc_slate_atlas.ATLAS_JS, 1)


def _main():
    m = sc_slate_main
    return ("(()=>{\nconst M3_CSS=" + json.dumps(sc_slate_k2.packed(m.MAIN_CSS)) + ",M3_ICONS=" + json.dumps(m.MAIN_ICONS)
            + ";\n" + m.KIT_JS + m.HORIZON_JS + m.MAIN_JS + "})();\n")


SOURCES = {"/live/scene.js": _scene, "/live/main.js": _main}


def built():
    """{path: (version, plain text, gzip)}, made once per run."""
    with _LOCK:
        if not _BUILT:
            for path, make in SOURCES.items():
                txt = sc_slate_k2.packed(make())
                raw = txt.encode("utf-8")
                _BUILT[path] = (hashlib.sha256(raw).hexdigest()[:12], txt, gzip.compress(raw, 9, mtime=0))
        return _BUILT


def urls():
    """The addresses the page loads. main.js first: it draws without the scene until that is there."""
    b = built()
    return [p + "?v=" + b[p][0] for p in ("/live/main.js", "/live/scene.js")]


def serve(path):
    """(gzip body, content type, extra headers) for a path, None when it is none of ours."""
    hit = built().get(path)
    return (hit[2], CTYPE, {"Content-Encoding": "gzip", "Cache-Control": CACHE}) if hit else None
