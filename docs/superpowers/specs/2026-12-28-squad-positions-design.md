# Squad Positions, Design

Goal, in the user's words: "use everyone's location for fps missions. So we know where our party members are on map."
Test version December 31, 2026, freeze January 2.

## Concept

**Shared:** name, planet or moon, position to 0.1 m, how old it is, up, down or dead, and a mark that says whether two members
are on the same game server.
**Never shared:** account, money, contracts, ship, gear, logs, the server's name, anything about the PC. `sc_squad.pack()` is the only
place that builds a message, a test holds the list of fields.

**Forming a squad:** one member presses NEW SQUAD and reads out a code like `7K3QF-9XW2M`. The others enter it. New code every time.
**Off by default.** While it is on, SQUAD with the number of members is in Kestrel's top bar.
**It ends** with LEAVE, when you leave the party in game, when the game closes, when CSR closes, and after 12 hours at the latest.
The code is only in memory. A squad does not come back by itself after a restart.

**On the map:** a number per member, the same in the list and on every map.

| State | When | Marker |
|---|---|---|
| Live | up to 8 s old | white |
| Other floor | live, another floor | white outline, ▲1 or ▼1 |
| Down | game says downed | red, larger, bar across the map |
| Last known | over 8 s | amber, dashed, with its age |
| No signal | nothing for 60 s | gray, dashed, with its age, off the list after 10 min |
| No data | in the party, not in the squad | list only |
| Other server | another game server | list only |

## How It Works

- `relay/csr_relay.py` on a small Linux VM behind Caddy with a certificate, one open port. Standard library only, nothing on disk,
  positions gone after 15 s. It gets a squad id and sealed messages of one fixed size.
- `sc_squad.py` on every PC. The code goes through scrypt, out of that come the squad's id and the key. Messages are sealed with
  AES-256-GCM from Windows' `bcrypt.dll`. Changed, swapped and repeated messages are dropped.
- One request a second sends your position and brings everyone else's.
- The relay's address and key are one setting, `https://host#key`. Nothing about it is in the repository.

What each kind of attacker can do is in `relay/README.md`.

## Other Ways Considered

- PC to PC without a server: needs open ports at home and shows every member the others' IP addresses.
- Someone else's service, like Discord or an MQTT host: no own server, but a third party and its rules in between.
- WebSocket instead of a request a second: about half a second faster, much more code of our own. The game's position is only read every 2 s.

## Measured

The relay also runs on Ubuntu 26.04 in WSL. The numbers are from one Windows PC, December 28, 2026, `tools/squad_sim.py`, without an internet connection or certificate in between.

| | 3 members | 20 squads of 8 |
|---|---|---|
| Position to the others, middle | 0.86 s | 0.94 s |
| Position to the others, most | 1.7 s | 2.0 s |
| Relay | 0.3 % of one core, 24 MB | 4.5 % of one core, 31 MB |

CSR reads the position every 2 s on top. A marker is 1 to 4 s behind, up to about 25 m for someone sprinting.
A member sends about 0.7 KB and receives 1 to 3 KB a second.

## Data for the Page

`MODEL.squad = {on, code, error, members: [{id, n, name, st, body, x, y, z, age, link, shard}]}`. x, y, z are km in the planet's turning
frame, like `log.server.ground`. `link` is live, stale or lost, `shard` is same, other or null. You are not in the list.
The plan and the surface map are the existing ones, Squad only adds markers and the list.

Agreed with Atlas for the site plan, not built yet:

- `planAt(x, y, z)` gives `{px, py, h, floor, inside}`, or null over 1.5 km from the middle. `px`, `py` are metres in the plan's SVG, y down.
- `floor` is an index into `plan.floors` (`{name, lo, hi, building}`), null outside. `planFloor()` is the one on screen, null for the whole site.
- Floors up or down only count within one building. In another building the list says its name.
- Markers go into `<g id="planSquad">`, each as `<g transform="translate(px py)"><g class="k">`. Class `k` keeps the size while zooming.
- `plan.north` is degrees anticlockwise from right. Directions in the list come from it.

## Open

- The look, waits for the user.
- Whether the position is readable inside buildings and while sprinting. Needs a test in the game.
- Down and dead come from the telemetry. That rule lives in the page today (`k2Life`), the PC needs it too.
- Which way a member looks (`CamDir`) comes later.

## Draft for PRIVACY.md

Goes in with the feature. The short version at the top and "Your logs, your handle, and your stats never leave your machine"
need the same exception.

> ## Squad
> Off by default. When you start or join a squad, CSR sends your **name in the game, planet or moon, position, whether you are up,
> down or dead, and a mark for the game server you are on** to the other members, once a second, through the relay server you entered.
> Nothing else is sent.
>
> - It is encrypted on your PC. Only members with the squad code can read it. The relay can't.
> - The relay sees your IP address, when your squad is active and how many are in it. It writes no positions to disk
>   and forgets them after 15 seconds. It belongs to whoever gave you the link.
> - Other members see your last position for up to 10 minutes after you lose the connection.
> - It ends when you press LEAVE, leave the party, close the game or close CSR, and after 12 hours at the latest.
> - The relay's link is kept in `csr_config.json`. The squad code and other members' positions are never saved.
