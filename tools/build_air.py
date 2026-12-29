"""Builds sc_air.py, the gravity and air of every planet and moon, from D:/SC-Extract/site-pics/dossier.json (tools/dossier.py there):
fGravity of a body's planet file, pressure and gases of the atmosphere record it names.

  py -3 tools/build_air.py D:/SC-Extract/site-pics/dossier.json"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_poi_data as poi  # noqa: E402

with open(sys.argv[1], encoding="utf-8") as fh:
    air = json.load(fh)["air"]
rows = []
for name, b in poi.BODIES.items():
    got = air.get(b["code"])
    if got and got[1]:
        g, atm, gas = got
        rows.append(f'    "{name}": ({g}, {atm}, {round(gas.get("oxygen", 0)) if gas else None}),')
with open(os.path.join(HERE, "sc_air.py"), "w", encoding="utf-8", newline="\n") as fh:
    fh.write('"""Gravity and air of every planet and moon from the game files, made by tools/build_air.py.\n\n'
             'AIR: {body: (g, pressure in atm at the ground, percent of oxygen or None where the files name no gases)}. Checked on Nyx I with CSR\'s\n'
             'own recordings: 1.0 g, 1.1 atm. Whether you can breathe is not in the files."""\n\nAIR = {\n' + "\n".join(rows) + "\n}\n")
print(len(rows), "bodies")
