# What VerseMFD and Spooner Systems Do, and What CSR Can Learn

Read on 2026-12-27. Source code read, no program downloaded or run. Nothing here was tested in the game.

| App | Source | Version read | What is public |
|---|---|---|---|
| Spooner Systems | [SpoonerSystems-Beta](https://github.com/citizenspooner/SpoonerSystems-Beta) | 0.2.5, commit `fdd2a95` | Window app (C#) and pages (JS, minified). The service is compiled (`server/dash_server.pyc`), known only from its text strings, the readme and the license text |
| Spooner map beta | [SpoonerSystems-MapBeta](https://github.com/citizenspooner/SpoonerSystems-MapBeta) | commit `bb9e1c0` | Release notes and file list read. Folded into 0.2 |
| VerseMFD | [verseguide/VerseMFD](https://gitlab.com/verseguide/VerseMFD) (GitLab, not GitHub) | 1.4.1, commit `bf5a526` | Modules, panels, themes, page logic. The app itself is closed |
| VerseGuide Desktop | [verseguide/VerseGuide-Desktop](https://gitlab.com/verseguide/VerseGuide-Desktop) | commit `7e97a81` | Everything (Rust) |

VerseMFD does not read the position itself. Its sister app VerseGuide Desktop does and passes it on
(`modules/verseguide/main.js`). "versedMFD" was taken to be VerseMFD, no other app of that name turned up.

## 1. /showlocation

### How it works in each app

| | VerseGuide Desktop | Spooner Systems |
|---|---|---|
| Who types it | The player | The player, or the app after a button press |
| Way into the app | Clipboard. Windows reports each change, the text is read only when the game copied it or is in front (`app/src/win/clipboard.rs`, `wndproc`) | Clipboard. The license text says it looks for that exact wording only, while the game runs. The reading is in the compiled service |
| What the button does | None | ENTER, CTRL+V, ENTER in the game's chat, 0.6 s after the chat opens. Once per press, at most every 3 s, only with the game in front (`src/SpoonerSystems.cs:304-335` `Locate`, `:4952` `OnLocate`) |
| How often | When the player types it. Its server takes 5 a minute, 50 an hour | When pressed or typed |
| The player's clipboard | Overwritten by the game | Overwritten twice: by the app with the command, then by the game. Not restored |
| Chat | Nothing shows in the game after sending (Spooner's own instructions, `app/app-js/map.js`) | Same |

What the game returns: `Coordinates: x:… y:… z:…` in metres from the star, in the star system's frame.

- It does not say which system. Pyro and Nyx both have the star at 0, 0, 0. VerseGuide takes the system from telemetry
  (`app/decoder/showLocation.js` `placeSystem`). CSR knows the system from the log.
- On a planet it needs the planet's turn at that second. Nyx I turns about 700 m a second at the equator, so 0.1 s off is
  70 m off. VerseGuide checks the time against a time server and shows the possible error (`worker.rs` `uncertainty_m`).

What breaks (from their code and release notes): the game isn't in front, the game runs as administrator, the clipboard
is busy, the game ignored letters sent as text (Spooner pastes instead), the button typed nothing (map beta 0.1.82.2 added
"it now says why"), the last position is out of date after a quantum jump or respawn (`telemetry.rs` `jump_frame`, `mark_left`).

### Why they use it

1. Neither says so directly, this is the reading of their code. `/showlocation` needs no console command, no text on the
   screen and no text recognition. It works in any language and resolution.
2. **Spooner uses both.** MAP > EXACT SPOT reads `r_DisplayInfo` off the screen like CSR, off by default, since 22 December
   (`src/SpoonerSystems.cs:627-733` `PosReader`, `:841-863` `ReadPos`, `PosStep`). LOCATION CHECK is the way without it.
3. VerseGuide only needs a start point. From there it follows speed and heading from telemetry (below).

### Compared with ours

| | CSR, `r_displayinfo 4` | `/showlocation` |
|---|---|---|
| Exactness | Whole kilometres. The game prints 0.1 m, `POS_RE` and `ground_in` in `sc_screen.py` drop the decimals | Centimetres in space. On a planet tens of metres, from the clock and the planet's turn |
| Space | Yes | Yes, also in a jump (tested by the user on 2026-12-25) |
| Planets and moons | Nyx I only on the map. `GROUND_R` is 900-1300 km, `SURF_SUN` has one planet | Any with a known turn |
| Stations, aboard ships | The star-system line should show there too. Not tested | Spooner tells players to use it inside stations. Not tested here |
| Updates | 0.7 s apart at first, then every 5 to 15 s while the text is up | One per command |
| Load | About 80 ms per look at 1440p, plus about 420 ms when it has to clean the picture for the planet's line. Measured on this PC with a drawn picture, without the game | None |
| Effort | One console command, then hands off | One chat command per position |
| Clutter | Text in the corner while it's up | None. The clipboard is lost |
| Fails on | Bright backgrounds, another window in front, no Windows text recognition | Typing while flying, a forgotten update after a jump |
| Language | The zone lines are the same in every language as far as known. Windows needs any recognition language | Independent |

The planet's own line on the screen turns with the planet. It needs no clock and no turn value, which makes the screen
the more exact source on the ground once the decimals are kept.

Built on 2026-12-27: points 1 to 3 below. See Position in `docs/telemetry/NOTES.md`.

### Recommendation: keep ours, sharpen it, add /showlocation as a second source

1. **Sharpen the screen reader.** Keep the decimals. Compare several readings of one picture instead of pictures seconds
   apart: the decimals then agree while moving too. Take the planet's name from its zone line (`Zone: OOC_Stanton_2b_Daymar`)
   and its radius from `sc_poi_data.BODIES`. Spooner does all three. Its message says level 1 already shows the position,
   which would be less text than level 4. To check in the game.
2. **Listen for /showlocation.** The player types it, CSR reads the clipboard only when the text starts with `Coordinates:`
   and the game is in front. No keys sent. It fills the map when `r_displayinfo` is off.
3. **Carry the position on with telemetry** between readings, with the possible error shown.

A button that types the command, as in Spooner, can come later. It replaces what the player copied and interrupts the game's
input for about a second.

Turn values for the other planets: with both lines on screen at once CSR can measure them itself. For checking:

- Nyx I: Spooner's value is 0.035° from ours, 0.6 km on the ground. Two independent measurements.
- Stanton: Spooner and VerseGuide agree within 0.13° on all bodies but Yela (0.49°, 2.7 km).
- Pyro: they differ by 50 to 85°. VerseGuide's test file is from October, before 5.0. Spooner shifts all of Pyro by -85.23°
  and marks only Nyx I, Yela, Crusader, Hurston and Daymar as measured by itself (`map_orbit.js` `OURS`). Measure Pyro.

## 2. Ideas, Best First

### 1. Exact position on every planet and moon: yes
- **For the player:** the surface map works on 29 bodies with 4,449 places instead of Nyx I alone, to a few metres once the decimals are read.
- **How they did it:** Spooner `src/SpoonerSystems.cs:634` `PosReader.Settle`, `BodyOf`, `Agree3`.
- **Ours:** places and radii are there (`sc_poi_data.py`), the reader isn't. Theirs is much better.
- **Effort:** medium. One flight with `r_displayinfo` per system to check.

### 2. /showlocation from the clipboard: yes
- **For the player:** a position without text on the screen.
- **How:** VerseGuide `clipboard.rs`, `showLocation.js` `decode`.
- **Ours:** missing. **Effort:** small, after idea 1.

### 3. Position keeps moving between readings, with its error: yes
- **For the player:** one reading lasts a whole flight. It says "±300 m" and asks for a new one when it gets vague.
- **How:** VerseGuide `telemetry.rs` `track_frame` adds up speed and heading ten times a second, 1 % of the way as error,
  for up to 3 hours. It drops the position after a jump. `guide.rs` asks again at 500 m.
- **Ours:** `surfTrack` in `sc_slate_surf.py` does this for 45 s after a reading, without an error. Theirs is better.
- **Limit:** ship only. VerseGuide measured 3.5 km off after 380 km.
- **Effort:** small to medium.

### 4. Mission order across planets and systems: yes
- **For the player:** one order for all stops.
- **How:** Spooner `map_mission.js` `stops`: pickups before deliveries, every order tried for up to 8 stops, a system change
  counts as very far. `map_route.js` `time`, `jumpT` give the time per jump.
- **Ours:** `sc_plan.plan_route` plans several contracts at once and knows cargo, which theirs doesn't. It orders one body
  only and lists the rest under `elsewhere`. Join the two.
- **Effort:** medium. Among the user's top priorities.

### 5. Own markers, a way back, and where you died: yes
- **For the player:** save this spot, get led back. After a death the spot is saved by itself.
- **How:** Spooner `map_mark.js` `next` (jump, fly, close, there), `map.js` `LAST KNOWN DEATH`, short codes to share a spot
  (`toCode`). The marker keeps the server's name.
- **Ours:** missing. **Effort:** medium, needs idea 1. Start without sharing.

### 6. Import blueprints from other trackers, and tick by hand: yes
- **For the player:** blueprints from before the logs count too.
- **How:** Spooner `blueprints.js` `importEntries`, `importMatch`: SCMDB, Smart Citizen and plain lists. It only adds and
  lists what it couldn't match. DON'T HAVE IT marks one by hand.
- **Ours:** owned blueprints come from the logs only (`sc_csr_pages.py` `bpOwned`).
- **Effort:** small. Among the user's top priorities.

### 7. Shopping list for tracked blueprints: yes
- **For the player:** all materials still needed for the tracked blueprints in one total, ticked off as they come in.
- **How:** Spooner `blueprints.js` (STILL TO GATHER), `bpstore.js` `hunt`, `tick`, `move`.
- **Ours:** tracking is there, materials are not in `sc_blueprints.json`. They have to come from the game files.
- **Effort:** medium.

### 8. Find the telemetry port by itself: yes
- **For the player:** no "telemetry is off" when another program holds the port.
- **How:** the game takes the next free port. VerseGuide tries 2942 and the next three (`telemetry.rs:43-50`) and reads the
  port from Game.log. Spooner 0.2.5 fixed asking the wrong program over and over.
- **Ours:** always 2942 (`sc_telemetry.py` `PORT`), keys too. **Effort:** small.

### 9. "Need to Repair, Rearm or Refuel?" on takeoff: maybe
- **For the player:** a reminder while still at the station.
- **How:** Spooner 0.1.70, on the ATC call or takeoff. Known from the release notes.
- **Ours:** missing. Better only when fuel, hull or ammo is actually low. **Effort:** small.

### 10. Refinery orders read off the terminal, with a timer: maybe
- **For the player:** an alert when the order is done. The game's log says nothing when one is placed.
- **How:** Spooner `src/SpoonerSystems.cs:1964` `RefineryReader`, on foot at a refinery only.
- **Ours:** missing. **Effort:** large. 5.0 broke theirs for a week and times were misread. Adding orders by hand first
  would be small.

### Looked at, not recommended
- **Danger reports, beacons, parties, orgs** (Spooner): need a server, accounts and many users.
- **Free layouts, page rules, marketplace, plugins** (VerseMFD, Spooner EDIT LAYOUT): large, and Kestrel already switches
  its page by situation. VerseMFD's rules are a good model if it ever comes up (`mfds/landscape-16-9.json` `logic`).
- **Power pips:** neither has something Kestrel lacks. Same way, own keybinds.
- **Updates:** A Spooner release is about 940 MB. CSR's updater is smaller and undoes a bad version.
- **Tablet, sounds, ground warnings, sun times:** Kestrel has them. VerseGuide adds TOO LOW, fast and under a second of
  flight above the ground (`guide.rs` `warning`), a small extra.

## 3. Spooner's Website

[systems.citizenspooner.com](https://systems.citizenspooner.com/), read on 2026-12-27, version 0.2.5. Text and five of its pictures,
the videos not watched. It confirms the features above and shows how they look. The ranking stays the same.

- **Markers** ([picture](https://systems.citizenspooner.com/img/reel/map-2-markers.webp)): one row per spot with "59 km from
  Rayari Embleton Hub, 224°" and one big GUIDE ME button. Distance and direction from a known place reads better than coordinates.
  Worth taking over for idea 5.
- **Blueprints** ([picture](https://systems.citizenspooner.com/img/reel/mine-4-bp.webp)): recipe, missions that give it, the hunting
  list and the total still to gather, side by side on one screen. A good model for idea 7.
- **Map** ([picture](https://systems.citizenspooner.com/img/reel/map-1-jump.webp)): the services of a place as a row of labels
  (fuel and repair, medical, refinery), and a search for the nearest one.
- **Demo:** without the game the app plays sample data, so a new user sees every page at once.
- The screen reading question on the site names mining and refinery only. EXACT SPOT is in the license text and the code.
