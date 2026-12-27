"""Build sc_spots.json: which place a location number in Game.log stands for.

    python tools/build_spots.py <StarCitizen folder> [<CSR telemetry folder>] [<folder with sc_poi_data.py>]

Only reads. Since 4.8 the log writes the number of the place you are at. It says which place that
is when an inventory is opened there. What counts as proof:
  places  an inventory was opened at that number, and every time it was the same location code
  sites   "Go to <place>" was finished at that number on two or more arrivals, always the same place,
          and the number is a landing spot (Landing = Location)
  areas   the planet, moon or system, from the telemetry stream's own location, always the same one,
          or two or more different places of one body finished at that number
Prints how the proof spreads over characters, servers and patches."""
import bisect
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_plan
import sc_ship_log as L
import sc_stats as S
import sc_telemetry as T
import sc_tlm_stats as TS

SETTLE = timedelta(seconds=4)       # log and stream are not on the same second
AREA_NAMES = {"nyx1": "Nyx I", **{k.lower(): v for k, v in S._PLACE_BODY.items()}}


def read_logs(sc_root):
    seen, copies = set(), 0
    for ch in ("LIVE", "HOTFIX", "PTU", "EPTU", "TECH-PREVIEW"):
        for f in glob.glob(os.path.join(sc_root, ch, "logbackups", "*.log")) + [os.path.join(sc_root, ch, "Game.log")]:
            if not os.path.isfile(f):
                continue
            with open(f, encoding="utf-8", errors="replace") as fh:
                patch, _ = S.detect_patch(fh)
                if re.match(r"\d", patch or "") and S._ver_tuple(patch) < (4, 8):
                    continue
                fh.seek(0)
                first = chan = char = None
                rows = []
                for line in fh:
                    if first is None and line[:1] == "<":
                        first = line[:25]
                        if first in seen:       # the same log copied to another channel folder
                            copies += 1
                            break
                        seen.add(first)
                    if chan is None and "Bin64" in line:
                        m = S.EXE_CHANNEL_RE.search(line)
                        chan = m and m.group(1).upper()
                    if "<AccountLoginCharacterStatus_Character>" in line:
                        m = re.search(r"geid (\d+)", line)
                        char = m and m.group(1)
                    elif "<Update Inventory Location>" in line:
                        m = L.SPOT_RE.search(line)
                        if m:
                            rows.append(("at", S.parse_dt(line[1:20]), m.group(2), m.group(1)))
                    elif "<RequestLocationInventory>" in line:
                        m = L.OPEN_RE.search(line)
                        if m and not m.group(1).startswith("INVALID"):
                            rows.append(("code", None, m.group(1), None))
                    elif 'Added notification "Objective Complete: ' in line:
                        text = line.split('Added notification "Objective Complete: ', 1)[1].split('" [')[0]
                        rows.append(("done", None, S._notif_clean(text.strip()), None))
                if rows:
                    yield {"chan": chan or ch, "patch": patch, "char": char, "rows": rows}
    print(f"copies skipped: {copies}")


def main(sc_root, tlm=None, poi=None):
    if poi:
        sys.path.insert(0, poi)
    cat = sc_plan.load_catalog()
    codes, seen_by, sites, area, landing = defaultdict(Counter), defaultdict(set), defaultdict(set), defaultdict(Counter), Counter()
    done_at, track = defaultdict(set), []
    for log in read_logs(sc_root):
        now = land = at = None
        for kind, t, a, b in log["rows"]:
            if kind == "at":
                at, now, land = t, a if a != "0" else None, b
                landing[now] += now == land
                if t and log["chan"] in ("LIVE", "HOTFIX"):
                    track.append((t, now))
            elif not now:
                continue
            elif kind == "code":
                codes[now][a] += 1
                seen_by[now].add((log["chan"], log["patch"], log["char"]))
            else:
                p, _ = sc_plan.resolve_place(a, None, cat)
                if p and p["how"] == "name" and re.match(r"(go|return|deliver)\b", a, re.I):
                    done_at[now].add((p["name"], p["body"], p["sys"]))
                    if now == land:
                        sites[now].add((p["name"], p["body"], at))
    track.sort(key=lambda q: q[0])
    times = [q[0] for q in track]
    for path in TS.recording_files(tlm) if tlm else ():
        head, rows = T.read_recording(path)
        if head.get("channel") not in ("LIVE", "HOTFIX") or not head.get("started_utc"):
            continue
        t0, last = datetime.fromisoformat(head["started_utc"]), None
        for t, state, _, _ in T.iter_states(rows):
            place = TS._Flights._place(state)
            if not place:
                continue
            at = t0 + timedelta(seconds=t)
            k = bisect.bisect_right(times, at) - 1
            if k < 0 or not track[k][1] or at - times[k] < SETTLE or (k + 1 < len(times) and times[k + 1] - at < SETTLE):
                continue
            if last != (k, place[0]):
                last = (k, place[0])
                area[track[k][1]][place[0]] += 1

    clash = [n for n, c in codes.items() if len(c) > 1]
    places = {n: next(iter(c)) for n, c in codes.items() if len(c) == 1 and any(w[0] in ("LIVE", "HOTFIX") for w in seen_by[n])}
    agree = Counter()
    for n, c in area.items():
        for code in c:
            if n in places and not re.search(r"(SolarSystem|Star|^[A-Za-z]+\d[a-z]?)$", code):
                agree[code == places[n]] += 1
    good_sites = {n: next(iter({(a, b) for a, b, _ in v})) for n, v in sites.items()
                  if n not in codes and len({(a, b) for a, b, _ in v}) == 1 and len({t for *_, t in v}) > 1}
    areas = {}
    for n in set(area) | set(done_at):
        ids = {c.lower() for c in area.get(n, ())}
        bodies = {(b, s) for _, b, s in done_at.get(n, ()) if b}
        got = None
        if len(ids) == 1:
            low = next(iter(ids))
            m = re.match(r"(stanton|pyro|nyx)", low)
            if low in AREA_NAMES:
                got = [AREA_NAMES[low], m.group(1).title()]
            elif m and low.endswith(("solarsystem", "star")):
                got = [None, m.group(1).title()]
        elif not ids and len(bodies) == 1 and len({a for a, b, _ in done_at[n] if b}) > 1:
            b, s = next(iter(bodies))
            got = [b, sc_plan.SYSTEMS.get(s, s)]
        if got:
            areas[n] = got
    out = {"places": places, "sites": {n: list(v) for n, v in good_sites.items()}, "areas": areas}
    with open(os.path.join(ROOT, "sc_spots.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({k: dict(sorted(v.items(), key=lambda q: str(q[1]))) for k, v in out.items()}, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    many = lambda i: sum(len({w[i] for w in seen_by[n]}) > 1 for n in codes)
    print(f"numbers with an opened inventory: {len(codes)}, with two codes: {len(clash)}")
    print(f"written: {len(places)} places ({len(set(places.values()))} different), {len(good_sites)} sites, {len(areas)} areas")
    print(f"seen on 2+ characters: {many(2)}, 2+ servers: {many(0)}, 2+ patches: {many(1)}, characters: "
          f"{len({w[2] for v in seen_by.values() for w in v})}")
    print(f"stream and log name the same place: {agree[True]}, another one: {agree[False]}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
