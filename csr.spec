# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for CSR — Citizen Service Record.
# Build:  python -m PyInstaller csr.spec --noconfirm
# Output: dist/CSR.exe  (one file, console app that launches the local dashboard)
#
# Bundles the game-data caches so the exe works without re-fetching them
# (ship art + RSI profile still need the network at runtime). Outputs, config
# and refreshed caches are written to %LOCALAPPDATA%\CSR at runtime.

import os
import re

from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                 StringTable, VarFileInfo, VarStruct, VSVersionInfo)

# Windows version info (Properties -> Details). An exe with no product, company or
# version reads as anonymous to antivirus heuristics. The version comes from
# sc_stats.py so the two can't drift.
VERSION = re.search(r'^CSR_VERSION = "([^"]+)"', open("sc_stats.py", encoding="utf-8").read(), re.M).group(1)
_nums = tuple(int(x) for x in (VERSION.split("-")[0].split(".") + ["0", "0", "0"])[:4])
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_nums, prodvers=_nums, mask=0x3F, flags=0x0, OS=0x40004,
                      fileType=0x1, subtype=0x0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "archelium"),
            StringStruct("FileDescription", "CSR — Citizen Service Record"),
            StringStruct("FileVersion", VERSION),
            StringStruct("InternalName", "CSR"),
            StringStruct("LegalCopyright", "Copyright (c) 2026 archelium. MIT License."),
            StringStruct("OriginalFilename", "CSR.exe"),
            StringStruct("ProductName", "CSR — Citizen Service Record"),
            StringStruct("ProductVersion", VERSION),
            StringStruct("Comments", "Reads your Star Citizen logs into a career dashboard. "
                                     "Fan-made, not affiliated with CIG."),
        ])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)

datas = []
for f in ("csr_test.ico", "HankenGrotesk-OFL.txt", "sc_ship_matrix.json", "sc_sources.json", "sc_shops.json", "sc_item_names.json", "sc_item_names_game.json", "sc_blueprints.json", "sc_missions.json", "sc_rep_410.json", "sc_place_names.json", "sc_spots.json", "sc_ship_sizes.json", "sc_show.json", "sc_show_uses.json.gz", "sc_lamps.json", "sc_fire.json", "sc_gear.json", "sc_missiles.json", "sc_assets.json", "sc_sites.json.gz", "sc_site_plans.json.gz", "sc_inside.json.gz", "sc_outposts.json.gz", "sc_figure_meshes.bin", "sc_components.json", "sc_sounds.bin", "sc_ranks_guide.webp", "sc_ships_game.json", "sc_cargo.json", "sc_gear_game.json", "sc_recipes.json", "sc_ores.json", "sc_specs.json", "sc_concepts.json", "sc_facets.json", "sc_spawn.json.gz"):
    if os.path.isfile(f):
        datas.append((f, "."))

a = Analysis(
    ["sc_stats.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=["sc_names", "sc_console", "sc_decoys", "sc_test_mark", "sc_air", "sc_delphi", "sc_csr_ranks", "sc_csr_search", "sc_slate_ranks", "sc_slate_tabs", "sc_slate_fight", "sc_slate_row", "sc_slate_flight", "sc_slate_phone", "sc_slate_lamps", "sc_csr_next", "sc_specs", "sc_csr_items", "sc_csr_cards", "sc_csr_random", "sc_csr_sure", "sc_csr_loadouts", "sc_csr_loadsave", "sc_csr_loadgear", "sc_csr_loadfind", "sc_csr_editions", "sc_show", "sc_csr_show", "sc_csr_show_gl", "sc_loadouts", "sc_loadcode", "csr_tray", "sc_update", "sc_prices", "sc_update_ui", "sc_telemetry", "sc_tlm_stats", "sc_qr", "sc_slate", "sc_slate_k2", "sc_slate_mini", "sc_slate_pc", "sc_slate_died", "sc_slate_hold", "sc_slate_sun", "sc_slate_walk", "sc_slate_ships", "sc_slate_meshes", "sc_assets", "sc_downloads", "sc_csr_downloads", "sc_slate_eject", "sc_livelog", "sc_plan", "sc_rep", "sc_poi_data", "sc_poi_pics", "sc_poi_made", "sc_sites", "sc_csr_site", "sc_ship_log", "sc_trades", "sc_hold", "sc_csr_data", "sc_csr_steel", "sc_csr_first", "sc_loadscene", "sc_csr_tour", "sc_csr_about", "sc_csr_connect", "sc_csr_lean", "sc_font", "sc_csr_pages", "sc_csr_bp", "sc_sound", "sc_sounds", "sc_csr_sounds", "winsound", "sc_screen", "sc_afk", "sc_slate_scene", "sc_slate_main", "sc_slate_steel", "sc_live_files", "sc_off", "sc_bodies", "sc_slate_off", "sc_slate_emblem", "sc_csr_placedata", "sc_csr_places", "sc_csr_hold", "sc_csr_trades", "sc_pay", "sc_csr_pay", "sc_slate_paid", "sc_slate_route", "sc_route", "sc_services", "sc_biomes", "sc_climate", "sc_csr_weather", "sc_owned", "sc_recipes", "sc_servers", "sc_deaths", "sc_myspots", "sc_csr_spots", "sc_slate_jobs", "sc_mining", "sc_slate_mine", "sc_slate_temp", "sc_csr_mine", "sc_feed", "sc_slate_feed", "sc_support", "sc_csr_support", "sc_squad", "sc_squad_marks", "sc_squad_where", "sc_squad_live", "sc_slate_squad", "sc_slate_squad_nav", "sc_csr_where", "sc_csr_shiplog", "sc_ship_parts", "sc_csr_shops", "sc_csr_filters", "sc_optics"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # the folder picker now shells out to PowerShell, so Tcl/Tk isn't needed —
    # excluding tkinter drops ~3-4 MB from the exe
    excludes=["matplotlib", "numpy", "PIL", "pandas",
              "tkinter", "_tkinter", "tkinter.filedialog", "Tkinter", "turtle"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="CSR",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,             # packed exes are a common antivirus flag. Keep it off
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,         # lives in the tray. Output goes to CSR-data\csr.log, --console shows it
    disable_windowed_traceback=False,
    icon="csr.ico" if os.path.isfile("csr.ico") else None,
    version=version_info,
)
