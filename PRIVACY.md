# CSR — Privacy

**Short version: CSR runs entirely on your computer and collects nothing.** One exception, only if you
turn it on: a squad shares your position and status with its members, encrypted.

CSR (Citizen Service Record) is a local desktop tool. It reads your own Star
Citizen log files and shows you statistics from them. It is not a web service and
has no account, login, server, database, analytics, or telemetry.

## What CSR reads
- Your local **Star Citizen client logs** (`Game.log` and the `logbackups` folder)
  from the `StarCitizen\LIVE` folder you select.
- The folder path you choose is saved locally in `csr_config.json` so you don't
  have to pick it again.
- The game's **telemetry stream** on your own PC (`127.0.0.1:2942`), while you play.
  Recording it needs Game Telemetry on, in the game's options or in your channel's
  `user.cfg`. CSR changes `user.cfg` only when you click **Enable**, and keeps a
  `.csr-bak` copy of the file first. CSR reads the game's telemetry passphrase from your
  game profile (`attributes.xml`) and sends it only to the game on `127.0.0.1`.
- **Kestrel K-7 keys** go from the page to CSR, and CSR passes them to the game on
  `127.0.0.1`. Only the deck's own keys are accepted. With Tablet & phone access on,
  anyone on your network with the private link can press them.
- **Your power, decoy and noise keys,** with Power, Decoys and Display Info From Kestrel on, the default. Turn it off in Settings > Kestrel. CSR reads their bindings from the game's
  profile and presses them on this PC, only while the game is in front.
- **The display info key,** only when you tap Turn On or Off for it on Kestrel, and only while the game is in front. CSR opens the game's console,
  types `r_displayinfo 1`, `4` or `0`, presses Enter and closes the console. It then reads the game's answer in `Game.log`.
- **The game's window on your screen,** with "Read server name, player count, position and video memory" on, the default, and only
  while the game is in front. The whole window from the menu until you join, then its top right
  corner every 2 seconds. Pictures stay in memory and are never saved or sent. Turn it off in Settings > Kestrel. Only the server names
  are kept, with the day each was first and last read and how often, in `csr_shard_names.json`. How far a planet has turned is worked out from your position and kept
  in `csr_planet_turns.json`, not the position itself.
- **Your rep in mobiGlas,** only after you press **Read Rep From mobiGlas** on the Reputation page, until you press Done or Cancel, and
  only while the game is in front. It ends at most 3 minutes after the page is closed. CSR takes a picture of the game's window about
  twice a second and reads faction, rank and progress with Windows' own text recognition on your PC.
  Pictures stay in memory and are never saved or sent. The rep you save is kept in `csr_config.json`.
- **Where you died, the spots you save and where you left your ship.** From your logs, and from your position when CSR has it. Kept in
  `csr_archive.json` and `csr_spots.json`, also after the game deletes a log.
- **Your clipboard,** only with "Position From /showlocation" on, or after you press SAVE SPOT in Kestrel, until the spot is saved or 90 seconds are over. CSR reads it when something is copied while the game is
  in front, and only uses the line `/showlocation` puts there. Other text is dropped at once.
  PASTE FROM PC on Kestrel's SQUAD tab reads it once, see Squad.
- **What your contracts paid.** From your balance in the telemetry and the contract ends in your logs. The amounts are kept in
  `telemetry\index.json`, the times in `csr_archive.json`. Nothing is sent.
- **Time since your last keyboard or mouse input,** only for anti-AFK. Windows gives CSR the seconds, not
  what you typed. It isn't kept.
- **Warning sounds** come with CSR. PULL UP and SINK RATE are made on your PC with Windows'
  own voice. All are kept in `CSR-data\sounds`. Nothing is sent out for them.

## What CSR sends over the internet
Only to fetch **public game data and artwork** so names and images look right.
While it is **building the dashboard**, CSR contacts:
- **robertsspaceindustries.com** — the RSI Ship Matrix (ship names) and your
  **public** RSI Citizen profile & organizations page (the same info anyone can
  see by visiting your public profile).
- **api.star-citizen.wiki** / **starcitizen.tools** — item, mission and blueprint data.
- **api.github.com** — the list of CSR releases, when CSR starts and once an hour while it runs, to show
  when a new version or beta is out. GitHub sees your IP address and the name "CSR-update-check".
  Nothing about you is sent. **Update Now** under **Settings > Online Data** asks for it too, also with updates off.
- **github.com** / **release-assets.githubusercontent.com** — the new `CSR.exe`, when you click
  **Update** or have updates on **Automatic**. GitHub counts downloads. **Settings >
  Updates > Off** stops the check and the downloads.
- **github.com** / **release-assets.githubusercontent.com** — a file with newer shop prices, when there is one. CSR loads it by
  itself unless updates are **Off**, and with **Update Now** under **Settings > Online Data**. GitHub sees your IP address.
  Nothing about you is sent.
- **github.com** / **release-assets.githubusercontent.com** — 3D models and pictures, the first time Kestrel or a page needs
  one. GitHub sees your IP address and which part of a file is loaded, for example a ship model. **Settings > Downloads >
  Download When Needed** turns that off. A **Download** button there still loads what you choose. What's already on your PC keeps working.

While you **view the dashboard**, its pictures come from CSR on your PC. Offline, the page
shows silhouettes for the ones not downloaded yet.

Apart from Squad below, CSR sends **no personal data, no telemetry, and no usage information** to anyone.
Game telemetry recordings stay on your PC.
Your logs, your handle, and your stats never leave your machine without it. The generated
`CSR.html` is a normal file on your disk — share it only if you choose to.

## What CSR stores
Locally only, in `%LOCALAPPDATA%\CSR` (or next to the program in the Portable
edition): the generated `CSR.html`, cached game-data files, `csr_config.json` (your settings and the ship holds you confirmed), and
`csr_prefs.json` (your pinned blueprints, the ones you marked as owned, the materials you ticked off, your marks in the trade log and your main accounts), `csr_spots.json` (your saved spots, exact places of deaths and the ship you left), `slate_last_session.json` (your last session on a server for Kestrel), `slate_last_ship.json` (the
last ship Kestrel saw), `csr_refinery.json` (your refinery orders: station and time, typed in on Kestrel or from the game's log), `slate_body_temps.json` (how cold and hot it got on each planet), and `csr.log` (what CSR
did on its last two runs) and `update.log` (the last update). Delete that folder to remove everything. If you turn on
**Start with Windows**, CSR adds a `CSR` entry under
`HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`. Turning it off
removes it.

Downloaded 3D models and pictures are kept in a `models` folder there, up to about 2.9 GB. **Settings > Downloads** shows them, removes them
and sets a size limit. CSR notes there when a file was last used, to the day.

Updates are kept in an `update` folder there while they run, and a copy of your archive, settings and pins
from before the last update in `before-update`. The version before stays beside `CSR.exe` as `CSR-previous.exe`.

Telemetry recordings go to a `telemetry` folder there, one compressed file per session. Its `index.json` keeps a summary of
each, with the servers you were on and how they ran, also after a recording is deleted. The
**Space limit** and **Keep recordings** settings delete old ones. **Delete all
recordings** removes them.

## Support file
**Settings > About > Save Support File** makes a zip on your PC for a bug report. CSR sends it nowhere, you send it yourself.
You see every part before saving and can leave parts out.

- **In it:** CSR, Windows and game version, screen size, graphics card, browser, free disk space, CSR's settings, the state of the
  telemetry, `csr.log` of the last two runs, the last 50 Kestrel keys with the game's answer, the last 50 errors of CSR's pages, and
  what you type under **What Happened?**.
- **Taken out:** your accounts, other players in CSR's log, your Windows user and PC name, IP addresses, private links, squad codes, keys and the
  game's passphrase.
- **Never in it:** your wallet, your position, your archive, recordings and `Game.log`.

Kestrel keys and page errors for this file are kept in memory only, until CSR closes. A tablet tells CSR about errors of its page.

## Squad
Off until you start or join a squad. Before that nothing is sent and no server is contacted. In a squad, CSR sends data to the other members
once a second, through an uplink, the relay server of your group. CSR has none of its own. The uplink comes from **Settings > Kestrel** or out of an
invite, and CSR asks you before it uses or replaces one from an invite. You choose how much is sent:

- **Position Only:** your name in the game, position on a planet, on a moon or in space, the name of the place you are at, where you look,
  and a mark for the game server you are on. Place names come from CSR's own star map, such as "microTech, New Babbage".
- **Full Status:** also whether you are up, down or dead, health, oxygen, heart rate, injuries, your guns, spare magazines, pens and
  throwables, and whether you are on foot, in EVA or seated, with ship, its direction and role.

Markers and orders you put on the map, and your answers to them, go to the squad with either choice. Nothing else is sent.

- It is encrypted on your PC. Only members with the squad code can read it. The relay can't.
- The relay sees your IP address, when your squad is active and how many are in it. It writes nothing of that to disk and forgets the
  encrypted messages after 15 seconds. It belongs to whoever gave you the link. A service in front of it, such as Cloudflare, sees the same.
- **PASTE FROM PC** on Kestrel reads your clipboard once, at that tap, and uses only an invite or a squad code in it. **COPY TO PC** puts your
  invite there: the squad code and the uplink with its key. Whoever has it can join the squad, and use the uplink until its owner changes the key.
- Other members see your last position and status for up to 10 minutes after you lose the connection.
- It ends when you press LEAVE, leave the party, close CSR, or when the game was closed for 5 minutes, and after 12 hours at the latest.
- The uplink is kept in `csr_config.json`. CSR never saves the squad code or what other members send.

## Tablet & phone access
Off by default. When you turn it on, CSR listens on your local network on one port
between 7890 and 7899 and serves the Kestrel K-7 slate only. Every request needs the
private key in the link or QR code. **New link** replaces the key and old links stop
working. Nothing is reachable from outside your network unless you forward that port
on your router.

## A note on your public RSI profile
CSR shows the same public profile and organization data that **anyone** can see on
your RSI page — including affiliate orgs. If you don't want that visible, set those
to private on the RSI website; CSR only reflects what RSI already makes public.

## Contact
Questions: **support@archelium.com**

_Last updated: 2026-12-30 · CSR v2.0.0-beta.55_
