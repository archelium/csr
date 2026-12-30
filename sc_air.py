"""Gravity and air of every planet and moon from the game files, made by tools/build_air.py.

AIR: {body: (g, pressure in atm at the ground, percent of oxygen or None where the files name no gases)}. Checked on Nyx I with CSR's
own recordings: 1.0 g, 1.1 atm. Whether you can breathe is not in the files."""

AIR = {
    "microTech": (1.0, 1.1, None),
    "Euterpe": (0.36, 0.8, 100),
    "Calliope": (0.36, 0.8, 100),
    "Clio": (0.36, 0.7, 1),
    "ArcCorp": (1.0, 0.9, None),
    "Wala": (0.36, 0.1, 21),
    "Lyria": (0.36, 0.1, 98),
    "Crusader": (1.0, 3.0, None),
    "Cellin": (0.36, 0.2, 3),
    "Daymar": (0.36, 0.6, 0),
    "Yela": (0.36, 0.2, 100),
    "Hurston": (1.0, 0.9, 21),
    "Arial": (0.36, 0.9, 0),
    "Aberdeen": (0.36, 1.45, 0),
    "Magda": (0.36, 0.35, 0),
    "Ita": (0.36, 0.15, 0),
    "Pyro V": (1.0, 3.0, 0),
    "Vatra": (1.0, 2.84, 0),
    "Vuur": (1.0, 1.57, 0),
    "Fairo": (1.0, 1.78, 6),
    "Fuego": (1.0, 0.61, 0),
    "Adir": (1.0, 0.05, 0),
    "Ignis": (1.0, 0.5, 52),
    "Pyro IV": (1.0, 0.51, 30),
    "Terminus": (1.0, 1.13, 13),
    "Pyro I": (1.0, 2.62, 0),
    "Monox": (1.0, 0.91, 18),
    "Bloom": (1.0, 0.99, None),
    "Nyx I": (1.0, 1.1, 21),
}
