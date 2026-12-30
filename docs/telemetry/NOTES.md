# Game telemetry stream: field notes

Observed on LIVE 4.10.201 (build 13220821), 2026-11-24, with `tools/sc_telemetry.py`.

## Turning it on

`user.cfg` in the channel folder:

```
grpc.client.server.enabled = true
```

The hyphen form (`grpc-client-server-enabled = 1`) is ignored. The env var
`GRPC_CLIENT_SERVER_ENABLED=true` also works but loses to `User CFG` when both are set.
The Game.log startup block shows the source:
`'GRPC_CLIENT_SERVER_ENABLED' was already set via 'User CFG ' (Ignored: 'Env Var  ')`.

Server: `127.0.0.1:2942`, cleartext HTTP/2, `/sc.game.telemetry.v1.GameTelemetryService/TelemetryStream`.

## Stream behaviour

- About 14-15 frames/s (median gap 63 ms), not the 50 ms the setting suggests.
- Every frame is a full snapshot. proto3 drops default values, so a missing field means
  false / 0 / absent. `vehicle` and `weapons` are missing when not seated in a vehicle.
- `events` only appears on the frame where something happened (`ACTOR_ENTER_SEAT` on sitting down).
- `altitude` reads `3.4028234663852886e+38` (FLT_MAX) when there is no reference body. Treat >= 1e38 as none.
- `oxygen` is a 0-1 fraction. health, hunger, thirst are 0-100. `body_temperature.max` is 100.
- `vehicle.state.name` and weapon names carry entity ids (`DRAK_Marauder_948031347757`).
  `class_name` is the clean one (`DRAK_Marauder`). Weapon names need the id stripped.
- `seat_name` is the seat entity (`DRAK_Marauder_Seat_Pilot_948031347813`).
- LIVE has no master-mode field. Switching to NAV shows as `annunciators.shld` going OFF and
  `annunciators.qdrv` going NOMINAL in the same frame, with shield power dropping out.
- `g_meter.max` is the ship's G limit, not a session peak. It changes with flight state:
  11.0 landed and 19.07 in flight on the Marauder, a few single frames at 1.9 in NAV.
  Missing when the ship is powered down.
- `boost.critical` is true when reserves are near empty. `boost.reserves` went down to 0.0008.
- `hydrogen_fuel` / `quantum_fuel` are 0-1 fractions.
- Thirst drops about 1 point per 90 s while flying.

## Flight session, 2026-11-24 (LIVE 4.10)

Two raw captures, Drake Marauder: take-off, boost, NAV, NAV to SCM drop, landing, leaving
the seat. Trimmed copies are the test fixtures in `tests/fixtures/telemetry/`, wallet
balance set to 1,000,000.

- The game serves two streams at once. CSR and the probe both got every frame.
- `g_meter.current` reads far above `g_meter.max` on mode switches and contact. NAV to SCM
  drop (1073 to 766 m/s in 0.6 s): 76 G with the limit at 19.07. Touchdown: one frame at
  56.5 G, neighbours 2.5 and 0.8. Real pulls topped out at the limit, 19.07.
- `hydrogen_fuel` disappears at power-down, about 2 s after landing, while the vehicle frame
  is still there. Missing fuel is not empty fuel.
- `is_landed` turns true 2-3 s after contact. No bounce: one landing, one change.
- Leaving the seat: the vehicle frame goes, `ACTOR_LEAVE_SEAT` arrives on the same frame,
  `locomotion` reads ON_FOOT about 5 s later.

## Not in the stream

Position, location name, target, kills, missions, inventory, cargo. The Game.log stays the source for those.

## Power Pips By Key Press

The stream has no pip values and the game has no telemetry action for pips. `sc_keys.py` presses the player's power keys.

- Defaults: F5 weapons, F6 engines, F7 shields. Tap adds one, hold is max. Left Alt with the same key takes one or goes to
  min. F8 resets. Rebinds come from `actionmaps.xml`.
- Timing: tap 0.05 s, hold 0.6 s, 0.07 s between keys. A preset is F8, then min and minus, then plus, then max.
- Keys go out only while `StarCitizen.exe` owns the front window, checked before every key.
- The bars are Kestrel's count from the last preset or RESET. They clear in another ship, and when a preset stops halfway.
- Shown are steps from the reset (+1, -2, MAX, MIN), no pip count. A Centaurus has 4 weapon, 6 thruster and 8 shield blocks with
  the reset at 1, 2 and 1, its two lowest shield blocks seem to cost 2 each (user's pictures, 2026-12-28). Presses beyond a column's
  end still count as steps. One less than MAX is unknown and shows as a dash.
- A max can take pips from the other groups in the game. The bars don't show that.

Not tested in the game yet:

- Is 0.6 s long enough for a hold.
- Does F8 give the same starting point on every ship.
- Do taps 0.07 s apart all count.

## Position

`sc_screen.py` reads r_displayinfo, `sc_where.py` turns it into a spot on a planet and waits for `/showlocation`.

- The zone lines have your position from the star (Root and SolarSystem) and from the middle of the planet, to 0.1 m.
- `sc_zonetext.py` reads them without Windows' text recognition: fixed letters, fixed places, compared with the picture behind.
  Two frames on top of each other blur the last decimals. The number stops there and `err` says how exact it is (`pos_err` for
  the star's numbers). Windows' recognition is asked when no line is found. Measured at 3840 x 2160 only: 11.25 px a letter,
  19.5 px a line, which is 1.5 times 13. For other screens it tries as high as the picture, 13 px, 19.5 px and steps of Windows'
  scaling. When Windows sees the text and no size fits, the size is measured, three times at most for a screen.
- Windows reads 0 as e or o and 5 as S. A number counts as a whole or not at all. Two passes over the same picture have to
  agree, or the planet's line has to match the star's: same z, same distance from the middle.
- Both lines at once give the planet's turn. Kept in `csr_planet_turns.json`, a changed one replaces it. Only Nyx I ships with CSR.
- `/showlocation` copies `Coordinates: x: y: z:` in metres from the star. Without the planet's turn it is only a position in space.
- Tried with drawn pictures at 1080p, 1440p and 4K: 18 of 18 on calm backgrounds exact, 0 of 27 wrong. On a very busy
  background only 4K was read. 0.12 to 0.3 s per look.

Not tested in the game yet:

- The real font and motion blur, on foot and in flight.
- `r_displayinfo 1` shows the zone lines and the player count (2026-12-30, one PC). Video memory was not read in nine minutes at level 1, at level 4 it is there. No screenshot of level 1 yet.
- Do the planets keep their turn over a patch.
- Position inside stations and aboard a moving ship.
