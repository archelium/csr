# Kestrel K-7, livelier: three directions

Status: A · Holo Bay approved and built (2026-12-22) in `sc_slate.py`: `SLATE_HOLO_MODEL_JS` (data mapping, tested in
`tests/test_slate_holo.py`), `SLATE_HOLO_CSS`, `SLATE_HOLO_JS`.
Final mock: `.superpowers/brainstorm/kestrel-alive/final/` (local, git-excluded), made by `build_final.py` from the real
`slate_html()`, the LIVE 5.0 frames and `holo.js`. First-round mock: `directions.html` in the same folder.

## Final design: Holo Bay on the current K-7 page

Everything stays as the current page draws it: housing, rail, threat strip, map, YOU rings, instrument cluster with the
heading tape, deck keys, combat view, phone layout. The mock runs the real page code on the 5.0 frames. Only the ship
picture changes.

### DEFENSE card (tablet)

- The SVG ship, its hull fill and the shield arcs are replaced by a canvas hologram. The face % labels, HULL and GUNS
  stay where the page puts them.
- Projector floor: emitter rings, a light cone, a compass ring fixed to the world (N away from you, E right).
- Heading: the ship turns with `heading`. A white bug on the compass ring marks where the nose points. An HDG box
  top-left shows the number (`219°`), same as the tape in the cluster. Turret and copilot seats get no heading from the
  game: box shows `—`, ship holds a fixed 3/4 view, tag says "heading in flying seat only".
- Shields: a wire shell around the ship, each face coloured by its value (cyan, amber under 60, red under 30). A face that
  drops sends a ripple out from that side. Bubble ships ripple from a random side. NAV with all faces at 0: shell goes
  grey and dashed, tag "SHIELDS 0 · NAV mode".
- Hull: the whole hologram is tinted by hull % (cyan, amber under 70, red under 35) and flickers when hull drops.
- Gun spots: same placement as today's SVG (game hardpoints, else name rules). Lit when ready, grey when not.
- Turret seat: a green ring with a "YOU" tag on the turret you sit in.
- Gear: legs extend and retract over ~2.5 s on DEPLOYING / RETRACTING. Wings fold on the parts-built model only.
- Quantum: spool ring fills on the floor while ALIGNING, tag `QT SPOOL 64%`. TRAVELING: full ring, streaks up the cone.
- Missile lock: the floor glow turns red, tag `MISSILE LOCK`. The page's own combat view opens as it does today, the
  hologram moves with the DEFENSE card into it.
- Top-right tag says which geometry is drawn: `GAME OUTLINE` or `PARTS-BUILT`.

### Phone

The glance card's mini silhouette becomes a 132×112 hologram with the shell, compass ring and heading bug, plus an
`HDG 255°` readout. Everything else on the phone page is unchanged.

### On foot

The last-ship card's silhouette becomes a small turning hologram of the ship you left.

### Geometry

- Default: loft of the top-down outline CSR already ships (`SHAPE`), plate per slice plus a fuselage hump, height from
  `SDIM`. Gun spots from the same hardpoints.
- Fallback, same renderer: parts-built from `SDIM` and the class template. Used for ships without an outline, or for
  every ship if the game-derived outlines get pulled from public releases. The mock has a switch for both.
- Licensing: the user's call is to use game-derived geometry (personal use in a small Discord group, no money). The CSR
  repo and its releases on GitHub are public. The parent session is raising that with the user. The design works either
  way.

### Motion and reduced motion

Bob, scan line, ripples, streaks and the turret pulse are off under reduced motion (the device's prefers-reduced-motion
setting, like the rest of the page; the slate has no settings of its own to hang a switch on). Heading still turns the ship. Ripples become a short flash on the face.

### Cost

- `holo.js` in the mock: ~19 KB unminified with its CSS. Page goes from 316 KB (2.0.0-beta.5) to ~337 KB, under the 450 KB test.
- Draw time on the dev PC at tablet size: 0.8 ms (game outline, 808 triangles), 3.3 ms (parts-built). Mid-range tablet
  estimate 3–8 ms, inside 60 fps. Build plan: cap DPR at 2, 30 fps when nothing changed for 10 s, stop when hidden.

### Deck keys (as released in 2.0.0-beta.5)

The mock now runs the deck from 2.0.0-beta.5 (main 3b7bf7f: `guardTap`, `sdBar`, `AP_STEPS`). Holo Bay doesn't change
it. Same key shapes as today: dark keycap, LED bar on top, label, small state line.

- Tap keys send on tap, then ignore taps for ~1 s.
- Sent: state line `sent` while waiting for the stream. Confirmed: the watched state moves, `done`, then the key's lit
  look. No effect: 5 s with no change, `no effect` for 3 s.
- Keys the stream can't confirm (wings, ping, hail, ATC, on-foot keys, emotes) flash `sent`. So does VTOL on ships that
  send no VTOL state (Galaxy).
- Refused: `actions off` on the key, plus a toast: "Turn on Game Telemetry Actions in Options > Comms, FOIP, VR & Head
  Tracking."
- Danger keys (self-destruct, eject, emergency exit) have a cover. First tap: solid red, pulsing, label CONFIRM, state
  line `tap again · self-destruct`. A second tap within 4 s sends. Otherwise the cover closes by itself.
- Self-destruct countdown: the whole screen pulses a red vignette (1 s), a countdown bar sits on top with CANCEL, and the
  key turns into a light CANCEL key with dark red text, `41 s · tap to stop`. One tap cancels. Timer from the ship
  (Galaxy 60 s, Corsair 45 s).
- PING is a split key, PING | AUTO. AUTO steps off → every 3 s → 2 s → 1 s → off.
- Missile mode and leave seat are gone. Wings is one cycle key.
- On foot: MOBIGLAS, STARMAP, HELMET, FLASHLIGHT, VISOR, EMOTES. EMOTES opens a picker with 34 emotes. Phone: MOBIGLAS,
  STARMAP, HELMET, EMOTES.

In the mock the frame shim answers `POST /api/telemetry/action` (OK, or ACTIONS_OFF with the review switch) and changes
the stream ~0.5 s later, so keys confirm the same way they do in game. Quantum with no route set reads `no effect`.

### What changes in `sc_slate.py` (when building)

- New JS block: mesh builders (outline loft, parts), renderer, shell, overlay (`#holoCv`, `#holoHdg`, tag) in
  `.defrow`, phone glance canvas, last-ship canvas. Reads `MODEL`, `SHAPE`, `SDIM`, `DG`, `myTurretObj`.
- CSS: hide the SVG ship parts under the canvas, keep `#defsvg` and its text (tests look for `id="defsvg"`).
- While the page asks you to pick your turret (candidate markers), the 2D view comes back: the tap targets live there.
- Tests: `test_size` stays under 450 KB, check `holoCv` hooks present. `tools/slate_audit.js`: hologram drawn at every
  audited size, no overlap with the face labels.

---

# First round (for reference)

## Intent

The slate works but feels static next to other telemetry apps. The user wants Kestrel to feel alive: a ship you can see
in 3D, instruments that move like hardware, real animation for quantum, gear, wings, airlock, hits and alarms.
Kestrel keeps its own identity: the K-7 housing, glass in metal bezels, physical keys, the approved layout. No other
app's look, no CIG branding.

## What the motion can hang on (5.0, checked against the SDK proto and the 2026-12-21 session)

| Motion | Field | Note |
|---|---|---|
| Ship yaw in the 3D view | `flight.instruments.heading` | Yaw only. No pitch or roll in the stream (only force-feedback axes, empty without an FFB device). |
| Shield shell per face | `shields.faces` F, B, L, R (1, 2 or 4) | Bubble ships send 1. Faces drain to 0 in NAV: draw the shell as "off", not red. |
| Hit ripple | a drop in one face + `annunciators.hit` | No hit direction otherwise. The face that dropped is the side. Bubble: ripple at a random spot. |
| Hull tint | `health` | Whole-ship tint only (user decision: no per-part HP). |
| Quantum | `quantum_travel.state`, `spool_ratio`, calibration | ALIGNING = spool ring + calibration ring, TRAVELING = streaks, COOLDOWN = rings drain. Speed reads a flat 112 m/s in QT: dial shows QT instead. |
| Gear, VTOL, wings | `flight.state.gear / vtol / transformation` with DEPLOYING / RETRACTING | Real in-between states. Wings take ~10 s in game. |
| Doors | `doors.open_state / lock_state` | |
| Airlock | on-foot `ActorEnvironment` pressure | Empties in ~2 s, refills in ~6 s, live. Seated readings are always the cabin. |
| Alarms | `annunciators.misl / prox / hit` + 10 system lamps | |
| Turret seat | `seat_name` → turret hardpoint | Already mapped for 62 ships. |
| Guns | `WeaponState` ready / powered | No ammo, no heat, no per-gun position from the stream. |

## Directions

### A · Holo Bay (recommended)

DEFENSE becomes a projector well: emitter rings at the bottom, a light cone, the ship floating as a 3D hologram.
Shields are a wire shell around the ship, lit per face, with hit ripples from the face that dropped. Hull % tints the
ship cyan → amber → red. Gun spots and the turret seat ("YOU" ring) sit on the model. Gear legs extend, outer wing panels
fold on their hinge. Yaw follows heading, slow idle drift on top. In QT the spool and calibration rings wrap the
hologram, then stars streak behind it. The rest of the slate keeps today's layout with a shared motion layer: sprung
needles, tank levels that ease, toasts that slide.

- Why: the 3D goes where the data is (shields, hull, guns, turret). Layout and identity stay as approved.
- Phone: the holo card replaces the DEFENSE card at full width, same drawing.

### B · Analog Panel

No 3D. The ship stays a top-down plan inside a scope with a sweep beam. Shields are four arcs of 10 lamps each.
Everything moves like hardware: stiffer springs with overshoot on needles, rolling drum digits (heading), lamps that warm
up and fade, gear and wings as hinge-arm diagrams, airlock as a pressure gauge. A hit tilts the plan for a moment.

- Why: cheapest to run, closest to today, works on any phone.
- Weak spot: no 3D ship, which is the main thing the user asked for.

### C · Chase Cam

A wide chase view of the ship across the top of MAIN seated (map moves into a smaller NAV card). Solid shaded ship seen
from behind, stars drift with speed, engine glow scales with speed, QT turns the card into a streak tunnel. Alarms light
the whole bezel edge. Combat shows the shield shell around the chase view.

- Why: the most "alive" and cinematic.
- Weak spots: changes the approved layout, the camera hides the ship's flanks (left/right faces), and the always-moving
  starfield is the biggest battery cost on phones.

## 3D approach

Recommended for A and C: a hand-rolled renderer on canvas 2D. Mesh projected per frame, back faces culled, painter's
sort, flat shading. Shield shell drawn as lat/long line segments. No WebGL, no library.

- Code: ~8.5 KB unminified in the mock for mesh builder + renderer + shell. Expect 10–14 KB in the page with templates
  and the motion layer. The page is 305 KB today against the 450 KB test limit.
- Cost: 0.4–0.9 ms per frame on the dev PC for ~650 triangles + the shell. A mid-range tablet runs JS ~5–8× slower:
  ~3–7 ms, inside the 16.7 ms budget for 60 fps. Phones: cap canvas DPR at 2, drop to 30 fps when nothing changed for
  10 s, stop drawing when the page is hidden.
- WebGL by hand (~10–15 KB) buys per-pixel glow and more triangles. Not needed at this triangle count, and adds
  context-loss handling on mobile Safari. Keep as a later option.
- Three.js: `three.module.min.js` is ~650–700 KB. It doesn't fit the 450 KB page. Serving it as a separate route would
  work but means a large vendored dependency and a heavy first load on phones. Not recommended.

## Ship geometry and licensing

What exists: `sc_slate_ships.py` (generated, served per ship by `ship_payload`, outside the page budget) already
carries top-down outlines and hardpoint x/y from the game models (`SHAPE`, via unp4k + cgf-converter), plus
scunpacked Length/Width/Height (`SDIM`) and per-ship caps (wings, VTOL, turrets).

What the licenses say (SDK 5.0.4):

- `LicenseRef-CIG-Assets` covers only the SDK's own `assets/` folder: one icon (`assets/telemetry-viewer/icon.ico`).
  It says nothing about Data.p4k content.
- Developer Terms §3: no game artwork is licensed except what the terms name. "Any other asset or use needs RSI's
  written permission."
- So: shipping meshes extracted from the game needs RSI's written permission. The same reading probably applies to the
  top-down outlines CSR already ships. That's a decision for the user (see Open questions).

Mesh options, in order:

1. Procedural (mock does this): fuselage loft + wing slabs with a fold hinge + pods + fins + bridge, sized from
   `SDIM` L/W/H and the existing fighter / hauler / capital template, wings folding only where caps say the ship has
   moving wings, gear leg count from the class. No game assets. Generic, every fighter looks alike-ish.
2. Outline-driven procedural: loft the top-down `SHAPE` outline with a height profile. Looks like the real ship from
   above. Uses game-derived data, same licensing question as today's outlines.
3. Decimated game mesh (~300–800 triangles, quantized, ~6–15 KB per ship, served by `ship_payload`): best look. Needs
   RSI's written permission (legal@cloudimperiumgames.com).
4. Built on the player's PC from their own install: no redistribution, but CSR would have to bundle unp4k and
   cgf-converter and run a long first extract. Still a "use" the terms don't name. Not for 2.0.

Recommendation: ship option 1 now, ask RSI about 2 and 3, swap the mesh source later without touching the renderer.

## Motion rules

- Every animation is tied to a field change. Nothing moves to fake activity except the slow holo idle drift and the
  scope sweep, both off under reduced motion.
- Springs for needles (A, C: soft; B: stiff with overshoot). Deployment states animate between DEPLOYING and the end
  state using the game's own timing (gear ~2.5 s, wings ~10 s).
- Toasts slide in from the strip and out after ~4 s. Alarm states: strip chip blinks (all), bezel edge pulse (C, and A
  for missile lock).
- Reduced motion (`prefers-reduced-motion` and a slate setting): no idle rotation, fixed 3/4 view, needles jump,
  ripples become a one-frame face flash, chips and bezel go steady instead of blinking, no starfield movement.
- 60 fps target, 30 fps idle, 0 when hidden.

## What changes in `sc_slate.py`

| | A | B | C |
|---|---|---|---|
| DEFENSE | `#defsvg` stays as the 2D fallback (tests look for it). New `<canvas id="defgl">` over it, drawn by the renderer. | `#defsvg` gets the scope, lamp-ring shields, sweep. | Same canvas as A, moved to a wide chase card. |
| Instrument cluster `#hudsvg` | Spring needle, QT spool rings around the dial. | Spring needle with overshoot, drum digits, lamp fades. | As A. |
| Ship state | Gear / wings / doors progress bars from deployment states. | Hinge-arm diagrams. | As A. |
| On foot | Airlock pressure as a chamber that empties, last ship as a small holo turntable. | Airlock gauge, O2 needle. | As A. |
| Layout | none | none | MAIN seated grid changes, map shrinks. |
| New JS | renderer + mesh builder + motion layer, ~12 KB | motion layer, ~6 KB | renderer + starfield + layout, ~16 KB |
| Data | none new: `SDIM`, template, caps, `SHAPE` hardpoints for gun spots | none | none |
| Tests | `test_size` stays < 450 KB. Add: canvas present, reduced-motion CSS present. `tools/slate_audit.js`: render the canvas at each audited size, check frame time. | `test_size`, audit | as A, plus audit for the new grid at 8 tablets x 2 rotations |

## Open questions for the user

1. Which direction: A, B or C (or A with C's quantum tunnel inside the holo card)?
2. The top-down outlines CSR already ships come from the game models. Keep them, swap them for procedural shapes, or
   ask RSI first?
3. OK to email RSI about decimated ship meshes? That's the user's call and their account.
