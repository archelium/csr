# Changelog

All notable changes to **CSR — Citizen Service Record** are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/), and CSR
uses [Semantic Versioning](https://semver.org/) (MAJOR.MINOR.PATCH).


## [2.0.0] — unreleased

Telemetry and the Kestrel K-7 Flight Slate. Built and tested on Star Citizen 5.0 LIVE.
4.10 logs and recordings still work. This rolls up the fifty-five 2.0 betas below.

**Updating from 1.x:** replace `CSR.exe`, keep the `CSR-data` folder. The first start
re-reads every log once (a minute or so). The exe is about 13 MB. Ship, armor and gun models are downloaded when needed.

### Added
- **Kestrel K-7 Flight Slate.** A live screen for a tablet or phone beside your keyboard.
  Click **Kestrel K-7** at the top of the sidebar for a QR code, or **Open on this PC**.
  - **In a seat:** speed, fuel, G, IFCS, power, weapons, countermeasures, warnings,
    shields and hull. CABIN AIR shows the cockpit, the outside is judged by air density.
    A horizon shows your climb angle and height, about 20 updates a second.
  - **Quantum display:** spool, calibration, a QUANTUM JUMP button, then speed, time and
    distance left.
  - **Ground warnings:** SINK RATE, then PULL UP, early enough to stop. GEAR when you
    settle low without it.
  - **Low-value alerts:** what runs low grows, critical ones pop up as a card.
  - **MASTER WARNING** fills the screen when the power plant or the thrusters fail or the hull is about to go, with the
    failed parts lit up in a 3D view of your ship.
  - **Warning sounds** on the tablet or the PC, with a volume.
  - **WEAPONS and POWER pages:** weapon settings, power groups, flight assists and
    FLIGHT READY.
  - **Power pips (beta).** Bars and presets for weapons, thrusters and shields, sent with your own
    power keys.
  - **Downed, dead and back** screens, with your figure in the armor you wear, holding your gun or tool.
  - **Off a server** MAIN shows where the game is: Game Closed, No Telemetry, Main Menu, Joining or Connection Lost with
    its cause. The Kestrel emblem turns on the pad, with your last session, last ship and last contract around it. While
    joining the ring fills up to your usual load time, next to the new server's name, region, server FPS and ping. It
    turns amber when a join takes longer. Three seconds after you spawn the normal page is back.
  - **PERFORMANCE popup:** ping, lost packets, server FPS, your own FPS, frame and GPU time.
  - **Anti-AFK,** off by default. Opens mobiGlas after 5 minutes away.
  - **Tablets, phones and the Xeneon Edge** each get a layout of their own.
  - **Your ship in 3D** on MAIN, with the map around it, shields, hull and failed parts. Gear and doors move with the game.
    Drag to turn it, also from below. A double tap brings the view back.
  - **SURFACE and SYSTEM maps** of Stanton, Pyro and Nyx on MAIN. Tap a place on Nyx I for a route to it.
  - **SURFACE map of Nyx I** with your position, 640 named markers and the time to sunrise or sunset.
  - **Contract share and party invite alerts** with the seconds left to accept.
  - **Read off the screen (beta):** server name, player count, video memory and exact position.
  - **Holo Bay:** your ship as a turning 3D hologram from the game's own model, about
    20,000 triangles on the GPU. It turns with your heading. Shields are a shell that
    ripples from the side taking damage, hull % tints the ship, gear and wings move with
    the game, quantum spools on the floor, missile lock turns it red. Devices without
    WebGL get an outline hologram.
  - Ground vehicles, the Dragonfly, X1, Nox, Pulse, M60 and HoverQuad have 3D models
    too, built from all their parts: the MFC and MTC with their rear modules, the Spartan
    and Auxilia with their bodies, Cyclones with their module, rovers with their wheels.
    The Caterpillar keeps its outline.
  - **Combat:** TAKING HITS stays up 4 s after the game's hit light. MISSILE LOCK and
    proximity from the ship's warning lights. Ships destroyed nearby list who did it, and
    your own losses show in red with a SHIP LOST alert.
  - **Crew and gunner seats:** the turret panel shows the flight data the game sends crew:
    speed, altitude, mode, boost and the jump in progress.
  - **On foot and EVA:** health, oxygen, food, water, injuries, suit temperature, what you
    hold and your loadout. A wide AIR band goes green, amber while venting, red with
    "helmet on". The heart rate beats at your real rate, coloured LOW, REST, UP, HIGH, MAX.
    Injuries clear when you die.
  - **Maps:** SYSTEM and LOCAL. The map follows your system and opens LOCAL at a planet or
    moon with stations around it. Missions are pinned where their objectives point. A
    picked QT route shows its fuel, then its name and a line once the drive spools.
    Lagrange points, transit points, breaker stations, comm arrays and other QT points
    come from the game files.
  - **Quantum:** YOU moves along the route during a jump. A cut-short jump leaves a ≈ YOU
    marker where you dropped out.
  - **Missions:** objectives with their state, giver, standing, rep and blueprint chips.
    Finished, failed and abandoned contracts leave the list.
  - **Notices** show once, then stay in the bell and on FEED. Party invites, friend
    requests and shared contracts wait as cards until you answer in game.
  - **Last ship** keeps its fuel and hull after you power down, and survives reloads and
    restarts.
  - **Ship data for 321 vehicles,** hover bikes and ground vehicles included: seats, guns,
    components, eject seats and self-destruct timers. Bikes and rovers get their own
    speed band and keys.
- **Kestrel keys send to the game.** Turn on Game Telemetry Actions in Options > Comms,
  FOIP, VR & Head Tracking.
  - Ship: gear, doors, locks, lights, wings, VTOL, NAV/SCM, quantum, ping, hail, ATC,
    power, IFCS and set mode. On foot: mobiGlas, starmap, helmet, flashlight, visor wipe
    and 34 emotes.
  - A key reads "sent" until the game shows the change. "actions off" says where to turn
    actions on.
  - Self-destruct, eject and emergency exit have a cover: tap to open, tap again within
    4 s to send. During self-destruct the screen flashes red and the key turns into CANCEL.
  - **Auto-ping** every 3 s, 2 s or 1 s while you're in the pilot seat.
- **Tablet & phone access.** Off by default. A QR code and a private link on port
  7890-7899, Kestrel only, LAN only. On an iPad or iPhone, tap Kestrel once and the screen
  stays on. Added to the Home Screen it runs without Safari's bars.
- **Telemetry recording.** CSR records the game's telemetry stream while you play: wallet,
  flight, weapons, warnings, on-foot and seat state, survival. Turn on Game Telemetry in
  the game's options or click **Enable** in **Settings > Telemetry**. CSR reads the
  game's passphrase from your profile. "Game refused the connection" shows when telemetry
  is off in game.
  - Full, Normal or Light detail (about 1.7, 0.4 and 0.1 MB per hour). Keep recordings
    forever, 1 year, 3 months or 1 month. Under 1 GB by default, oldest go first.
- **Career stats from telemetry.** Wallet on Economy. Flight records, How you fly and
  Weapons on Flight & Travel. Warnings & countermeasures on Combat. On foot & in seat,
  Survival, times downed and deaths on Activity.
- **Time on a server, next to playtime.** Hours from joining a server to the next return
  to the menu or quitting.
- **CSR updates itself.** A notice in the sidebar opens what's new and one Update button. Automatic updates are off by default,
  a version that doesn't start is undone. Never while you play. **Settings > Updates** turns it off.
- **CSR lives in the tray.** No console window. Click the icon for the dashboard,
  right-click for Refresh logs, Start with Windows, Open log, Open data folder and Quit.
  Starting CSR again opens the running one.
- **5.0 item names and makers from the game files** for items the wiki doesn't list yet.
  ASD guns show the mark printed on the gun.
- **Ships the RSI matrix doesn't list yet** take their name, maker and role from the game
  files (the Origin M60). Every ship links to its wiki page, with that page's picture.
- **Pictures for 116 more blueprints**, some loaded from
  [xparrow-lite](https://xparrow-lite.pages.dev) while you view the page.

### Changed
- **Top bar menus** have a cleaner layout, larger text and shorter wording.
- **Config saves are atomic.** CSR never overwrites a csr_config.json it can't read.
- **CSR refuses requests from other websites.** Origin and Host are checked.
- CSR's output goes to `CSR-data\csr.log`. `--console` shows it in a window.
- CSR keeps running with no dashboard open. It used to quit after 15 minutes.
- `CSR.exe` carries its name, version and publisher in Windows file details.

### Improved
- **Menu:** Kestrel, Alerts and Settings with names. Account, Refresh Data, Appearance and Quit in one menu.
- **3D View:** Moving parts in a row of their own, Fire and Launch apart. VTOL instead of Engines.

### Fixed
- **5.0 Game.log changes.**
  - Your handle comes from the connection line. 5.0 dropped the login line.
  - Deaths are counted from telemetry. 5.0 no longer logs them. Deaths need telemetry on.
  - Contracts done are counted from the mission's end. 5.0 dropped "Contract Complete:".
  - One downing counts once. 5.0 sends the downed event several times.
  - No disconnect alert for code 30076. That's the game closing its own menu connection on
    every load-in.
- **The 30000 alert blamed the server.** It now says a timeout could be the server or your
  connection.
- **Career history could get lost** when CSR was killed or the PC lost power while saving. CSR keeps a backup and repairs a
  damaged file.
- Tech Preview places read their name, like Green Dale, not the raw code.
- Refresh Data cards were titled Export backup and Import / merge.
- The alert bell's link to a crash opens Stability's Crashes page again.

## [2.0.0-beta.56] — 2026-12-31

### Improved
- **Downloads:** Progress bar, size, speed and time left, for each download and for all together.
- **Downloads:** Try Again after a lost connection, it goes on where it stopped.

### Fixed
- **Kestrel:** MAP leaves the combat view on the first press, also when it opened by itself.

## [2.0.0-beta.55] — 2026-12-31

### New in CSR
- **Overview:** Minimum Rep opens Read Rep.

### New in Kestrel
- **New MAIN:** One row of large keys that fits the moment, a larger map, speed with a boost arc. On tablets held sideways and phones held upright.
- **In a Fight:** Your ship as a hologram with shields per side, hull and what is damaged. Hits light up on the side they come from.
- **Decoy and Noise:** Launch them from Kestrel. Hold DECOY to set how many a tap launches.
- **Display Info:** Turn it on and off with one tap. Level 1 is enough for your position.

### Improved
- **Tabs:** JOBS is now CONTRACTS, as in mobiGlas. MAIN has the Kestrel mark.
- **Reading Rep:** Says which kind of rep wasn't saved, and how many.
- **Contrast and Text Size:** Selected rows, the red NO AIR and the Catalog's lists are easier to read.
- **Blueprints:** What's Next shows once a blueprint is tracked.

### Fixed
- **Kestrel, Reading Rep:** The last result stayed up during a new reading.
- **Kestrel, SQUAD:** Injuries stay in their column on a small tablet.
- **Kestrel, SYSTEMS:** NO DATA instead of OFF or LIVE when the game sends nothing.

## [2.0.0-beta.54] — 2026-12-30

### New in Kestrel
- **Reading Rep:** SAVE and UNDO on the tablet, no need to go back to the PC.

### Improved
- **Updates:** Check Again beside the last check while an update is waiting. Update installs the newest version.
- **Updates:** Check Now says when no newer version was found, and offers updates while checks are off.
- **Reputation:** Sort By stands right above the factions, one click instead of a menu.

### Fixed
- **Reading Rep:** The button to save was cut off with many factions. It is called Save now.
- **Reading Rep:** One faction that can't be saved no longer stops the others.
- **Updates:** A new version shows right after an update.
- **Small Windows:** The tablet window, Settings and the first page scroll instead of being cut off.

## [2.0.0-beta.53] — 2026-12-30

### New in CSR
- **Shops:** Sort by Lowest Price or Nearest, with the distance from where you are.

### New in Kestrel
- **Location Card:** Reaches down to the buttons on a large tablet held sideways and shows everything about a place. × closes it, the route stays.
- **Map:** Tap a place on the large map to open its card.
- **Lamps on MAIN:** Green when a system is all right, gray when it is off or sends no data.

### Improved
- **LAYOUT:** AUTO and HOLD are now LAYOUT, AUTO and MANUAL. AUTO lights up when Kestrel changes the layout by itself.
- **Reading Rep:** The number of factions comes from your own list in mobiGlas.
- **Missions:** Click a column to sort the contracts.
- **Blueprints:** Sort your own by Newest or Name. Long lists of contracts have a search.
- **Places:** Places with the same name stand nearest first.
- **Catalog:** One entry per type of armor, with the numbers of the picked version.

### Fixed
- **Kestrel, Lamps:** WPN, SHLD and RADR turned amber with nothing wrong.
- **Loadouts, Full Set:** Brings the other parts of the set, also when their names differ.
- **Reading Rep:** The open faction was listed under Open Again. The last row was cut off on small screens.

## [2.0.0-beta.52] — 2026-12-30

### Improved
- **Reading Rep:** Called Rep now, as in mobiGlas. Every page shows when it is read and the next one can be opened.
- **Kestrel, Reading Rep:** Keep Open, Read, Next One and Open Again for the page that is open in the game.
- **Read Now:** A key on Kestrel and in the guide for a page that isn't read after five seconds. It says what is missing.

### Fixed
- **Reading Rep:** No more Scroll Down on pages with one section. Pages are also read in bright, hazy and dark surroundings.
- **Reading Rep:** The count no longer goes down. A section that was read stays read while you scroll.

## [2.0.0-beta.51] — 2026-12-30

### New in Kestrel
- **Four Tabs:** MAIN, JOBS, FEED and SQUAD. MAIN has the maps of NAV, SYS opens from POWER, YOU from HEALTH. Phones keep MAP.
- **JOBS:** Contracts and the route with all stops, time and fuel.

### Improved
- **Reputation:** Each faction once, its kinds of rep beside it. Sort By Name, Next Rank or Rep.
- **Blueprints:** Unlocked for the ones you have, Contract Available for the ones you can get now. Green only for unlocked ones.
- **Squad on MAIN:** Room for long distances with five others.

## [2.0.0-beta.50] — 2026-12-30

### New in CSR
- **Menu:** Three groups, Play, Ships and Gear, and Record. Statistics fold under Career, Stability and Your Machine under Game and PC.
- **Screenshot:** A button on the 3D view saves the picture without the buttons, up to 3840 pixels.
- **Repair in 3D:** The Cambio SRT and the Multi-Tool switch to Repair, with its own beam. The Cambio changes its shape.
- **Places:** Pictures of 260 more places: outposts, Distribution Centers, bunkers, abandoned FOBs, shelters, stations and gateways. The ground matches the biome.

### New in Kestrel
- **SURFACE Map:** Marks the destination of your route, with name and distance.

### Improved
- **Tab Keys:** Kestrel's keys fill the whole left side, FEED counts what is new.
- **Combat:** Legacy Combat is now a tab here.
- **Shops:** A click on a shop opens its place.
- **Way Back:** Names the ship, item or loadout it leads to.
- **Loadouts:** The only loadout of a ship opens at once. New Loadout stands under "…".
- **Search:** Planets and places are there from the first letter.
- **Catalog and Loadouts:** Without a hit they offer Clear Filters in the middle of the page.
- **Aim:** Also over the iron sights. Click the view to look around with the mouse and fire with the left button.
- **Reload in 3D:** The magazine comes out on 12 more guns, and a reload can be seen while aiming.
- **3D View:** Needs much less of the processor while something moves, most of all on fast monitors.

### Fixed
- **Kestrel:** Shows data right after opening, about 2 seconds sooner.
- **Your Ships:** The way back leads to the page a ship was opened from.
- **Places:** Long names stay inside the map. No doubled words such as "Bunker Bunker".
- **Site Plan:** No empty picture card at places without a picture.
- **Weapons in 3D:** Scourge stays open while firing, charge and shot can be seen. Hellion and GP-33 show their grenades. Laser pointer follows the barrel of the GP-33. White night vision on the HG-3 Jaeger.
- **Fire Extinguisher:** Listed once in the Catalog.
- **Reticles:** Binoculars, Myers, FocalWave, Jaeger and Basara show all parts in their place.
- **Ships in 3D:** Clipper lowers its lift with Elevators. No loose part under the nose of the Ironclad and Ironclad Assault.
- **ParaMed in 3D:** The vial comes out on a reload.
- **Places:** Pictures of eight Pyro stations without white sheets, torn metal in its real color.
- **Catalog and Loadouts:** Own rows for Tracer Laser Pointer Green, the blue, yellow and red FieldLite Flashlight, Myuda, Pambada and Zogo Knife, One Light Undersuit.

## [2.0.0-beta.49] — 2026-12-30

### New in CSR
- **Sights in 3D:** Real glass and the reticle on every sight and the binoculars. Aim looks through it at a range with targets from 10 to 200 m, by day or night, with its zoom steps and night vision.
- **Search Everything:** One search for ships, items, blueprints, places, contracts, pages and settings. Ctrl+K on every page.
- **Sounds:** Every sound on or off, by group or one by one. Volume, tablet or PC, and a button to hear each one.

### New in Kestrel
- **Sounds:** The speaker key opens the groups, with MUTE ALL on top.
- **Party Joined:** A sound when somebody new joins your party. Off to start with.

### Improved
- **PULL UP and SINK RATE:** Set by the size of the ship, fewer false warnings. New in this beta, keep an eye on your height.
- **Connecting a Tablet:** One list with three steps, says what is missing and when a tablet is connected.
- **Iron Sights:** Fold down when a sight is on the weapon.

### Fixed
- **Ship Scenes:** Fixed buttons that could not be read over Hangar and Space in the light theme.
- **Downloads:** Fixed one missing file stopping all other downloads.
- **Updates:** Fixed "Not Checked Yet" showing twice.

## [2.0.0-beta.48] — 2026-12-30

### New in CSR
- **Site Plans:** With Site Plan in Places shows all 1,595 places with a plan, planet by planet. A button at every stop of the Mission Plan and on What's Next.
- **Your Ships:** New name for Ships in the menu, with a search field.
- **Reading Ranks:** A guide in three steps with pictures. Done saves everything, with Undo. Click a rank to type the rep.
- **Tones While Reading:** A soft tone for every faction read, another one for Scroll Down.
- **Version Number:** At the bottom of the menu, on every page. A click opens What's New.

### New in Kestrel
- **Large Map:** The map is the large card on MAIN. The ship takes over when you are hit, locked or down.
- **Where You Died on the Map:** Mark with the floor on site maps. The card stays until you stand there.
- **Missing Position:** The map says what turns the live position on.
- **Reading Ranks:** Shows how many factions are read and which are missing.

### Improved
- **HOLD:** Only its own key turns it on. Hits on your shields still show the ship.
- **No Live Data:** Kestrel says what to do.
- **Kestrel on Phones:** The map comes first, more room for the keys.
- **Updates:** One page with one button for every step, What's New beside it, older versions included.
- **Way Back:** At the top left on every page. It leads to where you came from.
- **Places:** Site Plan is the main button, a click on the picture opens it too. Places with the same name show their direction or position.
- **Loadouts:** Share and Randomize have words, rare actions are under "…".
- **Missions:** Shows how many missions are open now.
- **Deleting:** The button that deletes has a red outline.
- **Search:** The same field on every page. Press / to jump to it.
- **What's Next:** One click from a tracked blueprint, clearer steps.
- **Reputation:** Factions without rep are folded.
- **Shop Prices:** Updated without a new version, with the date and the patch if it isn't yours.

### Fixed
- **Site Maps:** Fixed floors without walls after a slow start.
- **Armor in 3D:** Labels, emblems, stripes and patterns are in their place. New pictures of all armor.
- **Reputation:** Contracts done in a party count with your share of the rep.
- **Ranks From mobiGlas:** Contracts finished after the reading are added correctly.
- **Flight & Travel:** Places open in CSR instead of the wiki. Highest G says when it comes from a crash.
- **Places:** Enter in the search opens the place that was found, not its neighbor.
- **Your Ships:** Loadouts opens the ones you have instead of a new one.
- **CSR on Phones:** Fixed unreadable names in the tables of Missions, Combat and Your Machine.

## [2.0.0-beta.47] — 2026-12-30

### New in CSR
- **Shops and Prices:** Shops and prices of items and ships in the Catalog, the lowest price in the lists, and a filter For Sale. Prices from Cornerstone's Universal Item Finder.
- **Loadouts:** Every ship once, its loadouts in a popup with Rename and Delete. Ship page with Save, Discard and bars against stock.
- **Gear Step by Step:** Armor, undersuit, weapons and attachments in steps. Whole armor sets with one click.
- **Randomize:** Random parts for a ship or your gear, one maker or any, with a lock for every part.
- **Catalog Cards:** Large cards beside the list, with Sort By for both.
- **Outpost Plans:** Site and floor plans of 227 outposts in Stanton and Pyro.
- **Beams and Smoke in 3D:** Lightning with stray arcs, smoke from barrels and vents as in the game.

### New in Kestrel
- **Outpost Plans:** Plans of outposts under SITE, with your live position.

### Improved
- **Changing a Part:** Larger choice between one gun, its mount or all of them, and more room for the list.
- **MPUV:** One ship with its cargo, passenger and tractor modules. Loadouts and hours of the old variants are kept.

### Fixed
- **Idris Nose:** Fixed the torpedo launcher counting no torpedoes. It comes with 20 S12.
- **Ship Values:** Caterpillar, Ironclad and Constellation showed the speed and armor of the craft docked to them.
- **Weapon Damage:** Added for Parallax, Prism, Fresnel, Lumin V, Deadrig, Tripledown, Vendetta, WAR Cannon, bombs and rocket pods. Corrected for the Killshot.
- **Updates:** Fixed CSR asking GitHub every 30 seconds after a failed check.
- **Armor Colors:** Fixed missing cloth layers on 125 armor models.
- **Dark Armor in 3D:** Fixed dark parts losing their shape, such as on the Kiba helmets.

## [2.0.0-beta.46] — 2026-12-30

### New in CSR
- **FPS Weapons in 3D:** Ready and stowed, fire modes, muzzle flash, recoil, reload and red hot parts as in the game. Flashlight and laser.
- **Figure in 3D:** Male and female with face and hair, in a relaxed stance. Without gear in underwear.
- **Modules in 3D:** Hornet, Retaliator and Galaxy modules on the ship in Loadouts.
- **Idris Nose:** Torpedo launcher with 20 S12 torpedoes for the Idris-M and Idris-P.
- **ATLS:** ATLS, GEO, IKTI, GEO IKTI, Akuma and Rad in the Catalog, in 3D with their paints.
- **Filters:** Size, type, role, maker and more above the lists in Catalog and Loadouts.
- **Where to Get It:** Blueprint, contract rewards, possible loot and your last purchase on the page of every item and ship.
- **Places:** People by difficulty, floors, landing room, cover, biome, gravity and air on the page of a site.

### New in Kestrel
- **Where You Died:** Card with place, distance and time after a respawn. One key sets the route.
- **AUTO and HOLD:** Switch for what the display shows. HOLD keeps the map and its size.
- **Day and Night:** Large line on every map, also over a planet, in space and for the next stop.

### Improved
- **Map Keys:** Larger keys for SITE, SURFACE and SPACE, also on the small map.
- **Kestrel in a PC Window:** Larger text and scrolling in small windows.
- **Position From /showlocation:** Kept on Kestrel's maps with its age until the next one.
- **Squad:** Reduced the time to reconnect after a lost connection.
- **Confirmation:** Before everything that deletes, removes or resets something.
- **Armor:** Maker in the Catalog and Loadouts. In 3D a single piece on the figure, with its full set, or alone.

### Fixed
- **Position:** Fixed the display info not being read on 1080p screens and in windows.
- **Place Pictures:** Fixed walls and floors turned the wrong way in pictures and plans of bunkers, outposts and stations.
- **Armor Colors:** Fixed armor shown too dark or in the wrong color, such as the Pembroke suit, the Berserker helmet and the Testudo set.
- **Ship Names:** Fixed wrong or missing names of the Cutlass Blue, Vanguard Harbinger, Sabre Firebird, Reliant Kore, Redeemer, 600i Explorer and Khartu-al.
- **Catalog:** Fixed missing mining lasers and tractor beams under Stock Parts, and rifles such as the Parallax listed under Tools. Removed unfinished parts.
- **What's Next:** Fixed the blueprints under Open to You Now not opening.
- **New Players:** Fixed wrong reasons on empty Combat and Missions pages.
- **Keyboard:** Fixed Tab and Escape in CSR's windows.
- **Kestrel on Phones:** Fixed the empty area under the map on NAV and the missing arrow to your last death.
- **Kestrel's Star Map:** Fixed your place's name being cut off on the small map.
- **CSR on Phones:** Fixed cut buttons in the 3D view, overlapping names and rings on Overview and a cut legend in Places.

## [2.0.0-beta.45] — 2026-12-30

### New in CSR
- **Read Ranks From mobiGlas:** Rank and progress with every faction, read from the game's Rep page. A list to check before saving.
- **Loadouts From Your Game Log:** The parts of your own ships, with date and parts not known.
- **Several of the Same Ship:** Own names and a Loaner mark.
- **Unreleased Ships:** 26 announced ships in the Catalog, with picture, size, crew, cargo and loaner.
- **Ship Editions:** Wikelo, Executive Hangar, Teach's and other editions on the ship's page, with the differences from the standard ship.
- **Weapons and Armor:** Separate list for looks with another model.
- **Support File:** Versions, settings and logs in one file for bug reports, under Settings > About.

### New in Kestrel
- **Squad in Ships:** Members in a ship shown as a ship on all maps, with ship and role in the list.
- **Squad Locations:** Place name of every member in the list, also on other planets, in stations and in space.
- **Squad on the Maps:** All members on the planet map and the star map, at any distance.

### Improved
- **Search:** Armor looks listed by their own name and picture, such as First Legion.
- **Catalog:** One entry per item with all its looks.
- **Lists:** Search, sorting and position kept when you return to a list.
- **Loadouts:** 3D view over the full width. Every gun changeable on its own.
- **Kestrel's Map:** Opens a site when you are on foot or fly slowly near it. A map chosen in flight stays until you get out or tap SITE.
- **Last Death:** First in every list on Kestrel for two hours. On phones a button on the map card.
- **Live Data:** Notice in CSR and Kestrel when Windows has reserved port 2942, with the command to free it.
- **Squad Uplink:** Added a message for a squad invite pasted into Settings.

### Fixed
- **Horizon:** Fixed the scale stopping at 60° in steep climbs and dives.
- **Missile Warning:** Fixed the warning staying on during a quantum jump.
- **Last Death:** Fixed an issue where your last death was missing in Kestrel's lists.
- **Squad:** Fixed cut names and overlapping text in the row of a member who is down.
- **3D View:** Fixed weapons on the back and the leg facing the wrong way.
- **Kestrel:** Fixed the bell being cut off on an upright Xeneon Edge.

## [2.0.0-beta.44] — 2026-12-29

### New in CSR
- **Modules in 3D:** Shiv bodykits, MPUV modules and Aurora Mk II modules on the ship in Loadouts, in its paint.

### Fixed
- **Squad:** Members who are down or dead were missing in the list on MAIN beside the map.
- **Parked Ship:** Missing on the maps when the game didn't report leaving the seat.
- **Update Notice:** Text over the edge of its box in the sidebar.
- **Model-K2:** Light gray front and battery on the Catalog's pictures, shiny front on Metallic Gray.

## [2.0.0-beta.43] — 2026-12-29

### New in CSR
- **Squad Invites:** One line to paste, with the squad code and your group's server.
- **Squad Uplink:** Your group's own server, from an invite or Settings > Kestrel.
- **First Start:** One page from the game folder to the main account, with the logo in 3D.
- **Tour:** Six steps through CSR. Also in the menu behind your name.
- **Ship Modules:** Swap modules in Loadouts, with their cargo, missiles, guns and medical beds. Listed in the Catalog too.
- **Hornet Turrets:** Nose and center turrets to swap, with the guns in them.
- **About:** Version, links and legal notices as a page in the settings, with the logo in 3D.
- **Downloads:** 3D models and pictures by kind in the settings, with download, remove, size limit and cleanup.

### New in Kestrel
- **Squad (Beta):** Live position, health, injuries, weapon and ammo of your squad on MAIN, NAV and the SQUAD tab.
- **Squad Markers:** Orders, loot and warnings placed on the map for the whole squad.

### Improved
- **Loadouts:** Ship search with large pictures, remove and reset on every part, undo, and a progress bar for 3D models.
- **Loading Page:** 3D logo, a random ship, your hours, version and support links.
- **Logo:** CSR in copper and steel, Kestrel stays blue-green.
- **Quit:** Confirmation before CSR closes, in the menu and the tray icon.

### Fixed
- **Model-K2:** Light gray front on Dark Matter and Dark Gray, light gray battery.
- **Armor Colors:** Wrong shine and tint on many sets, among them Delta Camo, Epoque, Balefire and Heartthrob. Aril backpacks in their own colors.
- **Blueprints:** What's Next no longer covers the Picture and 3D switch in narrow windows.

## [2.0.0-beta.42] — 2026-12-29

### New in CSR
- **3D Camera:** Buttons for zoom, view, reset and full window. The right mouse button moves the model.
- **Blueprints:** 3D view of the selected blueprint.
- **Loadouts:** Adjustable height of the 3D view.
- **Empty Slots:** Guns and torpedoes for slots a ship is sold without, such as the nose gun of the Idris-P.
- **Docked Ships:** Merlin, Archimedes, Skylark and Command Module on the 3D ships that carry them.
- **Turret Bays:** Turrets that come out of the hull on 41 ships.
- **Refueling Arm:** Folds in and out on the Starfarer and Gemini.
- **Paints:** Shock Wave and Stormfire for the F8C Lightning, Yellowjacket for the Dragonfly, Fortuna for the Ursa.
- **What's New:** Changelog of the last update under Settings > Updates, skipped versions included.

### Improved
- **Menu:** Kestrel, Alerts and Settings with names. Account, Refresh Data, Appearance and Quit in one menu.
- **Accounts:** Folded list with LIVE, PTU and Tech Preview as tabs.
- **3D View:** Moving parts in a row of their own, Fire and Launch apart. VTOL instead of Engines.
- **Ship Lights:** Headlight beams, smaller nav lights and an engine glow with depth.
- **Spelling:** American English throughout.

### Fixed
- **3D Ships:** Missing engines on the Corsair, the Hornets and 14 other ships.
- **3D Ships:** Missing parts, paint layers and markings on most ships.
- **Ship Lights:** Hull darker with lights on or while firing.
- **Shot Colors:** Wrong colors of lasers, tracers and distortion guns. Laser repeaters are red.
- **Constellation:** Turrets that stayed inside the hull.
- **Special Paints:** Missing lightning on Shocking Blue, missing color shift on Electric Blue and others.
- **Special Editions:** Best in Show, Pirate and Valiant editions without their own paint.
- **Ursa:** Medivac lettering and doors on the standard rover.
- **Armor:** Missing patterns, visors and the mohawk of the Deadhead helmets.
- **FPS Weapons:** Missing camo patterns, scopes and magazines.
- **Components and Attachments:** Wrong colors, such as white Sion compensators.
- **Blueprints:** Blurry picture of the selected blueprint.
- **Kestrel:** SCAN could not be left in NAV mode. The GUNS key is QT there.

## [2.0.0-beta.41] — 2026-12-29

### New in CSR
- **Gear Loadouts:** 3D figure, male or female, with armor, weapons, attachments and skins.
- **Armor, Ship Guns, Missiles and Components:** 3D view in the Catalog.
- **Ship Lights:** Headlights, landing, nav, hull and emergency lights on 3D ships.
- **Moving Parts:** Ramps, turrets, elevators, missile bays and more on 3D ships.
- **Fire and Launch:** Guns, missiles, bombs and rocket pods on 3D ships.
- **Scenes:** Hangar and Space for 3D ships.
- **Weapon Attachments:** Optics, barrels and underbarrels in the 3D view.
- **Station Plans:** Contested zones, Onyx Facilities, QV Breaker and Logistics Stations, Distribution Centers and bunkers, with doors, elevators, keycards and fuses.

### New in Kestrel
- **Station Plans:** The same plans under SITE, by area and level.
- **Site Map by Hand:** SITE opens the plan of a nearby site and steps through the next ones.
- **Sunrise and Sunset:** Countdown in the map's header on foot.

### Improved
- **Position:** More reliable reading on bright backgrounds and with ReShade, steadier marker on foot.
- **Site Map:** Stays open at a site while the position can't be read.
- **List Beside the Map:** Only what is useful at the moment, without scrolling.
- **Pictures:** New pictures for ship guns, missiles, components and armor.
- **Storage:** Old 3D files are removed automatically.

### Fixed
- **Catalog:** Fixed an empty Ship Guns list.
- **Loadouts:** Fixed columns cut off in the parts list on narrow windows.
- **3D Models:** Fixed wrong material layers on some FPS weapons and ships, and a white plate on the Hornet F7CM.
- **Kestrel:** Fixed large heights running into their label.
- **Kestrel:** Fixed an empty NAV page after the game started.

## [2.0.0-beta.39] — 2026-12-29

### New in CSR
- **FPS Weapons:** 3D view with a skin menu for weapons, tools and attachments in the Catalog.

### Improved
- **Weapon Pictures:** New pictures for all weapons, tools and their skins.

### Fixed
- **3D Ships:** Fixed ship lettering that was too thick.
- **Greycat PTV:** Fixed missing colors on its liveries.
- **Catalog:** Fixed rocket pods listed under Mining & Utility.

## [2.0.0-beta.38] — 2026-12-28

### New in CSR
- **Loadouts:** 3D ship with its fitted guns and paint, and the difference in stats for every part.
- **Share Codes:** Loadouts as a code to share and load.
- **Paints:** Pictures of ship paints in Loadouts.

### New in Kestrel
- **Map on MAIN:** Small map in flight, large floor plan on foot at a site. Tap to swap it with the ship.
- **Auto Grow:** Switch for the automatic large map.
- **Shields and Hits:** Shield sides and the last hits in place of the small map during space combat.
- **Possible Weather:** Rain or snow on the place card.

### Improved
- **3D Ships:** Studio lighting with shadows and reflections.
- **Ship Pictures:** New lighting for all ships.
- **Position:** Smoother and more accurate marker on foot.

### Fixed
- **Paints:** Fixed missing markings, blurred patterns and wrong metallic colors on 3D ships.

## [2.0.0-beta.37] — 2026-12-28

### New in CSR
- **Possible Weather:** Rain or snow for places on seven planets.

### Improved
- **Log:** Kestrel's keys with time and the game's answer in csr.log.

### Fixed
- **Places:** Empty place card after Show on Kestrel in Mission Plan.

## [2.0.0-beta.36] — 2026-12-28

### New in Kestrel
- **Your Ship on the Map:** Icon with direction and distance for the parked ship, with SET ROUTE and REMOVE. UNDO for 5 seconds. Reset at the next login.
- **Flight Over a Site:** Ship icon with heading and height above ground.
- **Grid:** Metre grid on open ground within 5 km of the parked ship.
- **Temperature:** Current temperature, short-term forecast, daily range and next sunrise or sunset for places on Nyx I.

### Improved
- **Temperature on Nyx I:** Measured course of the day, with exact times for the lowest and highest temperature.
- **Known Issues:** List of limits and workarounds, linked in the status menu.

### Fixed
- **Kestrel Missions:** Wrong place and distance for missions at places with a common name, such as campsites.
- **Kestrel Feed:** Finished contracts listed under System instead of Missions.
- **Kestrel Power Pips:** Incorrect pip count. Steps from the reset instead.
- **Kestrel Power Pips:** No response in a browser or on a touchscreen connected to the gaming PC.
- **Kestrel Site Plan:** Room names hidden under the floor keys.
- **Site Plans:** Switches cut off in narrow, tall windows.

## [2.0.0-beta.35] — 2026-12-28

### New in CSR
- **3D Ships:** Interactive 3D models of every ship in the Catalog, in Loadouts and on your ship pages, with paints, installed guns, landing gear and doors.
- **3D Setting:** On/off switch for 3D ships in Settings > Online Data. Automatic switch to images on slow PCs.
- **Place Images:** Images of 3,072 places, generated from the game files.
- **Site Plans:** Top-down plans of 899 sites on Nyx I with turrets, landing pads, keycard doors and enemy spawns.
- **Floor Plans:** Building interiors on Nyx I with rooms, doors, terminals, safes and elevators.
- **Site Data:** Turret damage and range, watchtowers, enemy types and loot per site.

### New in Kestrel
- **Site Plan:** Live position and floor on the site plan, with the nearest door, terminal, safe and elevator.
- **Feed:** Seven filters, with session statistics, destroyed ships, players seen and earned blueprints.

### Improved
- **Updates:** Update check at every start and every hour instead of every 6 hours.

### Fixed
- **Places:** Asteroid belts missing on one side at medium zoom.
- **Ships:** Incorrect image for the Apollo Medivac.

## [2.0.0-beta.34] — 2026-12-28

### Improved
- **Overview:** Redesigned start page with the three most flown ships, hours per patch, standing and the next blueprint.
- **Ships:** Factory paint for all ship images.
- **Mission Plan:** Marks missions with an undisclosed next location.
- **Mission Plan:** Accepted missions are removed when the game is closed.
- **Places:** Redesigned space maps with star, planet surfaces and asteroid belts. Stations have their own filter.
- **Catalog:** Improved table layout in smaller windows.
- **Loadouts:** Clearer slot names and a unit for every value.

### Fixed
- Outdated item pictures after an update.

## [2.0.0-beta.33] — 2026-12-28

### New in CSR
- **What's Next:** Step-by-step progress for tracked blueprints, from standing and contract to materials and crafting.
- **Contract Finder:** mobiGlas category, system and contract giver for blueprint contracts.
- **Quick Tracking:** Track blueprints directly from the search results.
- **Catalog:** Technical specifications for ships, weapons, components and armor.
- **Loadouts:** Create, compare and save loadouts for ships and personal gear.
- **Temperature:** Current temperature, short-term forecast and daily range for locations on Nyx I.

### Improved
- Added borders to all sections and aligned table columns.
- Added a counter for tracked blueprints to the menu.
- Added blueprint search and suggestions to What's Next when no blueprint is tracked.
- Added standing, blueprint pool and average runs to the contract details on blueprint pages.
- Mission Plan highlights the stops of the selected contract.
- The Track button shows the current state and switches to Untrack.
- Reduced CPU usage while reading log files.

## [2.0.0-beta.32] — 2026-12-28

### New in CSR
- **New Look:** Slimmer pages and a new typeface. Larger windows show more.
- **Mission Plan Across Systems:** One route for all accepted missions, across planets and systems, with travel time and quantum fuel.
- **Cargo Hold:** Capacity and loading order for every stop of the plan.
- **Contract Earnings:** aUEC per contract and per hour in Missions, Reputation and What's Next.
- **Trade Log:** Purchases, sales and profit of every trade in Economy.
- **Blueprints:** New start page with your tracked blueprints and your collection, and a page for every blueprint.
- **Owned Blueprints:** Mark blueprints as owned, individually or in bulk, or import a list.
- **Recipes:** Materials and crafting time for every blueprint.
- **To Gather:** Combined material list for all tracked blueprints.
- **Where to Mine:** Mining locations for the materials on your list.
- **Services:** Find repair, fuel, medical, refinery and shops in Places.
- **Biomes:** Biome of every known place, also in the search.
- **Deaths and Saved Spots:** View them in Places and set a route on Kestrel.
- **Server History:** Server FPS and ping for every session in Stability.

### New in Kestrel
- **Next Stop:** The next stop of your Mission Plan with the cargo to load and unload.
- **Save Spot:** Save your current position and return to it later.
- **Services:** Nearest fuel, medical, refinery and trade locations with jump time.
- **Ores and Refinery Orders:** Ores at your location with their scanner values, and a countdown for refinery orders.
- **Contract Paid:** aUEC and reputation after each completed contract.
- **New Keys (Beta):** Remote turrets, docking, loading area, mining and salvage.
- **Height Callouts (Beta):** Spoken height during landing. Off by default.

### Improved
- What's Next lists stops in the order of the Mission Plan.
- Contracts are listed first on each blueprint page.
- Sunrise and sunset times for all planets and moons in Stanton.
- Clear button in every search, and Reset in Places.
- Searching for "fort" in Places also finds strongholds.
- Labels on the surface map do not overlap.
- Pictures of ships and ship weapons show the correct assembly.

### Fixed
- Fixed an issue where Places showed sunrise and sunset times for Nyx I only.
- Fixed an issue where places reached for a mission were not counted as seen.
- Fixed cut-off labels on the Mining and Salvage keys.
- Fixed a cut-off line in the Flight panel on the Xeneon Edge.
- Fixed an issue where a damaged preferences file was overwritten.

The first start after this update takes about one minute.

## [2.0.0-beta.31] — 2026-12-28

### Changed
- **Blueprint sources checked against StarStrings** by MrKraken, all of its 392 contract texts match. 29 more blueprints have a source,
  from contracts that are switched off right now. They say **Not in Game Now** and are never your next step.

### Fixed
- **The heart line jumped** about once a second and its spikes flickered. Drawn beats stay as they are now.
- **Your position jumped away from a planet for a moment** when the screen reader dropped digits from a number.

## [2.0.0-beta.30] — 2026-12-27

### Added
- **New look.** Steel and copper, softer text, a light theme to match. Every page, Settings, alerts, updates, the
  progress window and the setup are in it.
- **Pictures everywhere.** Ships, items, places and factions show one next to their name.
- **Injuries on a figure.** Combat, Injuries marks each body part by how often it was hurt. Treatments stand next to it.
- **Orgs show more.** Type, commitment, activities and history from the org's RSI page, after the next profile update.
- **Crashes have plain names.** Memory Error, Graphics Driver Crash, Out of Memory. The raw code is in the copied report.
- **What's Next.** Your next blueprint and its contract, the missions you accepted with their stops, the rep you need.
- **Mission Plan.** The stops of your accepted missions in the shortest order, with course, distance and what waits for a pickup.
  Set a place where the game gives none, add your own, change the order. After the game the last known plan stays.
- **Places.** 4,449 places in Stanton, Pyro and Nyx. Search, filter by body and type, a globe to turn and zoom, distances
  from any place, how often you were there.
- **Planet Surfaces.** The globes in CSR and Kestrel show the real surface of 26 planets and moons, from the game's height and climate
  maps. ArcCorp, Crusader and Pyro V stay plain. Downloaded when needed.
- **Reputation.** Every faction with your standing, what each standing opens, the contracts that pay most. Enter your
  real rep and CSR counts from there.
- **Ships and a page per ship.** Hours by patch, size, take-offs, the last flights and where you lost it.
- **Blueprints redone.** Track a blueprint and see its path. A contract gives 1 to 3 new blueprints per run.
- **Your exact position on every planet and moon (beta).** Kestrel's SURFACE map shows you and the named places around you
  in Stanton, Pyro and Nyx. Read to the metre off `r_displayinfo 4`, it was a kilometre and Nyx I only.
- **Position from /showlocation,** off by default. Type it in the game's chat, CSR picks it up from the clipboard. On a
  planet CSR needs one look at `r_displayinfo 4` there first. Nyx I works right away.
- **The map moves on with your ship** after an exact reading and shows how far off it may be.
- **Sunrise and sunset** on every planet and moon CSR has read once.
- **Kestrel's ship carries the guns you have mounted.** They follow when you swap them. 199 guns on all ships with gun mounts.
- **A page for when you're not on a server.** With the game closed, in the menu or joining, Kestrel shows a turning emblem,
  your last session and your last ship. While you join it shows the server and how long loading usually takes.
- **Missing turrets are back** on the Vanguard, Retaliator, Star Runner, Cutlass Steel and older Constellations. The F8C has its own model.

### Changed
- **Power pips and screen reading are on by default,** both still beta. Turn them off in **Settings > Kestrel**.
- **Kestrel reminds you** to enter `r_displayinfo 4` while the display is off.
- **More contracts count for rep.** Refuels and hauls from before 5.0 that CSR didn't know now count with the lowest amount their faction paid.
- **Folding guns and missile racks move on Kestrel's ship.** Guns fold in when their power is switched off, missile racks come out in missile mode, on the M80, Hurricane and others.
- **CSR.exe is 13 MB instead of 74.** 3D models are downloaded from GitHub the first time they're needed and kept on your PC.
  **Settings > Online Data > Download All** gets everything at once, about 250 MB. The switch beside it turns downloads off.
- **A shared contract is hard to miss now.** A soft chord, a voice saying "Contract shared", then the chord again. It ends when you accept.
  Party invites and party launches have a sound and voice of their own.
- **Warning sounds redone,** softer and in one warm voice. A critical alert says "Hull critical", "Oxygen low" or "Helmet required".
  A missile lock is called out once, then only a quiet pulse. MASTER WARNING has a new alarm that carries on small speakers.
  Loudness has three levels: act now, look, for information.
- **New sounds:** "Landing gear" when you settle low without it, "Shields down" in a fight, and "Arrival" at the end of a quantum jump.
- **Missions and blueprints for 5.0.** 2,491 contracts and 1,709 blueprints, straight from the game files. Ranks use the new 5.0 steps,
  Contractor needs 750 rep now instead of 2,200. The ranks you earned from 4.8 to 4.10 carry over to them.

### Fixed
- **Take-offs** counted every time you took the pilot seat. They come from real flights now, since November 2026.
- **"Standing Floors" are called Minimum Rep.**
- **Hermes and 135c had the wrong 3D model.** The Hermes was only an engine, the 135c a 300i.

## [2.0.0-beta.29] — 2026-12-27

### Changed
- **Backup & Transfer is now Settings.** Updates, Transfer, Online Data, Telemetry and Kestrel are listed on the left, no more scrolling.
  Tablet access, screen reading and power pips moved from Telemetry to Kestrel.

### Fixed
- **Standing Floors count from 4.8 on.** That patch wiped all reputation, older contracts no longer add to it. Blueprints stay.
- **Standing Floors were too high** for contracts that list several rep amounts for one faction. CSR added all of them, it counts the lowest now.
- **Scrollbars in CSR's own look.** Slim and rounded, in dark and light. The gray Windows bar cut through the edge of the settings window.
- The recorder status and disk use in the telemetry settings didn't update while the window was open.

## [2.0.0-beta.28] — 2026-12-27

**Last update by hand.** From this version on CSR updates itself.

### Added
- **Update button.** **Update Available** in the sidebar opens a window with what's new and one button. CSR downloads the new version,
  checks it, restarts and the page reconnects. Someone who skipped a few betas sees the changes of all of them.
- **Undo.** If the new version doesn't start, the old one comes back by itself. The last version stays as `CSR-previous.exe`, a copy
  of your career data in `CSR-data\before-update`.
- **Automatic updates,** off by default. **Backup & Transfer > Updates > Automatic** installs after you play, once no CSR page is open.
- **Include Betas** switch. Off, you get finished versions only.
- **Never while you play.** With Star Citizen running the button says **Update After Playing**.

### Changed
- **The update check verifies GitHub's certificate.** It didn't before.
- **The beta and stable cards in the sidebar** are one row now.

### Fixed
- **An older CSR could write over career data from a newer one.** It only reads it now.

## [2.0.0-beta.27] — 2026-12-27

### Fixed
- **Career history could get lost** when CSR was killed or the PC lost power while saving. The old file stays whole now and the
  version before it is kept as `csr_archive.json.bak`. A damaged file is repaired from both and kept. An alert says so.
- **`CSR.exe` processes left running** after closing CSR during a scan.

## [2.0.0-beta.26] — 2026-12-27

### Added
- **Power pips from Kestrel (experimental),** off by default. Turn on **Power pips from Kestrel** in the telemetry settings. Bars like the
  game's power display, four presets you can edit and rename, RESET. On POWER MANAGEMENT and in combat view. CSR presses
  your own power keys, only while the game is in front. The bars show what Kestrel sent last. The game doesn't send its pips.
- **Marker names on the Nyx I map.** 640 of them with their exact spots, from the game's files, visited or not. Markers that sit
  too close join into one pin with a count, zoom in to split them. The area's name shows when you are close. LIVE only.

### Changed
- **POWER MANAGEMENT took the STARMAP key's place** on the tablet's pilot deck. Thrusters, shields and weapons switch on the
  key under their bars. WEAPONS and POWER MANAGEMENT have the same metal keys as the deck.

### Fixed
- **Injuries stayed on your figure** after a station rescued you and you woke up in its hospital.
- **Gateways on the system map** are where they really are. They were pinned to the edge, far outside their real distance.
- **ACCEL, CRUISE and DECEL arrows in quantum** went missing when a value arrived late or after going fullscreen. Turret seats show them and the
  quantum speed too.
- **NAV mode for gunners and pilots:** guns read NAV MODE and shields OFF. They showed NOT READY and 0% in red, like a fault.
- **Long gun names in a turret seat** are no longer cut off.
- **PING is always bottom left,** under NAV / SCM. It moved with the keys a ship has.
- **The HM6 Auxilia showed as a Spartan,** variants like the Cyclone RN as the base model. They share a seat, the voice channel
  names the right one.

## [2.0.0-beta.25] — 2026-12-26

### Changed
- **Your marker on the Nyx I map moves smoothly while you fly.** Speed and heading fill the seconds between two position readings.

### Fixed
- **Injuries treated in a med bed** stayed on your figure.
- **Places on the Nyx I map with old names.** Places from PTU and Tech Preview logs were mixed in, many spots had two names.

## [2.0.0-beta.24] — 2026-12-25

### Added
- **Your 3D figure holds what you hold.** 538 guns, tools, knives and pens with the game's own models, on MAIN and YOU.
  The multi-tool shows the head you fitted. Drinks, boxes and grenades are not shown. The game doesn't log a dropped
  gun, the figure keeps it until you take the next item.
- **MASTER WARNING.** Fills the screen when the power plant or the thrusters fail after a hit, or when the hull has under 10
  seconds left. Shows your ship see-through in 3D with the failed parts in red, where they are from the pilot seat, and the
  keys RESTART POWER, OPEN DOORS and EMERGENCY EXIT. Stays up while you walk to the part. MINIMIZE leaves a bar at the top.
- **Jump board in NAV.** In space without a target the card under SPEED shows the nearest place and where you can jump to,
  with distance, time and quantum fuel. Contract destinations come first. QT RANGE is how far your fuel gets you.
- **FRONT SHIELD card.** A side of the shield that is nearly gone gets its own alert, the total can still look fine.
- **HULL card while it drops fast,** at any percentage, with the seconds left at that rate.
- **NEW VERSION, TAP TO RELOAD** when CSR was updated while the page stayed open. Works from the next update on.
- **Turn and zoom Nyx I.** Drag the planet in WHOLE PLANET, pinch or use the keys to zoom, also in AROUND YOU. It goes
  back to you 8 seconds after the last touch.

### Changed
- **WEAPONS on the BODY card** always has the same four rows, one line each. Drawing a gun no longer moves the cards
  below it.
- **New warning sounds.** MASTER WARNING has a horn and a voice that says what failed, it repeats until you tap the screen.
  New sounds for missile lock, critical alerts and invites.
- **Volume in the sound menu,** for this device and for the PC.
- **SYSTEMS card names what broke:** POWER PLANT FAILURE, NO THRUST. It said 5 DOWN.
- **Alert wording.** Failed systems read FAILURE, hull and shields show FAILURE IN or DEPLETED IN with the seconds, a broken-off
  jump reads QT INTERRUPTED.
- **No compass in space.** The heading the game sends there means nothing.
- **PERFORMANCE names the server's region.** Asia and Australia both showed as AP. Now ASIA, AUSTRALIA, EUROPE, US EAST
  and US WEST.
- **The map opens SURFACE when you arrive at Nyx I or orbit it.** It waited for a position reading before.
- **Tapping Nyx I on the map** opens its SURFACE map. It opened LOCAL, which has next to nothing there.
- **SURFACE map while you're elsewhere** lists what is on Nyx I by kind. It asked for `r_displayinfo 4` before.

### Fixed
- **A character or vehicle model that failed to load** stayed missing until a reload. It's asked for again after 30 s.
- **You were missing on the SURFACE map over forests and in tinted views.** CSR couldn't read `r_displayinfo 4` there.

## [2.0.0-beta.23] — 2026-12-25

### Added
- **Kestrel fits the Corsair Xeneon Edge.** Landscape shows map, ship, flight, contract and keys side by side. Portrait
  stacks them. Other long touch bars work too. Press F11 to hide the browser's bars.

### Fixed
- **WEAPONS and POWER opened half off screen in combat view.**
- **Kestrel on a phone held sideways** cut off the damage list and the keys. It has two columns now.

## [2.0.0-beta.22] — 2026-12-25

### Added
- **SURFACE map of Nyx I, with you on it.** Places around you with distance and direction, or the whole planet with its
  night side. Shows the time to sunrise or sunset where you are. Needs `r_displayinfo 4` on screen and the
  "Read server name, player count, position…" setting on.
- **Shield sides and recent hits in combat view.** A bar for each side, and the last hits with the side, the loss and
  how long ago. Ships with one bubble shield get the hits.

### Changed
- **Arrows on the speed card in quantum.** Green up while speeding up, amber down while braking, two bars in cruise.
  They no longer flicker between stages, and a jump no longer starts with DECELERATING.

### Fixed
- **The shields number was cut off in combat view.**
- **Joined parties showed NO PARTY.** The log names nobody who is already in a party. Kestrel now lists who invited you
  and how many more are near you.
- **PSS Delta was in the wrong place on the Nyx map.** It orbits Nyx I, 28,000 km out. Nyx I itself moved 51,000 km.
  All of Stanton, Pyro and Nyx is checked against the 5.0 game files, except Nyx II and Nyx III.

## [2.0.0-beta.21] — 2026-12-25

### Added
- **Party invites and launches** get the same card, countdown and chime as shared contracts. You have 20 seconds.

### Fixed
- **Unknown guns and armor in Kestrel.** Restarting CSR from its own menu lost the item names, suit ratings and 3D
  models. Until you update: quit CSR, start it again and reload Kestrel.
  Models that failed to load are now asked for again after 30 seconds.
- **Pens are counted by what they are.** MedPens in a slot meant for OxyPens showed as OxyPens. Other pens have their
  own row.
- **The Greycat MFC, MTC and MDC are recognised.** The game sends no vehicle data for the MFC. Kestrel names it and says so.
- **Sound and PERFORMANCE popups** no longer open on top of each other.
- **PERFORMANCE shows GPU time and video memory** when the game sends both. It doesn't on every PC.

## [2.0.0-beta.20] — 2026-12-25

### Added
- **Server name (trial).** CSR can read the two-word server name off the join popup, like RESPONSIVE VACUUM.
  Off by default, in Backup & Transfer → Telemetry. It shows in Kestrel's PERFORMANCE popup and on SYS.
  A short popup or exclusive fullscreen can make it miss.
- **Player count, video memory and exact position (trial, same switch).** Type `r_displayinfo 4` for a few seconds.
  CSR reads the shard's and the server's players, your video memory and where you are in the system. The numbers
  show with their age in the PERFORMANCE popup. YOU moves to the exact spot on the map and your next jump starts
  there. The game doesn't send any of these.
- **Contract share alert.** A card over PINNED counts down the 5 seconds you have to accept, with a chime. In a fight
  it's only a chip in the top bar. Missed shares stay for 2 minutes. You still accept in the game.

### Changed
- **Kestrel looks like a pad.** Rounded edges in a dark frame, less empty space at the top.
- **Kestrel as a Home Screen app** fills the iPad's screen and has the Kestrel logo and name. Delete the old icon and
  add it again.
- **The DEAD card knows a backspace.** KILLED BY reads THE BACKSPACE KEY. A guess from the way you died, the game
  doesn't say.

### Fixed
- **The PERFORMANCE popup** no longer moves right after it opens.
- **IFCS and POWER** stay inside their boxes on an iPad.

## [2.0.0-beta.19] — 2026-12-25

### Added
- **Anti-AFK,** a switch in the PERFORMANCE popup, off by default. After 5 minutes away it opens mobiGlas, then
  switches the starmap every 4 minutes. Work in another window counts as away. AFK shows in the top bar while
  it's on. The game drops you after 15 minutes. Tested for 21. It needs Game Telemetry Actions. CIG doesn't
  allow automatic commands.
- **iPad and iPhone stay awake.** Tap Kestrel once and the screen stays on, whatever Auto-Lock says. A reload
  needs a new tap.

### Changed
- **The connection popup is called PERFORMANCE.** GPU TIME replaces VIDEO MEMORY. The game leaves video
  memory empty. The server is on top, each number shows once with its own chart.
- **Kestrel on the iPad's Home Screen** runs without Safari's bars. In Safari, tap Share, then Add to Home Screen.

### Fixed
- **Fullscreen on an iPad** no longer pushes the page down on every touch.
- **A refused key press** always gets its answer on the key.

## [2.0.0-beta.18] — 2026-12-25

The big Kestrel redesign, tuned in game on an iPad.

### Added
- **QUANTUM JUMP button.** Line up a target and the horizon turns into the quantum display, in atmosphere
  too. Once the drive is spooled and calibrated the middle pulses and starts the jump.
  Under 500 m or during a ground warning the horizon stays.
- **Quantum speed on the speed card,** with ACCELERATING, CRUISE or DECELERATING. Worked out from the
  distance left.
- **Warning sounds.** The speaker at the top plays them on the tablet or on the PC. Whoops and "Pull up",
  "Sink rate", beeps on a missile lock, an alarm for no helmet, oxygen or hull critical, and a soft pulse
  while QUANTUM JUMP is ready. All, ground warnings only or off. Tap the page once on a tablet, Safari
  needs that. Not on phones yet.
- **Low-value alerts in Kestrel.** A stat that runs low grows in its own slot and gets a chip in the
  top bar. At critical a card pops up in the PINNED slot with the value and a rate or time left, two
  cards at most. In combat hull and shields come first, food and water stay quiet.
- **Systems knocked out.** When power groups drop out within 3 s of a hit, one SYSTEMS card lists them
  and counts the seconds. The POWER row and the shield readout show it, the hologram gets violet arcs.
  A guess: the game sends no distortion value.
- **Hull on the hologram.** The ship goes amber under 75 %, red under 25 %, loses scan lines and
  cracks along its surface as hull drops. Each hit flashes it and throws sparks.
- **Radiation and blood drug level rows** on the suit column. Radiation grows into a tile at warn and
  bad, with an estimated suit fill.
- **Connection icon in the top bar.** It turns amber or red with the connection. Tap it for ping,
  lost packets and server FPS.
- **Connection panel on Kestrel's SYS page.** Ping, lost packets, server FPS and your own FPS, with a
  5-minute ping graph. It tells a slow server from a bad connection and names your shard and server
  address. Needs **Game Telemetry Debug Info** in the game options.
- **Radiation judged by your suit.** Warnings follow what your armor can clear. Kestrel estimates how
  long until the suit is full.
- **Suit warning before you step out.** Kestrel knows how cold and hot most Stanton planets and moons get and
  compares that with your suit. It learns more every time you walk outside.
- **Crime stat alerts** when it goes up, down or clears.
- **Contract countdown** on the pinned mission when it has a deadline, with alerts at 10 and 2 minutes.
- **Quantum drive status:** spooling, calibrating, ready to jump or cooling down. It shows as rings
  in the quantum display and next to NAV.
- **Downed, dead and back.** When you go down the figure falls in your armor and lies on its side.
  DOWNED counts up and shows where you are and your party. Dead breaks it up and names the killer
  when the log has one. Back shows where you are and any gear you no longer carry.
- **Ground warnings.** Amber SINK RATE first, then red PULL UP. They compare your speed towards the ground
  with the height your ship needs to stop, ship length and 2 s to react included. PULL UP also shows when
  the ground rises towards you. GEAR when you settle low without it.
  - Over 500 m the game sends no ground height. Kestrel uses the last ground level it saw within 5 km.
- **WEAPONS page.** Hold GUNS for it. Guns with their state, decoys and noise, and the weapon settings: gimbals, staggered
  fire, precision lines, lead or lag pips, pip type, fading pips, large weapon UI. A gunner opens it from its own key.
- **POWER page.** Tap the POWER row. FLIGHT READY, main power, engines, shields and weapons, then decoupled, G-safe,
  proximity assist, gravity compensation and the speed limiter. Main power off sits under a cover, engines off too in
  flight. FLIGHT READY takes the STARMAP key while the ship is cold.
- **Performance charts** in the connection popup: the last 2 minutes of ping, your FPS, frame time, server FPS and
  video memory. Needs Debug Info in the game's options.

### Changed
- **STARMAP replaces QUANTUM** on the tablet's keys. The phone keeps QUANTUM.
- **The shield bubble** has more room around the ship.
- **The height card is a horizon.** Climb angle ladder, flight path marker, height tape with the height in a box,
  climb rate caret, radar height bar and a ground grid that moves with you. PULL UP, SINK RATE and GEAR show across it.
  In space it shows the quantum drive or G over the last 10 s. Speed is shorter, the CLIMB card is gone, G shares a row
  with the gear.
- **Quantum in the horizon card.** Spool and calibration rings with the reticle closing in, the jump with time
  left, distance and percent, DROPPED OUT with how far it got, cooldown after arriving. The hologram drops its rings while the
  flight column shows them.
- **Ground vehicles and hover bikes** show the vehicle's own model from the side on the slope, with climb or descent, slope and
  top speed. Elevation leads, height above ground is smaller. The Dragonfly's TOP over land is the measured 89 m/s.
- **Hover bikes in flight** get the ship horizon above 40 m over the ground and the space card without any height, back to
  the ride display under 25 m. NAV and SCM keys when the bike sends a master mode. PULL UP on a fast descent, no gear warnings.
- **Hover bikes in space** keep their card: SPACE, the model floating over a few stars with streaks that grow with speed, G in
  the box and the last 10 s of G along the bottom, MAX G in the slope slot.
- **Open vehicles** show SUIT with the helmet and suit O₂ under AIR. Bad air without a helmet is a red HELMET card.
- **A single warning card fills the dock.** Bigger number, the text beside it. Two cards still share it.
- **Kestrel redesign.** Speed, height and climb are bigger and easier to read. Speed has an arc with
  the SCM, BST and NAV zones, height a ladder that brings the ship down under 500 m, climb chevrons.
  Hull is a plate bar with its %. Each stat has its own icon and gauge. Lamp grids became rows that
  list only what is off.
- **On foot heart rate and health lead.** Oxygen is a small row until it runs low or drops without
  air.
- **Gunner view shows your guns first,** ready, not ready or down, then ship hull and shields.
- **Shields off in NAV read SHIELDS OFF** instead of four red 0 %.
- **Missile rack grid removed** from the combat view. The game sends no live missile count.
- **Flight numbers update about 20 times a second,** up from 4. Speed, both heights, climb, G,
  heading, fuel, hull and shields. That's every update the game sends.
- **Map distances follow you through quantum.** The planet and mission distances beside the
  map count from your position on the route, updated every second. After a cut-short jump
  they count from where you dropped out.

### Fixed
- **Backspacing showed DOWNED.** It shows DEAD.
- **The Cyclone showed your last ship.** The game sends no data for it. Kestrel now names it and says NO VEHICLE DATA.
- **Primary and secondary weapon were swapped** on the on-foot page.
- **Items you put down, hand in or store leave IN HAND.** The game doesn't log a plain drop. Those
  clear when you pick up something else.
- **YOU sat on the sun after a jump into open space.** It now sits at the jump's destination.
- **SHIP LOST alerts had the heading MISSIONS.**
- **Suit ratings for all armor.** Temperature and radiation ratings were blank for most pieces.
- **Two heights in the altitude box.** SEA is above the planet's zero level, GND is above the
  terrain. The ship's radar reads GND under 500 m.
- **Kestrel kept missions after a relog.** Leaving to the menu drops your open missions, but
  the game doesn't log it. They now leave the list when you join a server again. A 30k back
  to the same server keeps them, as the game does.
- **Jumps to Stanton's gateways track on the map.** They sit far above or below the planets.
  The map measured them flat and lost the jump. Their distances are right now too.
- **Map jumped to Pyro or Nyx at a Stanton gateway.** Gateways share names between systems.
- **Lagrange stations are found on the map** under the game's full names, like HUR-L1 Green
  Glade Station.

## [2.0.0-beta.17] — 2026-12-24

### Fixed
- **The 30000 alert blamed the server.** A timeout only means nothing arrived for 30 s, and
  your own connection dropping looks the same. The alert now says it could be either.

## [2.0.0-beta.16] — 2026-12-24

### Added
- **3D models for 45 more vehicles.** Ground vehicles, the Dragonfly, X1, Nox, Pulse, M60
  and HoverQuad turn as real models in Holo Bay. Multi-part vehicles are put together from
  their cab, rear body, modules and wheels: the MFC, MTC and MDC, the Spartan and Auxilia,
  the Ursa and Nursa, the Cyclones. The Caterpillar keeps its outline.

## [2.0.0-beta.15] — 2026-12-24

### Added
- **Flight data in crew and gunner seats.** The game sends crew speed, altitude, mode and
  boost, and the quantum jump in progress. Kestrel's turret panel shows them. Fuel and
  heading only reach the pilot.
- **Your own ship losses stand out.** Kestrel marks ships you own in red, "Glory111
  destroyed your Galaxy", and pops a SHIP LOST alert. Blowing up your own ship no longer
  counts as a kill by you.

### Removed
- **SURFACE map.** The game sends no position on a planet's surface, so it could show the
  places you flew near but never you. Near a planet the map stays on SYSTEM or LOCAL.

## [2.0.0-beta.14] — 2026-12-23

### Fixed
- **New ships showed as class names.** The Origin M60 read "ORIG m60", with no maker,
  picture or working wiki link. Ships the RSI ship matrix doesn't list yet now take their
  name, maker and role from the game files: M60, Origin Jumpworks, Light Fighter.
- **Ship wiki links and pictures.** Every ship link was checked against the wiki. Editions
  and game variants now open the right page: Carrack w/C8X goes to Carrack, Corsair PYAM
  Exec to Corsair, Mercury to Mercury Star Runner. Thumbnails follow the same page.

## [2.0.0-beta.13] — 2026-12-22

### Fixed
- **ASD logo didn't match the gun.** The Model-K2 card showed ASD's corporate star. It now
  shows the red triangle and ASD wordmark printed on the gun, taken from the game's decals.

## [2.0.0-beta.12] — 2026-12-22

### Fixed
- **"Disconnected (code 30076)" on every load-in.** That's the game closing its own menu
  connection as it joins a server, not a lost connection. CSR no longer alerts on it or
  counts it with network faults. Logs are re-read once on the next start.
- **Last ship card used the old outline.** On foot it now turns the same game model as the
  DEFENSE card.
- **≈ YOU stuck near Stanton Gateway.** QT drops you about 50 km out and the short hop in
  counted as a cut-short jump. Hops under 2,000 km aren't tracked now, and the estimate
  clears as soon as the game names the place you're at.
- **Map jumped to a planet's SURFACE in a station hangar.** The hangar's air and floor read
  like flying in an atmosphere. SURFACE now needs a planet or moon under you.

## [2.0.0-beta.11] — 2026-12-22

### Added
- **Nyx QT points on the map.** Glaciem transit points Alpha, Bravo and Charlie and the ten
  named breaker stations (BRK-127 and up), read from the game files. The unnamed QV Breaker
  and QV Extraction Stations show as small dots. Breaker stations that sit together share a
  label.
- **Stanton and Pyro QT points.** CRU-L2 and CRU-L3, and Pyro's 25 Lagrange points, which
  also show on the planet's LOCAL view. Comm arrays, mining bases, Pyro clusters and RAB/RMB
  points show as small dots with the name on hover.
- **Your ship moves during quantum.** YOU slides along the QT route as the jump goes, from the
  game's remaining distance. Flown part solid, the rest dashed, with the % on the label.
- **≈ YOU after a cut-short jump.** A cancelled or interrupted jump leaves a hollow marker
  where you dropped out. It stays through a relog until the game names a new place, you jump
  again or you change system. A jump without a destination name is matched to a place by
  its length.

### Fixed
- **Tablets and phones showed the outline hologram.** The tablet link didn't serve the ship
  models. Only Kestrel on the PC got them.
- **Map jumped to an empty LOCAL view.** At Stanton Gateway it showed Nyx I alone. LOCAL now
  only opens at a planet or moon with moons or stations around it. Gateways, stations
  orbiting the star and bare planets stay on SYSTEM. The LOCAL button hides when there's
  nothing to show.
- **QT label sat in the map corner, next to another marker.** The target now carries its own
  "QT → PSS Alpha" label, on the side away from the sun, and its small station label steps
  aside. The full QT line with the ETA moved to the list beside the map. At a gateway the
  YOU label sits above the marker, clear of the gateway's own label.
- **5.0 guns had no maker logo or picture.** The Model-K2 Rifle showed a bare card. Makers
  now come from the game files: the Model-K2 shows the ASD logo, 16 blueprints gain a maker.
  Gun pictures also try the wiki's own name for the gun (the Model-K2 is its Model-K2 DMR).

## [2.0.0-beta.10] — 2026-12-22

### Fixed
- **Times downed counted one downing as four.** 5.0 sends the downed event several times
  within a split second. A repeat within 5 s now counts once, on the dashboard and in
  Kestrel. Recordings are re-summarized once on the next start.

## [2.0.0-beta.9] — 2026-12-22

### Added
- **Real ship models in Holo Bay.** The hologram draws your ship from the game's own
  exterior model, about 20,000 triangles, on the GPU. Devices without WebGL keep the
  outline hologram. If the browser drops the GPU context, Kestrel shows the outline until
  it's back.
- **Air you can't miss.** A wide AIR band replaces the small lamp: CABIN AIR in the cockpit,
  AIR in the suit panel, on top of the phone card. Green when breathable, amber while
  pressure drops or rises (VENTING, REPRESSURISING), red with "helmet on" when there's none.
  Losing air flashes the band and the panel edge and pops a toast. On the tablet the band
  also takes the top strip until the air is back.
- **Heart rate beats.** The HEART tile is an ECG that beats at your real rate. The bpm in the
  YOU header and on the phone band beats too. Colour by rate: LOW up to 49, REST 50-99,
  UP 100-139, HIGH 140-169, MAX 170 and up.
- Reduced motion in your device settings stops the flashing, beating and scrolling. Colours
  and text still change.
- **The map follows you.** It switches system when you jump. SYSTEM in open space and
  during quantum, LOCAL near a station, moon or planet, SURFACE when you land, walk on a
  planet or fly in its air (if CSR knows places there). Same on the main map, NAV and the
  phone. A tap holds until you move on.
- **QT route on the map.** Picking a destination shows QT ROUTE SET with the fuel estimate in
  NAV and on the map, plus "surface" when it ends on a planet. 5.0 logs no name for it.
  Once the drive spools, Kestrel names it from the game, counts down the ETA and draws a line
  to it. The route clears when the jump ends, when you pick another, or after 30 min.
- **Missions on the SURFACE map.** A mission whose objective names a place you've flown near,
  like "Recover Lockbox from Warrior's Pride Depot", gets its number on that place. The
  mission list shows the place and planet.

### Fixed
- **Kestrel missed hits in combat.** The game flashes its hit light for a second or two.
  TAKING HITS now stays up 4 s after the last flash.
- **No shield ripple when shields wore down.** Shields drop about 1% a hit. The hologram
  now ripples from the side that lost 0.5% or more, and on every new hit.

## [2.0.0-beta.8] — 2026-12-22

### Fixed
- **5.0 armor and gun names.** Items the wiki doesn't list yet showed as game class names
  (rrs_specialist_heavy_core_01_06_01). CSR now names them from the game files: Morozov-SH
  Core First Legion R2, Model-K2 Rifle.
- **Kestrel kept injuries after you died.** 5.0 logs no death line. Kestrel now reads your
  death from the items the game lists for your body, clears your injuries and counts the
  death.
- **Kestrel showed an old place.** On 5.0 Game.log's place only moves when the game asks for
  a location's inventory, so Kestrel stayed on Stanton Gateway after you reached Nyx I.
  Kestrel now takes your place from the game's live location and the log only when that's
  missing.
- **Last ship lost its fuel when you powered down.** The game stops sending fuel and hull
  once the ship is off. Kestrel keeps the last readings for that ship.
- **Kestrel kept finished missions open.** After a respawn 5.0 announces your open
  contracts again. Kestrel counted each as a new mission and only closed the newest copy.
  It now keeps one per mission and ticks off the last step when the mission completes.

## [2.0.0-beta.7] — 2026-12-22

### Added
- **SURFACE map in Kestrel.** A third map mode next to SYSTEM and LOCAL. It draws the
  planet flat with the places you flew near on 5.0, coloured by kind, plus terrain
  regions. Places come from all your logs and the current session. The button shows up
  once the planet has places. North and east may not match the game's starmap.
- Logs are re-read once on the next start.

## [2.0.0-beta.6] — 2026-12-22

### Added
- **Holo Bay.** Kestrel's DEFENSE card shows your ship as a turning 3D hologram.
  - The ship turns with your heading. A compass ring under it marks north, an HDG box
    shows the number. Turret and copilot seats get no heading from the game and read "—".
  - Shields are a shell around the ship, one colour per side. A side that drops sends a
    ripple out from it. In NAV the shell goes grey, the game turns shields off there.
  - Hull % tints the ship cyan, amber below 70, red below 35.
  - Gun spots light up when ready. Your turret gets a YOU ring.
  - Gear legs extend and retract with the game. Quantum shows the spool on the projector
    floor. Missile lock turns the floor red.
  - Ship shapes come from the game models. Ships without one get a shape built from
    their size.
  - Phones get a small hologram with the heading in the top card. On foot, the last
    ship card shows the ship you left turning.
  - Reduced motion in your device settings stops the extra movement. Heading still
    turns the ship.
- **Kestrel ship data for 47 more vehicles.** The Caterpillar, M60, RAPTOR, PELICAN,
  hover bikes and ground vehicles now have seats, guns, components and outlines.
- **Kestrel on bikes and ground vehicles.** No NAV/SCM, gear, ATC or quantum keys where
  they don't apply. Ground vehicles get one speed band up to their top speed, bikes read
  MAX instead of NAV. The state chip says MOVING, STOPPED or HOVERING. Vehicles without
  shields draw no shield shell.

### Fixed
- **Your handle on 5.0.** The game no longer writes the login line with your handle. CSR
  takes it from the connection line instead. Without it some 5.0 sessions read as a
  reduced-logging build.
- **Deaths on 5.0.** Game.log no longer logs your deaths. For 5.0 sessions CSR counts
  them from the telemetry recording, so deaths need telemetry on.
- **Kestrel EJECT key on ships without eject seats.** The Galaxy, Hammerhead, Perseus,
  Constellations and 40 more carried a leftover eject handle in the game files. Kestrel
  now only shows EJECT for seats with a real ejection setup, rebuilt from 5.0 files.
- Logs are re-read once on the next start.

## [2.0.0-beta.5] — 2026-12-22

### Added
- **Kestrel K-7 keys send to the game.** Turn on Game Telemetry Actions in Options >
  Comms, FOIP, VR & Head Tracking. Gear, doors, locks, lights, wings, NAV/SCM, quantum,
  ping, hail, ATC, power, IFCS and set mode on the ship deck. mobiGlas, starmap, helmet,
  flashlight, visor wipe and 34 emotes on foot.
  - A key reads "sent" until the stream shows the change, "no effect" after 5 s. Wings,
    ping, hail, ATC and quantum just flash "sent".
  - Self-destruct, eject and emergency exit have a cover. The first tap opens it, a
    second tap within 4 s sends. During a self-destruct the screen flashes red and the
    key turns into CANCEL with the seconds left. The game sends no countdown, so
    Kestrel only shows one it started.
  - With Game Telemetry Actions off, a key reads "actions off" and says where to turn it on.
  - A key whose state the ship doesn't send (Galaxy VTOL) just flashes "sent".
  - CSR passes on the deck's own keys only.
- **Auto-ping.** AUTO on the PING key steps through every 3 s, 2 s, 1 s and off. It pings
  while you're in the pilot seat and Kestrel is open. Off when you leave the seat, the
  game stops or after 10 min. Pinging shows your position.

### Removed
- Missile mode and leave seat keys. The game doesn't allow them as remote actions.

## [2.0.0-beta.4] — 2026-12-22

### Fixed
- **Kestrel K-7 on 5.0.**
  - In a seat the game reports the cabin, not the outside. The card says CABIN, judges
    the outside by air density only and hides gravity. Outside values show on foot and
    on EVA.
  - Quantum travel shows QT, the ETA and the destination. The game's speed reads a flat
    112 m/s while travelling.
  - IFCS lights are on or off. 5.0 sends a switched-off mode as empty.
  - Shields: one ring for bubble ships, the right face on each side for quadrant ships.
  - G reads 0 when the game leaves it out. Junk G maximums are hidden.
  - EVA: no air, 0 g and no radiation show as values.
  - Guns keep their spot on the ship drawing when the game reorders them.
  - Remote turret consoles and second seats get the right view. A second seat that flies
    gets the pilot view.
  - Seats changed are counted from the seat name. 5.0 sometimes skips the seat event.
  - The map follows the stream's system before Game.log names a place.

## [2.0.0-beta.3] — 2026-12-21

### Fixed
- **Telemetry on 5.0.** CSR sends the game's telemetry passphrase, read from your game
  profile. Turn on Game Telemetry in Options > Comms, FOIP, VR & Head Tracking, or click
  **Enable**. Enable now adds the 5.0 line to a user.cfg that only has the 4.10 one.
- **"Game refused the connection"** shows when Game Telemetry is off or the passphrase
  changed.
- **Contracts done on 5.0.** The game no longer shows "Contract Complete:" in front of the
  title. The Contracts list on Missions now counts it from the mission's end. Logs are
  re-read once on the next start.

## [2.0.0-beta.2] — 2026-11-26

### Added
- **New version notice.** The sidebar shows when a new CSR release is out, and a newer
  beta to try. The beta can be hidden. On narrow screens the status light gets a dot and
  its menu lists them. CSR checks GitHub every 6 hours. `"check_updates": false` in
  csr_config.json turns it off.
- **Time on a server, next to playtime.** Playtime is how long the game ran, menus and
  loading screens included. Overview and Activity now also show the hours spent on a
  server, from joining one to the next return to the menu or quitting. Sessions whose
  logs Star Citizen has deleted have no join data. The line says how much of your
  playtime it covers when that's under 95%.

### Changed
- The first start after updating re-reads every log once (a minute or so) to work out
  time on a server.

## [2.0.0-beta] — 2026-11-25

Telemetry and the Kestrel K-7 Flight Slate. Beta: telemetry is new and tested on
LIVE 4.10 only.

### Added
- **Kestrel K-7 Flight Slate.** A live screen for a tablet or phone beside your keyboard.
  Seated: speed, fuel, G, IFCS and power, weapons, countermeasures, warnings, shields and
  hull. On foot and EVA: vitals, injuries, suit and loadout. Contracts, HUD notices, your
  location and ships destroyed nearby from Game.log. Click **Kestrel K-7** at the top of
  the sidebar for a QR code. **Open on this PC** shows it in a browser tab. The screen
  stays on while Kestrel is open. The SCREEN key goes fullscreen.
  - **Your ship's own keys:** quantum, gear, wings, VTOL, doors, locks, lights, ATC, hail,
    eject per seat and self-destruct with the ship's timer. Keys show state only. Nothing
    is sent to the game yet.
  - **Missions:** objectives with their state, giver, standing, rep and blueprint chips,
    and the objective's place pinned on the map. Abandoned, failed and completed
    contracts leave the active list.
  - **What you hold:** the item in each hand from Game.log, weapon draws included.
  - **Last ship** survives page reloads and CSR restarts.
  - **Notices** show once, then stay in the bell and on FEED. Party invites, friend
    requests and shared contracts wait as cards until you answer in game.
  - **On 4.10:** SCM and NAV come from the shield and quantum drive lights. Altitude
    reads in metres. A gun that runs dry shows as charging. DEFENSE counts hits. Hull,
    shields and QT fuel read "not sent" since 4.10 doesn't send them. In a seat, the
    game reports the cabin, so that section says Cabin.
- **Tablet & phone access.** Off by default. Turn it on from the Kestrel K-7 drawer or the
  Telemetry settings for a QR code and a private link on port 7890-7899. Serves Kestrel
  only, on your LAN only. Windows asks to allow CSR on the network the first time.
- **Telemetry recording.** CSR records the game's own telemetry stream while you play:
  wallet, flight, weapons, warnings, on-foot and seat state, survival. The game's
  telemetry setting starts off. Click **Enable** in Backup & Transfer → Telemetry. It
  adds `grpc.client.server.enabled = true` to your channel's user.cfg, with a `.csr-bak`
  backup, and takes effect on the next game launch. CSR must be open while you play. One
  CSR window records at a time.
- **Career stats from telemetry.** Wallet on Economy. Flight records, How you fly and
  Weapons on Flight & Travel. Warnings & countermeasures on Combat. On foot & in seat and
  Survival on Activity. Cards show "From N of M sessions with telemetry".
- **Detail and retention.** Full, Normal or Light (about 1.7, 0.4 and 0.1 MB per hour).
  Keep recordings forever, 1 year, 3 months or 1 month. Pick which groups to record.
- **Space limit.** Recordings stay under 1 GB by default (250 MB to 5 GB, or no limit).
  Oldest go first. Career stats from them stay.
- **CSR lives in the tray.** No console window. Its icon sits by the clock: click it for
  the dashboard, right-click for Refresh logs, Start with Windows, Open log, Open data
  folder and Quit. Crashes and disconnects show as Windows notifications.
- **Start with Windows**, from the tray menu or the status light. CSR starts in the tray
  at sign-in without opening a browser tab.
- Starting CSR while it's already running opens the running one's dashboard.
- **Pictures for 116 more blueprints**: ship components, guns, armour and flight suits.
  Where the wiki has no picture, CSR loads one from [xparrow-lite](https://xparrow-lite.pages.dev),
  a Star Citizen fan site, while you view the page. Nothing of theirs is stored.

### Changed
- **Top bar menus.** Backup & Transfer, Refresh Data, Alerts and the status menu have
  a cleaner layout, larger text and shorter wording. Alerts and status open as a sheet on
  narrow windows.
- **Config saves are atomic.** CSR never overwrites a csr_config.json it can't read.
- **CSR refuses requests from other websites.** Origin and Host are checked.
- CSR's output goes to `CSR-data\csr.log`, the run before kept as `csr.log.1`. Open it
  from the tray or the status light. `--console` shows it in a window instead.
- CSR keeps running with no dashboard open. It used to quit after 15 minutes.
- `CSR.exe` carries its name, version and publisher in Windows file details
  (right-click → Properties → Details). Antivirus tools trust an exe with details more.

### Fixed
- Telemetry settings say when a game build starts no telemetry service. 5.0 PTU (build
  13273298) reads the setting but starts none.
- Refresh Data cards were titled Export backup and Import / merge.
- The alert bell's link to a crash opens Stability's Crashes page again.
- Tech Preview places showed their raw code, like "cluster ht a agriculture l 002 (Green
  Dale)". They now read Green Dale.

## [1.11.0] — 2026-11-24

### Added
- **Since the 4.8 wipe, and before it.** Two new scopes next to Career and the patches.
  CSR opens on **Since 4.8 wipe**. **Before 4.8 wipe** holds everything earlier. Patches
  go by number, previews and unversioned builds by date. Players who started after the
  wipe see Career only, since it's the same thing.
  Playtime by Patch fades the patches outside the chosen side of the wipe.
- **Every page has a menu across the top.** Each section of a page is a tab with its
  icon, its name and its headline number. Only the open tab shows, so pages are a
  fraction of the length. The menu sticks under the top bar and CSR remembers the open
  tab per page. Flight & Travel, Combat, Legacy Combat, Missions, Economy, Activity and
  Your Machine all use it. Missions is split into Outcomes, Contracts and Cargo Hauling,
  Activity into Playtime and When You Play.
- **Blueprints pages:** Overview, Find a Blueprint, Pinned, Collection, Standing, Your
  Library and Unlock History. Collection has a chip per category (Armour, Ship
  Components, Ship Weapons, FPS Weapons, Magazines & Gear) with your count, and Rows or
  Cards.
- **Stability pages:** Overview, Crashes, Back to Menu, Lost Player, Outcomes, Servers
  and Inventory, each with its number on the tab. The Overview has the four headline numbers, your last crash, rough sessions by
  patch and what has crashed you. Clicking a cause opens Crashes filtered to it.
- **Live monitoring is one line** at the top of every Stability page: game state and
  each channel's idle time.
- **Every blueprint has a row.** Each collection page lists its blueprints as rows, a
  square per blueprint.
  - **Ship components**: a row per type and size, a column per class (Military,
    Civilian, Industrial, Stealth, Competition), the grade on each square.
  - **FPS weapons**: a row per gun, the base gun first, then its variants.
  - **Magazines & gear**: magazines and mining lasers by maker, clothing and decor.
  - **Armour** adds the pieces outside a set. **Ship weapons** adds the one-size weapons.
  - Hover a square for its name, class, grade and maker. Amber: received in the last
    30 days. Started, Complete and Untouched tabs on every board.
- **Cards view.** Each collection page switches between Rows and Cards: every blueprint
  as a card with its picture, size, class, grade and maker. Owned or missing, search. A
  missing card says how many missions drop it.
- **Click any blueprint for its missions.** Every square, set piece, ladder dot, card,
  search result and latest unlock opens a panel on the right: picture, owned or missing,
  pin, the missions that drop it, the standing each needs, the drop chance and a wiki
  link per mission. Esc closes it.
  Missions are grouped by faction with your standing at the top of each group. Each
  mission is one line with an Open or "rep to go" badge, and a second line with the
  drop chance, rep, what it needs and how often you've done it.
- **Find a blueprint.** A search at the top of Blueprints: name, maker, class or grade.
  Each result says owned or missing and the next step: "open now" with the mission, or
  how much rep you're short and with whom. The search box in the menu goes straight to it.
- **Pinned blueprints.** Every blueprint has a ☆ Pin button. Pinned ones turn amber and
  read ★ Pinned. **Pinned** in the top bar lists your pins from any page with each one's
  next step, and counts the ones still to get. Click one for its missions. Pins are saved
  in your browser, per account.
- **Card pages.** Cards page through 48 at a time.
- **Retired or unknown missions are folded** under a line you can open, below the
  missions you can run.
- **Blueprints with no known source are marked.** The catalogue lists every craftable
  blueprint in the game files. 920 of 1,628 have no mission and aren't given by default.
  Their squares are dashed, their cards say "no known source", and the totals split what
  you're missing into "from missions" and "no known source". Some come from events: your
  XenoThreat rewards did.

### Changed
- **Pins and your main account are saved in CSR's data folder** (`csr_prefs.json`),
  not the browser. They survive a new browser, a different port and a reinstall, and
  Backup & Transfer carries them. Import adds the backup's pins to yours and keeps your
  main account. Whatever an older CSR saved in the browser moves over on first start.
- Titles and menus are in title case. Small words (a, and, of, to, per, with…) stay
  lowercase.
- Page banners are shorter.
- Phones and tablets: the top bar scrolls away and the page menu takes the top of the
  screen. Menus that don't fit scroll sideways with a fade at the edge. Headline tiles
  sit two to a row, and the banner shows figures only.
- The top bar on a phone is two rows: page title with pins, alerts and status, then the
  account picker with backup, refresh and theme. The scope line under it is one line.
- **Crafting catalogue updated to 4.10.3**: 1,628 blueprints. The Skarnov rifle and its
  battery and the Raider Camo Palatino pieces now match.

### Fixed
- **Grey's Market guns had no maker or logo.** The Killshot, Pulverizer, Ripper,
  Tripledown and Boomtube carry no maker in the game data. They now show Grey's Market.
  UltiFlex and Sakura Sun guns got their makers too, and Amon & Reese replaces the
  wrong "Ammo Response".
- Sakura Sun and Vanduul showed a photo where their logo should be.
- The scope line at the top of each page had no space under it.
- **Home inventory showed 1% after a session that loaded only part of it.** The game
  logs your home inventory only when you move an item, and only what it has loaded by
  then. A reading under half of the ones around it is now a partial load. The headline
  uses the last full load and names a newer partial one under it. A **Partial loads**
  tile counts them. The chart is one bar per session, partial loads in grey. Other
  locations show their highest reading in the last week each was read.
- Notes and callouts use the full width of their box.
- Crash rows are one line. The stock "fault inside Star Citizen" sentence is gone from
  each row. A sentence about that crash still shows after the place.
- **Every web link opens in a new tab**, including any built without one.
- **Stealth components showed as "Sth/2/A Umbra" under Other.** The game writes stealth
  as "Sth". They now read Umbra, Shimmer and Veil, under ship components.

## [1.10.0] — 2026-11-23

### Added
- **On this page** (sidebar). Tabs with three or more groups list them under the nav.
  Click one to jump to it. The group you're reading lights up as you scroll. Hidden on
  the icon sidebar and on short windows.
- **Pictures on Flight & Travel, Combat, Missions, Economy and Blueprints.** Each page
  opens on its #1: your most-flown ship, most-drawn gun, top hauling destination, biggest
  ship purchase, closest armour set. In every ranked list of ships, guns, items and places
  the top 3 are picture tiles and the rest have thumbnails. Ships come from RSI, the rest
  from starcitizen.tools. Systems show their star or landmark (Nyx is the Glaciem Ring).
  Stations of one design share a picture: gateways, People's Service Stations, Onyx
  facilities, QV stations. Commodities show the cargo crate they ship in. Something with
  no picture at all shows its list's icon in the same slot.
- **Pictures load when you view the page**, from RSI and starcitizen.tools, as they scroll
  into view. The scan downloads none. The page went from 20 MB to about 2 MB. Offline,
  every picture slot shows its icon.

### Changed
- **HUD look.** Panels have bevelled corners and a cyan top edge, group titles sit on a
  lit cyan rail, readouts are larger, and the top entry of every list is amber. In the
  light theme the glows are off.
- **Text is easier to read.** One type scale, nothing under 12 px except heatmap and
  spec-sheet labels at 11 px. Sublines and notes are in the sans face, mono is for
  numbers and labels. Notes wrap at about 80 characters on any window.
- **Gun cards use the wiki's own data.** Type and ammo come from starcitizen.tools
  (Arlington Rifle is a Rifle, Gallant is Energy (Laser)).
- **Gun pictures show the gun.** Picked from the gun's wiki page: a flat lay or a plain
  background first, never someone aiming or holding it, a roadmap teaser or a WIP
  render. Update now picks again.
- **Update now also pulls the item catalogue.** Names, gun types and images for items
  added since the last release. Its date shows next to the other catalogues.

### Fixed
- **On a wide window the top bar and the cards didn't line up**, and everything past
  about 1,500 px was empty. Both now use the full width with matching edges. Charts stop
  growing taller at 460 px.
- **On a short window the sidebar footer was cut off.** The sidebar now scrolls inside
  itself when it doesn't fit.
- **Switching tabs kept the scroll position.** Scroll to the bottom of Flight & Travel,
  click Combat, and Combat opened at its bottom too. A tab picked from the sidebar now
  opens at its top. Changing patch or account on the same tab still keeps your place.
- **Ship and gun art never updated.** A refreshed catalogue pointed at new art, but CSR
  kept the picture it had saved under that name. The Galaxy kept its pre-release render.
  Art now re-downloads when its source changes.
- **Item names.** Arlington is the Arlington Rifle. Ten items carry CIG typos in the
  game data, fixed to their wiki names (an Antium helmet read "Antium Core Jet"). Items
  the wiki no longer lists keep their last known name. Placeholder names are ignored.
- **"Crafting catalogue offline" showed at every boot** when no catalogue was stale.
- **Place names were CIG codenames.** "Castra jump point (Nyx)" is the Stanton Gateway,
  "Kaboos" is the QV Logistics Station. The Stanton-side Nyx Gateway showed as the Magnus
  Gateway. Its code is the old Magnus gate. Before 4.4 it still reads Magnus.
- **Places now use the game's own names**, from its localisation and route log: Pyro
  outposts (Jackson's Swap, Shepherd's Rest), Onyx facilities, People's Service Stations,
  distribution centres, Lazarus transport hubs and aid shelters.


## [1.9.3] — 2026-11-23

### Fixed
- **Magazines for new guns showed their code** (Combat, Economy). The Arlington's
  magazine read *Hdgw Rifle Ballistic 01 Mag* in Gear lost on death. A magazine the
  SC-Wiki item index doesn't list yet is now named after its gun: *Arlington Magazine*.
- Named from their starcitizen.tools pages until the item index lists them: the
  **Verdict LMG** (Kastak Arms) and the **Myers (4x Telescopic)** scope. Buying the
  Arlington in a shop shows *Arlington* too.


## [1.9.2] — 2026-11-23

### Fixed
- **Vanduul ships had broken names** (Combat). Blade, Glaive and Stinger showed as
  *Blade PU AI VAN* or *Stinger AI Super Vandull*. NPC suffixes now come off from their
  first PU or AI word, whatever the faction, so the boarding and QIG Cutlass variants
  name cleanly too.
- **Ramming an orbital security sentry counted as a ship kill.** The game logs sentries
  with the same line as ships. Only classes with a ship maker's code count now.
- **NPC 600i and Reliant kills were named as one variant** (*600i Touring*,
  *Reliant Sen*). Those classes are the base hull. They show as *600i* and *Reliant*.

### Changed
- Parser **26**: the next refresh re-reads your archive once, about a minute.


## [1.9.1] — 2026-11-15

### Changed
- **The full re-read after an update is about 20× faster.** Logs now parse in worker
  processes, half your CPU threads up to 8. A log copied into another channel folder
  (same name, size and date) is read once. The copy was already dropped as a duplicate,
  now it isn't parsed first. On 3,790 logs (11.4 GB, 2,372 of them copies) the parse went
  from 286 s to 14 s, same sessions. Quick refreshes don't change.


## [1.9.0] — 2026-11-15

### Added
- **Ship kills** (Combat). 4.10.3 logs every ship destroyed again, with the killer's
  name. CSR counts the ships you destroyed, the ones you only crippled, kills of other
  players' ships and kills per 10 hours, with the reason split (combat, collision, self
  destruct) and the ships you destroyed most. NPC crime ships are named as their base
  hull: *Gladius*, *Vanguard Harbinger*, *Sabre Firebird*. Ships you lost list the latest
  ten with the date and who did it. Logged from 4.10.3.
- **Home inventory** (Stability). How full your home inventory is, from the capacity the
  game reports when you drag an item: used SCU against the 5,000 SCU cap, by month.
  Also failed sorts, the size of the largest inventory request against the 1 MB cap the
  game sends, operations dropped over that cap, and reward items announced. Over 100% the
  game counts the inventory as overloaded.
- **Drake Marauder and Gatac Hyūn.** Both are flyable in 4.10.3 and missing from RSI's
  Ship Matrix. CSR names them from the Star Citizen wiki until RSI lists them. Size and
  artwork stay empty, no source gives them.

### Fixed
- **Shader-cache logs counted as sessions.** Since 5 Nov the launcher writes
  `PSOCacheGen` logs into `logbackups`. CSR read each one as a 3-minute game session that
  died. They're skipped now, and ones already in your archive drop out.
- Ship names with accents match with or without them. *San'tok.yāi* resolves from its
  class for the first time.

### Changed
- Parser **25**: the next refresh re-reads your archive once.


## [1.8.0] — 2026-10-30

### Added
- **Loading screens** (Your Machine). The game logs how long each loading screen stayed
  up. CSR shows the median load into the PU, the slowest one, total time on loading
  screens and the median time from launch to login. Bars split loads by destination:
  Stanton, Pyro, Nyx, Arena Commander. A per-patch chart shows the median PU load.
  Screens stuck for over 15 minutes are left out and counted. Every patch.
- **Where your hours go** (Activity). Playtime split into starting up, loading screens,
  main menu, aboard a ship and on foot. Aboard time is logged from Dec 2025, older
  sessions show as *In game*. Sessions whose log Star Citizen has since deleted show as
  *Not split*.
- **Places visited** (Flight & Travel → Where you've been). The game loads your stored
  items when you land or dock, and again when an inventory or shop screen opens. That
  line names the place: cities, stations, rest stops, outposts, distribution centres,
  Wikelo's emporiums. CSR shows how many places you've been, your home base, and the 15
  you visit most with their first visit. Names come from the Star Citizen wiki. A place
  with no confirmed name gets a label built from the game's code for it (*Castra jump
  point (Nyx)*). Flybys don't show. Every patch.
- **Out of air** (Combat). Suffocation and depressurization from the game's stamina
  notices: episodes, time without air, the longest one, and how many had no helmet on.
  The two notices fire together and count as one episode. Episodes under 2 s are
  airlock blips and are left out.

### Changed
- Parser **24**: the next refresh re-reads your archive once.


## [1.7.0] — 2026-10-25

### Added
- **Ship time** (Flight). Hours aboard each ship and hours in its pilot seat, on the
  Most-flown ships card. A new tile shows time aboard any ship and time in other
  players' ships. Aboard time comes from the ship's crew channel, logged from 4.5.167
  (Dec 2025). Logging in already aboard counts from the server join to your last seat
  exit in that ship. Seat time is exact up to Nov 2025. Later builds don't log the seat
  entry, it starts at the first nav or docking line for that ship. Command Module time
  goes to its Caterpillar or Ironclad. The Wikelo F7 counts as an F7C-M Super Hornet
  Mk II. Every F8C variant counts as one F8C Lightning.

### Changed
- **Most-flown ships and Signature ships rank by time aboard** (Flight, Overview).
  Aboard time starts Dec 2025, scopes with older sessions say so. Patches with no
  aboard time still rank by sessions.

### Fixed
- Ship classes with a `_Military` or `_Stealth` suffix matched the wrong hull: the
  Guardian showed as Guardian QI, the Constellation Taurus as Centaurus, the Scorpius
  as Scorpius Antares.


## [1.6.0] — 2026-10-20

### Added
- **Gear lost on death** (Combat). About 30 seconds after you die the game writes down
  every item on your body, one line each. CSR reads that list: deaths with gear lost,
  items lost, guns lost, the most you lost in one go, what kind of thing it was
  (magazines, armour, medical, tools…) and the items you lose most often. The same
  line fires for other bodies nearby, so a list only counts as yours when most of its
  items are gear you put on earlier in the session. It is also the only trace an
  on-foot death leaves, so it counts deaths the ship-death figure can't see. Your head, hair and mobiGlas
  are on every list and are left out.
- **Servers** (Stability). Every PU join names the server, and the server ID carries
  its region: `pub_euw1b_…` is Europe. The new group shows your main region, joins by
  region, distinct servers joined, and server hops — joining a different server in the
  same session, after a 30k, a crash recovery or a shard switch from the menu.
  Rejoining the server you were on isn't a hop. A per-patch chart shows the share of
  sessions with a hop. The join line is in the log from June 2025.

### Changed
- **Crash rows say where and when it happened** (Stability). Each row now leads with
  what you were doing when the game went down: *Loading*, *Main menu*, *In game*,
  *Leaving to menu*, *Arena Commander* or *Star Marine*, followed by the place and how
  long you had been in the game when the log has them. The place is the jurisdiction the game last announced (UEE,
  microTech, Crusader Industries), not a star system or a landing zone; it turns up in
  11 of the 74 crashes checked. Time in is shown for *In game* and *Leaving to menu*
  only. When the log names the ship you were in, which among the crashes checked is
  only the case on 4.1 and 4.2 builds, the ship name replaces the phase word. The same
  bug crashing again within 30 minutes is folded into one *crash loop* row
  (*3 crashes in 12 min, same bug*). A row's arrow opens the details: exception, digest,
  the game's own message, memory in use and free, the errors the game logged in the ten
  seconds before the crash, every crash time of a loop and, for a failed attachment,
  what the parts were being attached to. *Copy a bug report* gets the phase, place,
  time in and last errors too.
- **What has crashed you is split into yours to fix and Star Citizen bugs** (Stability).
  Crashes that point at your machine (out of memory, graphics driver, hang) sit on the
  left with the usual fix and the date of the last one. Once you've played 50 hours
  since the last one, it reads *none since 29-Mar* with a tick. Bugs inside the game sit
  on the right with how many distinct bugs they spread over and the worst repeat
  offender. Click a line to filter Every crash to it.
- Parser **22**: crash context, gear lost and servers are all read from the log, so the
  next refresh re-reads your archive once.

## [1.5.2] — 2026-10-16

### Added
- **Lost your player** (Stability). The soft crash where the game keeps running but
  you have no body, nothing responds and the starmap won't plot a route. Star Citizen
  never logs it as an event; the one line that gives it away is the starmap cancelling
  a route because there is no player entity to route for. That line was checked against
  about 3,700 logs and appears in none of the clean ones, so it is the trigger. Hits
  within ten minutes of each other are one episode. The Stability tab gets a group
  between Crashes and Back to the main menu with the count, the rate per 10 hours,
  sessions affected, the recent list and a monthly trend; the live watcher raises
  *Lost your player* once per channel per ten minutes while it is happening. CSR only
  sees an episode once you open the map or pick a QT target — close the game without
  touching the map and it isn't counted. The session still rates as it ended: a clean
  quit after a soft crash is still a clean quit. Parser 19, so the next refresh
  re-reads your archive once.

## [1.5.1] — 2026-10-16

### Fixed
- **An updated exe kept the catalogues an older install had cached.** The bundled ship
  matrix, mission index and blueprint catalogue were only copied into `CSR-data` when
  no file was there yet, so a 1.5.0 install over 1.3.0 went on reading the ship matrix
  cached in July: the Constellation Mk V Centaurus was still filed as a Phoenix Emerald,
  the Phoenix and the Emerald still showed as two ships, the catalogue still said 1,600,
  and the planner had no missions for any blueprint. A bundled copy with a newer pull
  date now replaces the cached one on start-up; a cached file in the old shape (no date)
  always gives way. Nothing else changes — your archive, settings and art are untouched.

## [1.5.0] — 2026-10-16

### Added
- **Blueprint planner** (Blueprints). Pick a blueprint — type its name, or press *plan*
  on any row of the list — and CSR shows the missions that drop it, the faction and
  standing each one needs with the reputation threshold behind it, the drop chance,
  the reputation a completion gives, and how many times you've completed that mission.
  Beside it, **Standing floors**: for every faction, the reputation your matched
  completions alone would have earned, the rank that implies, and what's left to the
  next one. The game never writes reputation to the log, so a floor is a minimum —
  missions CIG has retired, event bonuses and resets are invisible — and the planner
  marks a gate *open at your floor* rather than claiming your rank. Mission data,
  gates and ladders come from the SC-Wiki's mission index (~1,800 missions, 35
  factions), cached and refreshed with the other catalogues; the blueprint catalogue
  now carries each blueprint's unlocking missions.
  - Parser version **18**: completed contracts are now kept by class, not just taken
    ones, which is what the floors are built on.
- **Cargo hauling** (Missions). The delivery objective of a hauling contract is written
  to the log as *Deliver 0/183 SCU of Potassium to Ruin Station*, so CSR now adds up the
  SCU on every hauling contract you completed: total, biggest single run, SCU per
  contract, and the split by commodity and by destination. SCU on runs that failed or
  were abandoned is shown separately and not counted. From the HUD notices, 4.5 onward.
- **Injuries & treatment** (Combat). The HUD's *Injury Detected* warnings (severity,
  body part, tier — 4.4 onward) and the med-bed surgery event (every patch) make a new
  group: injuries, how many were severe or worse, treatments that went through, and
  whether the bed was in a hospital or a ship's medbay, with bars for where it hurt and
  what the bed fixed.
- **Jumps as crew, time in a party, CrimeStat rises** (Flight & Travel → Where you've
  been). The quantum-calibration notice names the pilot, so a jump someone else started
  is a crew jump — with a list of the pilots you flew under. Party time runs from
  accepting an invite to leaving the group (a party you host leaves no trace in your
  log). CrimeStat rises are the HUD's *Rating Increased* notices.

### Changed
- **The look.** A redesign that keeps the HUD character (the display and mono faces,
  cyan and amber, the accent line) and calms the rest: frosted panels with soft
  corners, one hero per page instead of rows of equal tiles, and better contrast on
  dim text in both themes.
  - **Top bar.** Channel, account and patch live behind one *scope pill*
    (`LIVE · archelium · CAREER`) with the patch arrows beside it. The first-run
    "pick your main account" note opens that popover itself and leaves an amber dot on
    the pill until answered. The sidebar collapses to icons from 1120 px.
  - **Overview.** A pilot hero (avatar, handle and org, rank, the missions ring, hours
    played), the playtime-by-patch chart as real buttons — keyboard-reachable, with a
    hover card showing the build and dates, amber for the selected patch only — three
    stat clusters, and signature cards with the maker placard and one FLOWN range chip.
  - **Charts.** The tilted 3D donuts on Flight, Combat, Missions and Stability are flat
    split bars with a legend; the leader-line labels used to collide on small slices.
    Hull-size colours are keyed by name, so *Large* stays amber whatever the order.
  - **Blueprints.** Armour sets in two columns, slots a set never had shown as a dot
    rather than an empty box, complete component cells filled solid, the planner card
    stays in view while the standing floors scroll, and the list shows 20 a page.
  - Every element id and keyboard handler survived, so refresh, backup, alerts and the
    status light work as before. The light theme was designed alongside.

### Fixed
- **The Constellation Mk V Centaurus was filed as a Phoenix Emerald.** The RSI ship
  matrix CSR ships with was 83 days old, the Centaurus wasn't in it, and the nearest
  name won. The matrix, the mission index and the blueprint catalogue now carry the date
  they were pulled; at boot a copy older than 14 days is **reported, not refreshed** — the
  console says so, and *Backup & transfer → Online data* shows each catalogue's age with
  an amber note. **Update now** in that panel re-pulls all three along with the art and
  your dossier, and says up front that it takes about two minutes (the blueprint
  catalogue is one API call per blueprint). Nothing fetches on its own at startup. With the
  current matrix the Centaurus and the **Sabre Raven EX** resolve to themselves, and the
  **Phoenix Emerald** folds into *Constellation Mk IV Phoenix* — which is what 4.10.2
  did in-game, where Emerald became a livery. Your Emerald flights and your Phoenix
  flights are one ship now, before and after the change. Also new to the matrix:
  Skylark, S-65 Stingray, ATLS IKTI Akuma.
- **The Arlington rifle had no picture.** Its wiki page is *Arlington Rifle*, CSR only
  asked for *Arlington*, and the miss was cached for good. Bare model names now also try
  the typed titles, and a cached miss is retried on the next build.
- **A tractor beam counted as 19 reloads.** The 4.10 reload rule took every quiet
  re-attach of a magazine as a swap, and the tractor beam re-attaches its battery with
  the same id every few seconds while in use. A reload now needs a *different* magazine
  id in the port. Checked against a session with a known six magazines fired: still six.
- **Ammo repools were being added to reloads in 4.10.** The *AmmoRepool* request is
  still written in 4.10 (an earlier read of the first 4.10 sessions found none), and
  topping a magazine up from a box is not a reload. From 4.10 reloads are magazine
  swaps only; repools are shown beside them. Before 4.10 the repool stays the reload
  signal, as it was.

### Checked, not changed
- **4.10.2 logs** (builds 12881860 and 12913470) parse into the 4.10 scope with every
  existing metric firing. The client's FileVersion is back to the `4.10.197.x` form.
- **Still no kills** — a week of sessions with ship and NPC kills produced no kill,
  death or destruction line of any kind. Ship deaths still log and still count.
- **Zero blueprints in a week** was confirmed by the player: none were received.

## [1.4.0] — 2026-09-06

### Added
- **Blueprints.** A new section listing every crafting blueprint the game has handed
  you — and every one it hasn't. Patch 4.7 introduced them, and the client announces
  each one as a *Received Blueprint* notification, the only trace they leave in the
  log. CSR collects those across your whole history, counts each blueprint once, and
  shows the library with a category filter, a search box, first-received dates and a
  per-month unlock chart.
  - **What you're missing.** The SC-Wiki publishes its extraction of the game's
    crafting data — about 1,600 blueprints — and CSR fetches it (cached, bundled with
    the exe). An **Owned / Missing** toggle flips the list between what you have and
    what you don't, each missing entry noting how many missions can unlock it, and a
    per-category progress card shows owned against the catalogue total. "Missing"
    means *never seen received in your logs on this PC*, and the catalogue includes
    blueprints that exist in the files but may not be obtainable yet — so it is a
    wish-list, not a to-do list. Every entry links to its wiki page.
  - **The game's own names.** The notification carries whatever your UI displays, so a
    community language pack (StarStrings, ScCompLangPack) leaves its renamed components
    in your log: `Mil/1/D Tundra`, `MIL-2A "XL-1"`, `BlackFire Racing Helmet`. CSR
    matches each back to the real item — by game id first, then by the catalogue's
    spelling, then by the one entry containing every word of the logged name — and
    shows the original name, keeping what your UI said as a search alias.
  - **The collection board.** A collector's question isn't "how far along is Armour"
    but "which set am I one piece from finishing" — so the section now opens with
    **armour sets** (a square per slot, filled or hollow, sorted by pieces to go, with
    Started / Complete / Untouched tabs), **ship weapons as size ladders** (one family
    per row, S1 to S6 — Omnisky 6/6, Deadbolt 2/6) and a **ship-component grid** of
    type × size, each cell owned / in the catalogue. Sets are read off the game's item
    ids — the pieces of one set share a variant number, which holds even where the
    names don't (the ADP set's helmet is the *Balor HCH*); flight suits pair helmet and
    suit by name; weapon families are the class with the size token removed. Single
    pieces aren't sets and stay in the list, which now sits below the board.
  - **Categories** — armor, FPS weapons, magazines & batteries, ship weapons, ship
    components, flight suits, mining & salvage, and for the catalogue also attachments,
    clothing, medical, food, tools and flair — come from the game's item id, so owned
    and missing are classified identically. Every row carries a short *kind* — *Energy
    Pistol*, *Heavy · Arms*, *Laser cannon · S6*, *Cooler · S0* — so the list reads
    without opening the wiki.
  - **Honest about its limits.** There is **no ownership list in the log** — the
    crafting library is fetched from CIG's servers and never written down — so the
    count is a floor, not an inventory. Blueprints received before 4.7, or on a PC
    whose logs were never imported, can't be seen. A duplicate drop is counted once,
    with the repeat marked `×2`. PTU and Tech-Preview run on a copy of your account
    and show their own libraries under those channels.
  - Names that contain a quoted skin — `Atzkav "Mirage" Sniper Rifle` — are read in
    full. A first draft stopped at the inner quote and silently merged every skin of a
    gun into one entry; the difference was 217 blueprints versus the real 229.
  - Language packs also add a `[BP]` badge and, in some versions, wrap the whole
    notification in markup. A first draft anchored on the quote that normally precedes
    the text and lost 15 blueprints to that wrapping. Nothing is anchored on it now, and
    repeats of one notification are deduplicated by its id.
  - Parser version **13**: the first run after updating re-reads your logs.
- **Where you've been** (Flight & Travel). Star Citizen writes every HUD notice to the
  log from patch 4.5 — *Entered microTech Jurisdiction*, *Entering Armistice Zone*,
  *Hangar Request Completed* — and CSR now reads them: **hangars requested**,
  **landing-zone visits** (armistice stays ten or more minutes apart), and the
  **jurisdictions** whose space you entered, with sessions in Pyro's lawless space
  (Ungoverned, Rough & Ready, People's Alliance) called out. Klescher counts too.
- **Contracts by name** (Missions). The *Contract Accepted* / *Complete* / *Failed*
  notices carry the game's own titles — *Combat Gauntlet - Scenario #1*, *Help Protect
  Site* — so the Missions tab now lists what you actually took and finished, alongside
  the category view. Language-pack decorations (`[100 Rep]`, `[BP]*`) are stripped.

### Changed
- **Quantum jumps now count arrivals, not targets.** *Player Selected Quantum Target*
  is an intention; *Quantum Drive Arrived — Final Destination* is a jump. Across the
  2026 archive selections outrun arrivals by about 1.4× (re-targeting, aborted
  spool-ups), and in a session the player recalled as "two jumps" there were three
  arrivals — the one to a mission beacon had slipped their mind, the log had not.
  Expect the figure to drop by roughly a third; targets set are still shown beside it.
- **4.10 log format.** Read against the first 4.10 LIVE sessions (build 12545750),
  every signal CSR depends on was checked line by line against 4.9:
  - **Inventory requests were renamed** — `<InventoryManagementRequest>` is now
    `<Inventory Mgmt Request Queued>`, with the request text itself unchanged. Reloads
    and inventory transfers keyed on the old tag and would have read as zero for every
    4.10 session; both tags are accepted now.
  - **Reloads no longer arrive as `AmmoRepool` requests** — a session with six
    magazines fired had none. They are read from the weapon's magazine port instead
    (see *Corrected*).
  - **Quantum jumps and missions are unchanged.** The first two 4.10 sessions had
    neither, which read as the events being gone; a session with three jumps and two
    completed contracts showed the whole navigation family and the mission lifecycle
    lines exactly as in 4.9.
  - Unchanged and confirmed working in 4.10: sessions and playtime, ships flown,
    weapons drawn and carried, purchases and aUEC spend, fleet size, loot access
    tokens, the machine profile and launch benchmark, per-session frame statistics,
    disconnect and front-end events (a drop to the main menu was detected in the second
    4.10 session with exactly the 4.9 signature), and the HUD notification stream.

### Corrected
- **"Dropped to the main menu" is now "Back to the main menu", and says what it counts.**
  1.3.0 separated a server drop from a deliberate exit by whether the client had written
  its own quit request in the 20 s before the disconnect. That held for the 2025 logs it
  was built on. In every 2026 build the client writes that line about 7 s *after* the
  disconnect, on entering the front end — for drops and deliberate exits alike. Checked
  across all 274 qualifying events in the archive, and against a session where the
  player knew which was which: a deliberate *Exit to menu* from a server queue looked
  identical to a drop. No network-fault line precedes real drops reliably either (14%
  of them). So the count now openly includes deliberate exits followed by a rejoin, and
  the 1.3.0 figures (473 drops, 19.5% of sessions) should be read the same way. If you
  never use *Exit to menu*, nothing changes; since 4.10 lets you switch shards from the
  menu, some of yours will be you.
- **Reloads from 4.10 onward** are read from the magazine landing on the weapon's
  magazine port, counted only when it arrives alone — a zone change re-attaches every
  worn item in a burst of 20-50 lines, magazines included. Checked against a session
  with six known magazines fired: six, exactly. 4.1-4.9 keep their original method.
  Parser version **14**.

### Fixed
- **A slow log-off counted as a return to the menu.** The rule was "the log kept
  growing for two minutes after the disconnect", and a player who sat in the front end
  for 2½ minutes before quitting passed it. A return now counts only if the client
  then **finished joining a server again**. The live watcher confirms on that join too,
  instead of on the log growing.
- **The "latest build" could never be 4.10.** CIG rebranded the client's FileVersion
  from `4.9.188.x` to `1.0.191.x` in 4.10, and CSR picked the numerically largest
  version as the scope's build — so 4.9.188 would have stayed "latest" for as long as
  the archive existed. The build shown is now the most recent session's.

## [1.3.0] — 2026-07-28

### Live crash monitoring
- **CSR now watches your log while you play** and raises an alert on the dashboard
  within seconds of a crash or a real disconnect. The watcher tails only the bytes
  appended since its last check, at **2 s while a session is being written and 15 s
  when it isn't** — keyed off the log's own timestamp, so no process polling. The page
  checks in every 3 s while you're in-game and 6 s otherwise.
- **Crashes are now detected positively, not inferred.** Star Citizen writes its own
  post-mortem into the log, and that marker appears in **0 of 200** clean sessions —
  so a crash is now something CSR *reads* rather than something it guesses from a
  missing shutdown line. A second, independent trigger watches Star Citizen's own
  crash folder, which also holds a screenshot of the moment it happened.
- **Alerts name the fault in the game's own words.** A GPU crash shows CIG's actual
  advice ("consider updating any overlay/recording software…"); an out-of-memory crash
  shows how much RAM was in use against how much you have.
- **Benign disconnect noise is filtered out.** The 30000-series codes the community
  calls "30k errors" are mostly routine — `30010` alone fires ~5× *per session*
  (1,316 times across 240 logs) and `30016` is simply you quitting. Those never alert.
  Codes that do: `30024` back-end unresponsive, `30000`/`64010` timeouts, `70003`
  authentication, `70006` client integrity, and 8 others, each labelled in plain
  English and marked server-side where they are CIG's fault rather than yours.
- **Repeat-crash detection.** The log carries CIG's own crash signature, so an alert
  can say *"you have hit this exact crash 14 times."* Across the development archive,
  72 crashes collapse into 40 distinct signatures.
- **An alert bell in the top bar**, with a count badge. The pop-up alerts interrupt
  once and get out of the way; the bell keeps every one of them, with its time, for as
  long as the page is open — so an alert that fired while you were in-game is still
  there when you come back to the desktop. Opening it clears the badge, and a real
  crash links straight into the crash history.
- **Live monitoring panel** — which logs are being tailed, their size, whether a
  session is currently writing, when each was last checked, the current poll interval
  and how many events have been raised. The watcher used to run entirely silently,
  with no way to tell it was working.

### Dropped to the main menu
- **The thing players describe as "it just booted me to the menu for no reason" is now
  counted.** It has never appeared in any stat — including CSR's — because Star Citizen
  records it as *the player* asking to disconnect: `cause=30016 reason="Remote
  Disconnect - Player requested disconnect"`, the exact line it writes when you quit on
  purpose, with `isRemote=1` either way. It sits inside the routine chatter every
  session produces, so nothing has ever pulled it out.
- **How CSR tells the two apart** — three signals, checked across 1,288 logs:
  1. `gamerules="SC_Default"` — the persistent universe, not the front end or Arena
     Commander, whose disconnects fire constantly and mean nothing.
  2. **No client-side quit request in the 20 s before it.** When you leave on purpose
     the client logs its own intent first (`RequestQuitLobby`, `DisconnectCmd`,
     `CSystem::Quit`); when the server drops you, nothing precedes it. This alone
     removes 240 deliberate exits that otherwise look identical.
  3. The client loads the front end within 15 s **and keeps logging for 2 more
     minutes** — you rejoined and carried on, which is what makes it a drop rather
     than the end of a session.
- A new **Dropped to the menu** group reports the count, the share of sessions hit, and
  the **rate per 10 hours played** — a raw count would make a heavy month always look
  worse than a light one — plus the most recent ones with timestamps and a by-month
  trend. Quiet months stay on the chart at zero, on purpose: that is how you see when
  it started.
- **The live watcher raises it too.** It can't apply the "did play continue?" test in
  the moment, so a drop is parked and only raised once the log grows again — the player
  back in the game. Quit instead and it is silently discarded.

### Taking a crash further
- **Every crash is now listed, not just the last one** — 20 to a page, newest first,
  each with its time, type, crash signature and how much memory was in use. The
  aggregate above it says *what* keeps breaking; this says *when*. The
  "see crash history" link from an alert finally lands on an actual history.
- **Copy a bug report.** One click puts a formatted report on your clipboard — build,
  local time, exception, CIG's crash digest, memory at the moment it died, how many
  times you have hit that exact signature, and your full rig. That is nearly everything
  an Issue Council report needs; you add what you were doing and submit.
- **No fake bug links.** CSR does *not* claim to have matched your crash to a known
  issue, because nothing public supports it: the SC Wiki has one error-code page
  (`Error:30000`) and none for the other nine codes CSR knows, and the Issue Council is
  searched by symptom, not by exception or crash digest. What CSR does instead:
  - Suggests a **search term only where one is meaningful** — *GPU crash*, *out of
    memory*, *freeze watchdog*, *fatal error*. For `EXCEPTION_ACCESS_VIOLATION` it says
    plainly that the exception is too generic to search: it only means the game touched
    memory it shouldn't have, and the 29 in this archive are 29 different bugs.
  - Links to the Issue Council project itself rather than shipping a `?search=` deep
    link — it is an Apollo app whose search parameter could not be confirmed, and a
    button that silently ignores your search is worse than one that doesn't promise it.

### System & Stability
Built from the startup banner the game writes at every launch, and aimed at the question
new players actually ask — *"is it the game, or is it my PC?"*
- **Your machine** — CPU and core count, GPU with video memory, system memory, display
  mode, renderer, GPU driver, Windows build and DLSS availability, exactly as Star
  Citizen saw them. Available for every patch back to 4.1. **Changes over time** gives a
  dated list of when the machine actually changed, plus a full **GPU driver history**.
- **Renderer detection.** Sessions are identified as **DirectX 11** or **Vulkan**, with
  the split shown on the spec sheet — useful while SC's Vulkan rollout is ongoing. Vulkan
  reports its driver through a different mechanism entirely (and with different version
  numbering), and both are now read.
- **Session outcomes** — how each session ended: a normal exit, a **confirmed crash**,
  **died without a report**, or **back-end unresponsive** (CIG's `30024`). Shown as a
  donut plus a *rough sessions by patch* trend, so a bad patch is visible rather than
  remembered.
- **Launch benchmark** — Star Citizen runs a short CPU and GPU test at every launch. CSR
  tracks that score across your history and charts the average per patch.
- **Configuration check** — a short list of things that are *measurably* wrong:
  - **Star Citizen is not using your fastest graphics card.** CSR compares every adapter
    the client enumerated against the one it actually rendered on. This catches laptops
    running on the integrated chip while a discrete GPU sits idle, and the
    software-renderer fallback — the two highest-impact misconfigurations a new player
    can have, and both invisible from inside the game.
  - **Memory below CIG's published figures** (16 GB minimum / 32 GB recommended), and
    video memory under 8 GB.
  - **Upscaling disabled while the driver reports DLSS as available.**
  - **Whether Star Citizen auto-picked your settings** (`AutoDetect`).
- **Your current graphics settings**, read from the game's own profile
  (`attributes.xml`) and shown with the **same names and tiers as the in-game menu** —
  *Shadow Maps: Ultra*, *Detail Textures: High* — rather than the raw numbers the file
  stores. Each level meter is sized to the options *that* setting has, not a flat five,
  because most stop short: detail textures and texture filtering end at High, screen
  space shadows and shader quality at Very High, ground textures offers only Low and
  High. Verified row by row against the Graphics menu.
- **Settings can be changed from CSR**, marked **BETA**:
  - **Re-run Star Citizen's auto-detect** — hands the choice back to the game, which
    picks every setting from the benchmark it runs on your hardware. That is CIG's own
    calibration, across far more machines than CSR will ever see.
  - **Nudge the overall quality preset** one step, to judge for yourself.

  Only those two values are ever written. Every write backs the original file up first,
  changes only the `value=` of entries that already exist (never adds or removes keys),
  writes via a temp file and atomic replace, **refuses while Star Citizen is running**,
  and can be undone from the page — to either the previous state or the original, both
  dated in the UI. The endpoint accepts only those two keys and only integer values.
- **Shareable rig card.** A copy-to-clipboard summary of your hardware, benchmark score
  and stability rate. CSR has no server and never uploads anything — this exists so
  players can post their own numbers and give newcomers something real to compare
  against.
- **"How rough a patch feels is mostly the patch"** — Session Outcomes contrasts your
  best and worst patch directly. On the development machine that is 4.8 at 1.7% against
  4.7 at 33.6%: a 20x swing with nothing changed at the player's end.
- **Plain-English verdict for new players.** Under 10 rated sessions CSR stops showing
  charts it cannot fill and simply says what happened — including how many of the bad
  sessions were server-side and therefore not the player's hardware.

### Changed
- **System & Stability is two tabs**: **Your Machine** (rig, configuration check, frame
  rate, hardware score) and **Stability** (live monitoring, crashes, drops to the menu,
  session outcomes). One tab had grown to eight groups, and you were scrolling past your
  CPU model to find out what crashed you an hour ago. Within Stability the order follows
  the question: what is being watched now, then what broke, then how often it breaks.
- **A heartbeat in the sidebar.** The Stability entry carries a live dot: green while CSR
  is tailing your logs, amber and faster while Star Citizen is actually writing one. It
  is the watcher's only presence outside its own tab, and is hidden entirely on a saved
  copy of the page, where nothing is running behind it.
- **Live monitoring looks alive.** A **sweeping scanner bar** across the top of the card,
  which speeds up and turns amber the moment Star Citizen starts writing. A dot on its
  own read as decoration rather than activity. The channel read-outs and poll figures are
  legible instead of 9.5px mono. Both animations stop under `prefers-reduced-motion`.
- **Times are the clock you played on, not UTC.** Star Citizen stamps every log line in
  UTC but names its rotated logs in local time, so CSR reads the offset off the pair and
  converts once, at scan. *Your last crash* gains a **time**, and the *when you play*
  heatmap moves to the right hours — it was reading 7 hours early on this machine, so a
  10pm session was plotted at 3pm. Because the offset comes from the log itself, a folder
  imported from a friend in another timezone keeps *their* clock.
  - Sessions archived by an older CSR **whose logs have since been deleted** cannot be
    re-read, so they are shifted using the file time recorded at the time — 180 of 1,499
    here. Without that they would sit 7 hours off inside the same chart.
- **Two settings dropped from the configuration check.** `Particles` and
  `PlanetTerrainVirtualTextures` are in `attributes.xml` but have **no row in the
  Graphics menu**, so CSR could neither confirm their tier names nor point you at a
  slider. Everything now listed has a menu row you can go and look at.
- **The simulated-event test buttons are gone** from the Live monitoring panel. They were
  a way to prove the detector worked before it had ever seen a real crash; the
  `/api/test-event` endpoint they called is still there for anyone who wants it.
- **The top bar is narrower and lines up with the content.** Its controls needed more
  width than the 1180px column the cards sit in, so the bar ran wider than everything
  under it. Controls are down from 932px to **789px** and the bar is capped to the same
  column:
  - The status light is **just the light**. "CSR ON" cost 50px to say what a green
    pulsing dot already says; the full state moved to a hover tooltip (*CSR is running —
    click for options*) and to the button's accessible name. Clicking still opens the
    same menu.
  - The patch dropdown reads **Career / 4.1 … 4.9** instead of *Career (all patches) /
    Patch 4.1*. A `<select>` is as wide as its widest option, and the field is captioned
    PATCH directly above, so the word was being paid for in every row. Headings and the
    scope badge still say *Patch 4.9* in full.
  - Every top-bar button is one 34px square. They were 44px while the bell came out at
    40 and the status light at 34 — three sizes of the same thing.
- Contact address is now **support@archelium.com** (was `csr@archelium.com`) — in the
  About modal, the page footer, the "Report a bug" mail template, and the licence,
  privacy and disclaimer documents.
- Memory sizes are reported at their real capacity. Windows logs memory *minus* what the
  hardware reserves, so a 64 GB machine writes `63122MB` and a 16 GB card `16045MB`; both
  now display as the size on the box.

### Fixed
- **Legacy Combat listed your own handle as a weapon.** The kill lines in patches
  4.1–4.3 sometimes name the *player* in the weapon field — a self-inflicted death —
  and the filter that dropped those had the author's handle written into it as a
  literal string. Correct on exactly one machine, and wrong for everybody else since
  v1.0.0: your own handle appeared in the weapon rankings. CSR now collects handles as
  it scans and filters against those.
- **"Session live" kept showing after you had already quit.** A log timestamp cannot tell
  "being written because you're playing" from "being written because Star Citizen is
  shutting down" — and SC's exit is drawn out, so for ~30 s after quitting, *last written
  4 seconds ago* looked exactly like an active session. CSR now **asks Windows whether
  `StarCitizen.exe` exists**, which settles it instantly.
  - This reads **nothing from the game**. It takes the same process-name snapshot Task
    Manager shows, needs no elevation, and deliberately never calls `OpenProcess` — a
    handle *into* the game process is the thing an anti-cheat has an opinion about, and
    CSR has no reason to want one. ~7 ms, cached for 1.5 s.
  - Live monitoring shows four states instead of two: *Session live — reading as you
    play*, *Star Citizen is open — waiting for it to write*, *Star Citizen is closed —
    watching for the next session*, and plain *Watching your logs* when the process list
    cannot be read (a non-Windows build, or the API refusing). In that last case CSR
    falls back to exactly the old timestamp-only behaviour rather than guessing.
  - The poll rate follows the game, so CSR stops checking every 2 s once you quit.
- **Every channel card showed the same "last seen" time.** Not a glitch — the value was
  *when CSR last looked*, and all channels are stat'ed in one pass, so it was identical
  by construction: one global fact printed three times. Each card now shows **when that
  log was last written**, which is what actually differs (`written 00:10` for today,
  `written 26 Jul 04:13` for older), and the check time appears once in the footer. A
  channel with no log on this PC says so instead of showing a size of zero.
- **"seen now ago."** The relative-time helper returns the word *now* for anything under
  a second, which does not take an "ago" suffix. It reads *checked just now*.
- **The drops-per-month chart was unreadable.** It sat in a half-width column, and
  because the bars render into a viewBox that scales to its container, a ~900px chart
  squeezed into ~600px lost its height too and the bars became slivers. It is now full
  width. The *Most recent* list underneath dropped its third column — every row said
  "back to menu", which is what the whole card is about — and shows **the gap since the
  previous drop** instead, because these arrive in clusters.
- **The crash list shrank the card on its last page.** 68 crashes over 4 pages means the
  last holds 8, and the card collapsed under the cursor when you reached it. Short pages
  are padded with empty rows of matching height — verified identical on all four pages.
- **Button rows rendered as a stack of full-width bars.** `.foot-link` carried
  `width:100%` from the sidebar footer it was written for, and an `<a>` styled with it
  came out as a bare underlined link beside a boxed `<button>`. Buttons in a row now size
  to their own label and sit on one line.
- **The multi-account prompt never appeared.** Two separate faults: it switched itself on
  1.2 s after page load, which on a first run is *while the scan terminal covers the
  screen* — it turned on underneath it, invisible — and it only ever ran once per load,
  so it never got a second chance. On top of that, a global handler hid it on **any**
  click, so the first click anywhere buried it until the next reload. It now waits for
  the terminal to close and stays until you answer it.
- **Jumping to a section left the page scrolled where it was.** Every in-page jump used
  smooth scrolling, which is a no-op under reduced-motion settings and in some embedded
  browsers — so it silently did nothing. All jumps are now instant.
- **"See crash history" on a crash alert did nothing**, because it navigated to the tab
  you were already on. It now scrolls to the Crashes group itself. Simulated events no
  longer offer the link at all — they are never written to a log, so they cannot appear
  in the history, and following it would have shown your last *real* crash instead.
- **CSR went blank while a hotfix was being applied.** CIG's own procedure for taking a
  hotfix is to rename `LIVE` to `HOTFIX`, patch through the launcher, then rename it
  back — so a folder saved as `…\StarCitizen\LIVE` genuinely does not exist for the
  length of that window. CSR looked at the saved path, found nothing, and stopped there:
  **no channels at all**, not even PTU, which never moved. It now recognises that the
  parent is your StarCitizen folder and reads the channels from there. Hotfix sessions
  were already folded into LIVE, so nothing splits your career.
- **The Import logs card had a yellow icon** while every other card's was white. The
  three *Backup & transfer* headings used text characters, and `📁` is an emoji — Windows
  draws it from a colour font, so it ignores the CSS colour entirely. All three now use
  the same drawn SVG icons as the rest of the interface.
- **"Choose log folder…" appeared to do nothing.** The Windows folder dialog *was*
  opening — behind the browser window, where you would never see it, while the button sat
  on *Waiting for folder…* looking hung. Three separate ways of forcing it to the front
  were tried and none of them worked: the click happens in the **browser**, so the browser
  is what Windows regards as having earned the right to raise a window — not the CSR
  process reacting to it a moment later.
  - Rather than escalate to something more invasive, CSR now **tells you** the dialog may
    be behind this window the moment it opens one, and offers **"or paste the folder
    path"** in the same breath. That route doesn't involve window focus at all, so it
    works everywhere. Both go through identical import code.
  - The failed approaches are written up in the source so the next attempt starts from
    where this one stopped.

### Corrected
- **Star Citizen *does* log frame rate — the previous release said it didn't.** On level
  unload the client writes average FPS, average frame time, and a nine-bucket frame-time
  histogram; it is present in **165 of 200** clean logs, not just crashed ones. v1.2.0's
  documentation and UI stated flatly that no build had ever logged this. That was wrong,
  and it was the stated reason CSR would not evaluate graphics settings. A new
  **Performance** section reports it (883 sessions on the development machine: 68.2 FPS
  average, 15.4 ms, 0.28% of frames over 50 ms). The settings guidance is still delegated
  to auto-detect, but for a narrower reason: a whole-session average is too coarse to
  judge one change against another, not that the data is absent.
- **The per-setting quality scales are knowable after all.** Earlier development notes in
  this release said they could not be inferred. They can: the stored number is a position
  on one global scale (1 Low, 2 Medium, 3 High, 4 Very High, 5 Ultra) that most settings
  only expose part of — ground textures offers Low and High and stores High as **3**, not
  2, which is what proves it. CSR still writes only the master preset, but now for the
  real reason: setting one slider by hand means deciding what all the others become.
- **"No clean exit" was too blunt** and has been split into **confirmed crashes** (the
  game reported them) and **died without a report** (task-kill, power loss, or a driver
  reset that took the game down before it could write anything). On the development
  archive that is 68 and 41 respectively, previously lumped as 109.

### Notes on honesty
- **Kills are still not in the log — checked against a session with known kills.**
  Three NPC ships and around eight NPCs on foot produced no kill, death or destruction
  event of any kind in 4.10. The mission objective lines that do exist (*Hostiles
  Remaining*, *Waves Defeated*, *Defeat Hostile Ships*) are re-pushed on every change,
  but they tick on spawns and new waves as well as kills, and the number itself is never
  written — so they are not used as a kill count. Grenade throws and medpen use are not
  logged either; only equipping them is.
These were deliberate design choices, not omissions:
- **Frame rate is a whole-session average**, written once per level rather than sampled
  continuously — a session that ran at 90 FPS in space and 30 in a city averages out in
  between. It is reported as such, and never as a live counter.
- **CSR still won't tell you your "optimal" settings.** It can change them for you, but
  it does not claim to know the right answer. A rule-of-thumb recommender (VRAM + RAM +
  resolution to preset) was written and then **discarded after testing**: against the one
  piece of ground truth available — Star Citizen's own auto-detect had chosen preset 5
  for the development machine — the heuristic said 3, and it also put a 4090 at 4K on 3.
  A rule that contradicts CIG's tuning in the only case that can be checked, with no
  frame-rate data to settle the disagreement, is not worth shipping.
- **Only two values are ever written**: the master preset and the auto-detect flag. The
  ~20 individual quality sliders are read for display but never modified — each has its
  own ceiling (this machine sits at 3, 4 and 5 simultaneously under auto-detect), so
  changing one by hand means deciding what the rest should become.
- **No fake bug links.** CSR does not claim to have matched your crash to a known issue,
  because nothing public supports it: the SC Wiki has one error-code page (`Error:30000`)
  and none for the other nine codes CSR knows, and the Issue Council is searched by
  symptom, not by exception or crash digest. A search term is suggested only where one is
  meaningful; `EXCEPTION_ACCESS_VIOLATION` gets none, because it only means the game
  touched memory it shouldn't have and no two are the same bug.
- **Every write is reversible.** The original file is copied to `.csr-backup` before the
  first change, and "undo" restores it byte-for-byte (verified by hash).
- **The launch benchmark is presented as a cross-machine score, not a trend.** Measured
  across 1,283 launches it cannot resolve driver changes (+/-1-2%) or renderer changes
  (the sign flips between patches) against a per-launch spread of ~250 points. The
  per-patch chart is labelled a consistency check, because the measurement cannot support
  the conclusion a downward slope would invite.
- **Rates are suppressed below 10 rated sessions.** One crash in three launches is not
  "33% unstable", so thin scopes show a raw count instead of a percentage, and patches
  with too few sessions are dropped from the trend chart — with the number dropped stated
  on the chart rather than silently shortening it.
- **The launch benchmark is noisy** (the same hardware scores 409-655 across launches),
  so only multi-launch averages are presented, and the spread is always shown next to the
  mean.
- **Back-end outages are labelled as CIG's, not yours.** A bad month of `30024` errors is
  a server-side problem and the UI says so, so nobody concludes they need new hardware.
- **A session still in progress is never counted as a crash.** The live `Game.log` has no
  ending yet; it is excluded rather than scored.

### Upgrading
Replace `CSR.exe` in place, keep the `CSR-data` folder beside it. The first run re-reads
every log once (a minute or so) because the parser now extracts hardware, timing and
session-outcome data it previously ignored; after that, startup and refresh are back to
about a second.

Sessions already in your archive whose original logs Star Citizen has since deleted
**cannot** gain the new fields — there is nothing left to re-read. Those are counted as
*unrated* and shown as such, rather than being quietly assumed to have ended well.

## [1.2.0] — 2026-07-27

### Upgrading
Replace `CSR.exe` in place and start it — settings, cached art and your career
archive live in the `CSR-data` folder beside it and are picked up automatically.
**Don't delete that folder** (from v1.1.0 it holds sessions Star Citizen has since
deleted from your log folder); export a backup first if you want to be safe.

The first run re-reads **every** log on purpose: this release fixes several parsing
bugs, so nothing older is trusted. That happens automatically and only once —
afterwards CSR starts in about a second, because it reuses any log file that hasn't
changed. Coming from **v1.0.0**, which kept no archive, your history is rebuilt from
the logs you still have — and if your saved folder was `…\StarCitizen\LIVE`, CSR now
finds `PTU` / `TECH-PREVIEW` beside it without you re-picking anything.

Expect some numbers to change: patch 4.1 gains reloads and item transfers it never
recorded, and several stats that wrongly showed `0` now correctly show `N/A`.

### Added
- **New FPS loadout metrics.** Weapon cards and the Combat tab now report
  **reloads** (magazine top-ups, from the game's ammo-repool events) and
  **carried** (times a weapon was stowed on your back or holstered), alongside a
  renamed **drawn** count. These come from *client-side* inventory events, so
  unlike kills/K-D they cover your **entire career, every patch**.
- **Looting & inventory.** A new Combat sub-section reports **containers looted**
  (crates and lockers, broken down small / medium / large), **items transferred**
  between inventories, and **corpse loots** — gear stripped off NPC bodies, tagged
  *(approx.)* because it is inferred by subtracting your own worn gear from the
  inventories you opened.
- **Original SC-HUD icon set.** 45 custom single-stroke SVG icons now replace
  every emoji in the dashboard — hero stat tiles, section titles, callouts, the
  export/import/backup/refresh/theme buttons and the nav.
- **Startup and refresh are near-instant.** CSR used to re-read all your logs every
  single launch. It now reuses any file that hasn't changed since it was last parsed,
  so starting the app takes about a second instead of a minute or two. Refresh offers
  **Quick refresh** (same behaviour) and **Full re-scan** for when you want everything
  re-read from scratch. Sessions record which parser version produced them, so a CSR
  update still re-parses your whole history automatically — exactly once. Also
  available as `--quick` on the command line.
- **Patch stepper.** ‹ › buttons beside the Patch dropdown (and the ← / → arrow
  keys) step through patches without opening the list.
- **Import a copied log folder.** *Backup & transfer* now has an **Import logs**
  option: point CSR at a `Game.log` folder copied from another PC and it reads it
  straight off disk. No need to install CSR on the other machine just to press
  Export, and no browser upload — log folders run to hundreds of megabytes. Each
  log still declares its own channel, so copied logs land in the right career.
  Sessions merge and de-duplicate, so importing the same folder twice adds nothing.
- **Grouped sub-sections.** Tabs that cover more than one subject now split into
  clearly numbered groups with their own icon, title and divider, instead of
  relying on a small caption: Combat (ship / on-foot / looting), Legacy Combat
  (ship / on-foot / rivals), Flight & Travel, Economy (spending / cargo) and
  Orgs & Profile.
- **Travel merged into Flight & Travel.** Travel only ever had two stats — fuel
  burn, distance and per-POI visits genuinely aren't in the client log — so it is
  now the second group of the Flight tab, with two new derived figures:
  **jumps per session** and **jumps per hour**. Old links to Travel still resolve.
- **Pick your main account.** CSR guesses your main by session count, which is
  wrong for anyone whose alt has more hours (a reinstall, an org alt, a shared PC).
  A **★** button beside the account picker pins the real one; the choice is stored
  per channel and CSR opens there by default. If you have more than one account,
  a one-time prompt on first run points this out — it never appears for
  single-account users, and never again once you've answered it.
- **CSR logo is now a home button** — returns to Overview and resets channel,
  account and patch to their defaults.
- **CSR status light.** A pulsing indicator at the right of the top bar shows whether
  the app behind the page is running (green), scanning (amber) or gone (grey) — a
  saved `CSR.html` looks identical to a live one, so Refresh and Import used to fail
  with no explanation. Clicking it offers **Shut down** and **Restart**; a restart
  reuses the tab you're in rather than opening a second one. It cannot *start* CSR —
  a web page has no way to launch a program on your PC — so when it's offline the
  menu says what to run instead.
- **The console window hides itself a second after launch.** Everything is driven
  from the browser now, and the page's own flight-recorder terminal already reports
  the scan, so leaving a second window narrating the same thing is just clutter.
  Bring it back any time with **Show console** in the status menu, or start with
  `--console` to keep it. If the console is hidden and no dashboard has checked in
  for 15 minutes, CSR reveals itself and exits rather than lingering invisibly with
  no way to reach it.
- **The console is now a fixed frame, not an endless scroll.** A title box with the
  address and channels stays put, log lines scroll inside their own bordered pane,
  and the progress bar is pinned to the bottom — so the URL and status no longer
  vanish up the window within seconds. Redirected or piped output (scripts, CI) still
  gets plain lines.
- **The loading terminal can no longer trap you.** Refresh first checks the CSR
  app is actually running and explains plainly if it isn't; if the app dies
  mid-scan the terminal shows a FAULT state with a **CLOSE** button and **ESC** to
  return to your dashboard.
- **Slower, funnier scan terminal.** The console stream now crawls about **4.5×
  slower** (a line every ~400–630 ms instead of every 112 ms) so lines can actually
  be read, red warnings pause on screen for 2.3–3.6 s so the joke lands, **no line
  repeats within 30 seconds** (the picker skips a line rather than show it twice), and
  the pool grew from 31 to 81 — including a lot more
  Star Citizen in-jokes. The numbers in those jokes are bounded to plausible
  ranges: real-money (pledge/warbond) amounts show as **$2,000–$60,000** rather
  than fantasy millions, hull integrity after hitting an invisible asteroid is
  **1–4%**, and being stranded puts the nearest station **18–34 Gm** away.
  In-game aUEC figures keep their absurd millions, as intended.

### Changed
- **Overview snapshot re-laid out.** Eight equal tiles wrapped into a lopsided
  6 + 2; it is now four headline tiles above a strip of compact supporting stats.
- **Icons enlarged** throughout the dashboard for legibility.
- **The scan terminal now reads like a real console.** The log feed sits in its own
  bordered sub-window with a labelled frame and a live line counter, so the CSR
  header, telemetry and progress bars stay put while only the text scrolls inside it.
- **The terminal appears when you asked for it, and stays out of the way when you
  didn't.** Making the backend 20× faster meant a quick refresh flashed the terminal
  past showing two lines, so anything you deliberately trigger now holds for at least
  three seconds; longer jobs are unaffected. Startup skips the terminal entirely when
  there is nothing to re-read, instead of flashing it for half a second.
- **Anything CSR downloads is now fetched once and kept.** Ship and weapon art,
  manufacturer logos, your RSI dossier and your org list were re-scraped on every
  rebuild — about 35 network requests — which was the real reason a refresh took
  ~27 seconds even when nothing had changed. None of it moves often, so it is cached
  indefinitely and only refreshed on its own after 30 days. A new **Online data**
  panel in *Backup & transfer* shows when it was last updated and lets you refresh it
  on demand — for when you've joined an org, changed your avatar, or artwork failed to
  load. That also retries images whose earlier download failed; a failure used to be
  cached forever. A lookup that fails now falls back to the cached copy rather than
  blanking your dossier.
- **Cargo & commodities is always shown**, reading `0 — no bulk cargo bought in
  this scope` when empty. It used to disappear entirely, which made the page change
  shape between patches and looked like missing data.

### Fixed
- **Reloads and item transfers were missing from patch 4.1.** Star Citizen changed
  the wording of its inventory log lines between builds — 4.1 writes
  `Request[N] Type[X] Player[…]` where later builds write
  `Queued Request[N] … for 'handle'`. CSR only matched the newer form, so 4.1
  reported **0 reloads and 0 transfers**. It now matches both, recovering 192
  reloads and 3,551 transfers in 4.1 alone.
- **Armour, weapon attachments and props were listed as "tools".** The classifier
  treated anything it didn't recognise as a gun as a tool, so armour pieces, optics,
  laser pointers, mounts, mobiGlas and even books and mugs appeared under
  *Tools & utility*. Held items are now classified three ways (gun / tool / ignore).
  Guns whose class carries a factory attachment suffix (e.g. the Volt Energy SMG)
  are still correctly identified as guns.
- **Gun cards hid the reload figure when it was zero**, which read as if the stat
  were missing. Cards now always show a RELOADS chip — a real count, or **N/A**
  when that patch's game build never logged reloads at all.
- **A channel's career could exceed the sum of its patches.** Tech-Preview *feature*
  branches (`Branch: scp-crafting`, `scp-inventory`) carry no version anywhere, so
  those sessions counted toward the career but landed in no patch bucket — Tech
  Preview showed 22 career sessions against a single 6-session patch. CSR now falls
  back to the client's own FileVersion, and keeps a labelled bucket for anything
  still unversioned. All channels now reconcile exactly.
- **Quantum jumps showed 0 for patches 4.1–4.3.** Star Citizen only began writing a
  player-attributable jump event in 4.4. Older builds log a travel-envelope error
  instead, but it fires for *every* ship in the area — including other players' —
  so it is deliberately not counted. Those patches now read **N/A**, not a false 0.
- **Fleet size showed nothing for patches 4.1–4.7.** The ASOP vehicle count only
  appears in the log from 4.8. Older builds report an "entitlements" figure that
  counts pledge items rather than ships (42, 68, then 209, 227 against a real fleet
  of ~60), so it is not used. Those patches now read **N/A**.
- **CSR re-read every log on every launch.** Startup now reuses log files that
  haven't changed, so relaunching takes about a second instead of a minute or two.
  A CSR update still re-parses everything automatically, exactly once.
- **Tech-Preview builds were listed in the wrong order and without versions.** They
  were sorted after the numbered patches, which put 4.10 *before* previews played five
  months earlier. Patches are now ordered by when you actually played them, and each
  preview shows the build it ran (`1.0.172.14271`) — the only version a feature branch
  has — on the chart, in its tooltip and in the dropdown.
- **The first-run "pick your main account" prompt was killed by any stray click.**
  Dismissing it by clicking elsewhere marked it permanently answered, so it usually
  disappeared within a second of the dashboard loading and never came back. Clicking
  away now merely tucks it aside; only pressing **★**, *Set as main* or *Not now*
  settles it for good.
- **Importing logs opened the loading terminal before you had picked a folder**, so it
  animated over an unanswered dialog and looked like a hang. Picking now happens first,
  and the terminal reports the real phases (scanning → parsing → merging).
- **Importing logs demanded a Star Citizen folder layout.** Any folder containing
  `.log` files at any depth is now accepted — copied folders rarely keep the original
  `LIVE\logbackups` structure. Channel attribution is unaffected: every log names its
  own channel.
- **Tech-Preview feature branches were all labelled "Patch 1.0"**, implying a 1.0
  release that hasn't happened (those builds report `FileVersion 1.0.x`). They are now
  named after the branch they preview — *Crafting preview*, *Inventory preview* and so
  on — which also separates builds that were previously lumped together.
- **The import file picker hid your files.** It filtered to JSON only, which Windows
  labels "Custom Files" — so a folder of `.log` files looked empty unless you switched
  the dialog to *All Files*. Backups now use a plain `.json` filter, and raw logs have
  their own folder-picking route instead of being forced through a file dialog.
- **Tool list included attachments, canisters and refills** — OreBit Mining
  Attachment, Cambio-Lite SRT Canister, ParaMed Refill, mining gadgets and similar.
  Only standalone tools are ranked now.
- **aUEC amounts in the scan terminal were malformed**, mixing hex letters into
  figures and grouping digits wrongly (`1954,938`). They are now real integers with
  correct thousands separators.
- **Two joke lines contradicted themselves** — a Daymar rally could report more
  survivors than racers, and locations were deprecated in patches like `3.87` that
  never existed (SC 3.x ended at 3.24). Both are now bounded.
- **The "press Ctrl+C" hint scrolled off screen.** It was printed before scanning
  started, so the progress output buried it and there was no visible way to quit. It
  is now reprinted once CSR is ready.

## [1.1.0] — 2026-07-26

### Added
- **Backup & multi-PC (data portability).** CSR now keeps a running, de-duplicated
  **archive** of every session it has scanned, so your career survives even if
  Star Citizen deletes old logs. A new **⛃ Backup & transfer** panel lets you
  **Export** your whole career as one file, or **Import** a backup from another PC —
  sessions merge and de-duplicate by fingerprint, so nothing is double-counted.
- **Animated loading terminal.** Onboarding, Refresh and Import now play a
  full-screen Star Citizen "flight-recorder" terminal while CSR works — block-art
  banner, HUD sweep + scanlines, a live scan meter, and blinking status lights
  (PWR / UPLINK / REGISTRY / DECRYPT / PARSE / SYNC) — then dissolves into your
  dashboard.
- **Multi-channel careers.** CSR now reads every test channel you play —
  **PTU, Tech Preview (TP), and EPTU** — and keeps a separate career dashboard
  for each, alongside **LIVE**. A new **Channel** dropdown in the top bar switches
  between them (hidden when you only have one). LIVE is the default. Hotfix (a
  live-service emergency-patch branch) counts toward your LIVE career.
- **Pick-your-StarCitizen-folder onboarding.** Instead of pointing CSR at your
  `LIVE` folder, you now select your **StarCitizen** folder (the one that
  contains `LIVE`, `PTU`, `TECH-PREVIEW`, …) and CSR finds every channel for you.
  Selecting a single `LIVE` folder still works, and CSR discovers its siblings.
- **In-universe "flight-recorder" terminal.** While CSR scans your logs, the
  console now looks the part — a Star Citizen shipboard readout with a block-art
  CSR banner, HUD cyan/amber colours, a live progress bar, and in-universe status
  lines ("ship registry synced", "decrypting flight telemetry", "service record
  compiled"). Degrades to clean plain text when output isn't a real terminal.
- **"Limited data" notice.** Some game builds (seen on certain 4.10 PTU builds)
  log far less than usual — playtime is recorded but weapons/kills/ships/missions
  aren't. CSR now detects those sessions and shows a clear banner on the affected
  channel/patch so an empty-looking session is self-explanatory rather than
  looking like a bug.

### Changed
- **Consistent CSR naming.** The generated page is now `CSR.html` (was
  `sc_stats.html`) and console messages carry a `[CSR]` tag.
- **Account dropdown always shown** (even with a single account, for consistency
  across channels) instead of hiding when there was only one.
- **Channel is now read from each log's own `Executable:` path**, not from the
  folder the log sits in. This is the ground truth for where a session actually
  ran, so attribution is correct even when logs get copied between channel
  folders (the common "copy the install to seed PTU" trick).
- Footer log-count reflects the active channel when more than one exists.

### Fixed
- **Duplicate sessions are deduplicated.** Copying your game folder between
  channels used to risk the same session being counted more than once. Each
  session now carries a fingerprint (start + end timestamp + line count) and
  byte-identical copies collapse to one — no matter how many folders they appear
  in. (On the reference install this removed 2,372 duplicate log copies.)
- Sessions that ran on PTU / TP / Hotfix but whose logs were copied into the LIVE
  folder are no longer mis-counted as LIVE.
- **Account detection on reduced-logging builds.** When a build omits the normal
  login line, CSR now recovers your handle from the local player's own inventory
  records, so those sessions still attribute to your account instead of showing
  as unknown.
- **Ship sub-parts and NPC/AI craft no longer count as ships you've flown.**
  Things like a Drake command module or a Vanduul AI ship used to slip into the
  "ships flown" list (with no thumbnail); they're now filtered out.
- **Better names for brand-new weapons.** Recognises the Hedeby Gunworks
  **Arlington** rifle (4.10), and any still-unknown weapon now shows its
  manufacturer (e.g. "Hedeby Gunworks Ballistic Rifle") instead of a bare,
  plausible-but-wrong generic name. Note: art for items too new to appear in the
  public game-data sources will still be a placeholder until they're published.

### Notes
- **Existing users don't need to re-onboard.** A saved `LIVE` path automatically
  picks up your PTU / TP / Hotfix channels on the next data refresh.

## [1.0.0] — 2026-07-25

Initial public release.

### Added
- Self-contained, offline HTML career dashboard generated from your Star Citizen
  `Game.log` history — Overview, Flight, Combat (Ship + FPS), Missions, Travel,
  Economy, Activity, and Orgs & Profile.
- Per-account and per-patch filtering; light / dark theme toggle.
- Local-app mode (`--serve`): first-run onboarding with a native folder picker,
  and an in-page **Refresh** button to re-scan your logs.
- Ship and weapon artwork fetched from public sources and cached locally so it is
  only downloaded once.
- Packaged as a single portable **CSR.exe** (no install, no admin, no Python
  needed); source is open for anyone to verify or rebuild.
- Runs entirely on your PC — nothing about your account leaves your machine
  except fetching public game artwork and your public RSI profile. Fan-made,
  not affiliated with Cloud Imperium Games or Roberts Space Industries.

[1.2.0]: https://github.com/
[1.1.0]: https://github.com/
[1.0.0]: https://github.com/
