# Kestrel K-7: air, heart rate, real ship models

Status: mockups for the user's review (2026-12-22, on 2.0.0-beta.8). Nothing built.
Mock: `.superpowers/brainstorm/kestrel-alive/` (`build_final.py`, `vitals.js`, `meshtool.py`, `meshes/`), local only.
It runs the real 2.0.0-beta.8 page with the changes below patched in.

Asked by the user, playing on beta.8:
1. Breathable air should be more visible, in the cockpit and on foot.
2. Heart rate should animate and change colour as it goes up.
3. The 3D model should be closer to the real ship.

## 1. Air

What the game sends: in a seat, `breathable_atmosphere` and pressure are the cabin's. On foot and on EVA they are
outside your suit. On EVA a missing value means false.

- **Air band.** The small AIR lamp gets a full-width band:
  - Cockpit: the CABIN row of the flight cluster. `CABIN AIR · breathable` or `NO CABIN AIR · helmet on`, with
    `vacuum out` or the outside density on the right.
  - On foot: the OUTSIDE row of the SUIT cluster. `AIR · breathable` or `NO AIR · helmet on`, with the outside
    temperature.
  - Phone: on top of the glance card. Always on foot, in a seat only when the cabin has no air. On foot it also carries
    the heart rate.
- **Top strip (tablet).** The same band, wide, whenever air isn't OK: venting, repressurising or none. It covers the
  ticker while it shows.
- **Colours.** Green breathable, amber while pressure moves, red with a glow for none.
- **Pressure moving.** Pressure falling faster than 0.08 atm/s reads `VENTING 0.42 atm ↓`, rising reads
  `REPRESSURISING 0.60 atm ↑`. Amber chevrons run in the direction of the change. That's the airlock cycle (empties in
  ~2 s, refills in ~6 s on 5.0).
- **To none.** The band flashes 3 times, the whole card edge lights red for ~2 s, and a toast: "No air. Helmet on." (in
  a seat: "No cabin air. Helmet on.").
- **Back to air.** A green sweep across the band, toast "Air breathable." / "Cabin air back."
- **Reduced motion.** No flashing, sweep or chevrons. The colours and text change the same way.

## 2. Heart rate

`actor.vitals.heart_rate`, e.g. 59–70 bpm resting.

- **Bands** (approved by the user 2026-12-22; the colour changes as the rate rises):

  | bpm | band | colour |
  |---|---|---|
  | ≤ 49 | LOW | amber |
  | 50–99 | REST | green |
  | 100–139 | UP | yellow |
  | 140–169 | HIGH | orange |
  | ≥ 170 | MAX | red, more glow |

- **On foot.** The HEART tile in the SUIT cluster becomes an ECG that beats at the real rate (one P-QRS-T per beat,
  2.6 s window), band name in the corner, bpm in the band colour.
- **Seated.** The YOU card's HEART ring takes the band colour. The bpm in the YOU header gets a heart that beats at the
  real rate.
- **Phone.** A beating heart with the bpm on the air band.
- **Reduced motion.** The trace stands still (same spacing for the rate), no beating heart. Colours stay.

## 3. Real ship models

### What CSR can get

- `D:\SC-Extract\gltf` has only ground vehicles and bikes. The ships' outlines came from the full exterior models in
  `D:\SC-Extract\Data`, converted with cgf-converter (`shipbatch.py`).
- The game's own `_lod1`…`_lod5` files look like the obvious low-poly source, but they don't work. Each converts to one
  node with the parts in their own local frames, unassembled: the Corsair comes out 68 m long and 29 m tall against
  53 × 30.
- The full models are assembled correctly but heavy: Hornet 110 k triangles, Galaxy 819 k, Corsair 1.29 M.

### Pipeline (spike: `meshtool.py --full`)

1. Read the full glTF, hull parts only (same skip list as the outlines: interior, glass, lights, decals, helpers).
2. Pre-cluster vertices on a 256-cell grid.
3. Keep only faces seen from outside: depth-buffer from 26 directions, drop the rest. Interior and hidden shells go.
4. Quadric edge collapse down to 1,500 triangles.
5. Quantize to 12-bit, axes as the hologram uses them.

| Ship | Source tris | Visible after step 3 | Final | JSON | gzip | Build time |
|---|---|---|---|---|---|---|
| Hornet Ghost Mk II (ANVL_Hornet) | 110,508 | 10,175 | 1,499 | 38.6 KB | 14.6 KB | 6 s |
| Galaxy | 819,216 | 26,181 | 1,500 | 48.3 KB | 19.9 KB | 18 s |
| Corsair | 1,292,651 | 27,834 | 1,500 | 45.3 KB | 18.2 KB | 27 s |

### Higher tiers (user asked for more detail)

Same pipeline with a finer pre-cluster (640 cells) and visibility pass (512 px), decimated to 5k, 10k and 20k. The
Hornet tops out at 18,111: that's every face visible from outside.

| Tier | Hornet gz | Galaxy gz | Corsair gz | All 278 ships (JSON gz / binary est.) | Draw, dev PC (measured) | iPad M4 (est.) |
|---|---|---|---|---|---|---|
| 1.5k | 14.6 KB | 19.9 KB | 18.2 KB | ~4.9 MB / ~3.7 MB | ~1.7 ms | ~2 ms |
| 5k | 41.3 KB | 59.3 KB | 58.5 KB | ~15 MB / ~11 MB | ~5.5 ms | ~6 ms |
| 10k | 79.8 KB | 110.2 KB | 109.5 KB | ~28 MB / ~21 MB | ~10.7 ms | ~12 ms |
| 20k | 158.8 KB | 205.2 KB | 205.9 KB | ~53 MB / ~40 MB | ~22 ms | ~25 ms |

- **Draw time.** Measured with the canvas 2D renderer Holo Bay uses today, one ship, on the dev PC. The hologram adds
  ~0.5 ms for the ring and shield shell. Cost grows linearly with triangles. A frame at 60 fps has 16.7 ms.
- **iPad M4.** Estimated from the dev PC, not measured. Its per-core speed is about the dev PC's, and canvas 2D cost is
  per triangle on the CPU. A mid-range phone is ~3× slower than either.
- **Totals.** These use the three ships' average, so they're an upper bound: most of the 278 ships are smaller and cap
  lower. Binary is 16-bit vertices and faces with zlib, about 25% smaller than gzipped JSON.
- **Build time.** 5k–20k take 15 s (Hornet) to 60 s (Corsair) a ship. For the fleet, 2–4 h, once per patch for changed
  models.

**Recommendation: 5k on tablets, 1.5k on phones.**

- 5k shows the panel lines, intakes and fins the 1.5k hull loses. On an iPad it leaves ~10 ms of the frame for the rest
  of the slate.
- Phones, the phone glance card and the last-ship turntable stay on 1.5k.
- Pick by device (phone layout = 1.5k, tablet layout = 5k), plus a setting, "Ship detail: Standard / High", to force
  either.
- Both tiers ship: ~19 MB of gzipped JSON in the exe, ~15 MB as binary. The page only fetches the one it uses, ~55 KB a
  ship for 5k.
- 10k and 20k only make sense with a WebGL renderer, where 20k triangles cost well under 1 ms on the GPU. That's a
  renderer swap (~8–10 KB hand-rolled, plus context-loss handling on iPad Safari), and the exe would grow by 20–40 MB.
  Not for 2.0.

### How it would ship

- **Data.** A new generated file, `sc_ship_meshes.bin`: per class, 16-bit vertices and faces, zlib. About 14–20 KB a
  ship, ~4–5 MB for all 278 ships with a pilot seat. It goes in the exe next to `sc_slate_ships.py`.
- **Serving.** `/api/telemetry/ship?c=CLASS` adds `mesh` (base64, ~20 KB). It loads once per ship change, like the
  outline today. The page stays under 450 KB: only the decoder (~1 KB) goes in the page.
- **Fallback.** The outline loft, then parts-built.
- **Build.** `tools/build_ship_meshes.py`, same inputs as the outline batch (unp4k extract + cgf-converter). ~10–30 s a
  ship, 1–2 h for the fleet. The weekly watch flags changed models; only those rebuild.
- **Variants.** Variants share the base hull, like the outlines (the Ghost Mk II uses ANVL_Hornet). Moving parts (wings,
  gear) are baked in their default pose.

### Cost on an iPad

- Today's outline loft is ~800 triangles, 0.8 ms per frame on the dev PC. 1,500 triangles is about 1.5 ms there, ~4–8 ms
  on a mid-range iPad: inside 60 fps, and the hologram drops to 30 fps when idle.
- The phone glance and the last-ship turntable can take a second, ~600-triangle mesh (+6 KB a ship) if a phone
  struggles.

### Licensing

The user OK'd game-derived geometry for their group. These meshes are much closer to CIG's artwork than outlines are,
and CSR's repo and releases are public. The parent session is raising that with the user.

## What changes in `sc_slate.py` (when building)

- **Air.** The CABIN and OUTSIDE rows of the two cluster SVGs become band slots. The band is a persistent element over
  the SVG: the clusters redraw every poll and would restart the animation. Band, strip band, phone band, and transition
  toasts from `breathable` + `pressure` with a 1.5 s pressure history.
- **Heart rate.** `hrBand()`. ECG canvas over the HEART tile slot. HEART ring colour. A beating pill for `.hrx` and the
  phone band.
- **Ship models.** `holoReal()` decoder in `SLATE_HOLO_MODEL_JS`. `getMesh` prefers `SHIPS[k].mesh`, the tag reads
  GAME MODEL. `sc_slate_ships.ship_payload` adds `mesh`.
- **Tests.** Band and heart-band mapping in Node like `test_slate_holo.py`, mesh decode round trip, payload size per
  ship.
