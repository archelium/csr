# Squad Positions, Design

Goal, in the user's words: "use everyone's location for fps missions. So we know where our party members are on map."
Added the same day: "for Squad, we need more than location. health status, injury status, guns, ammo, any other relevant info."
Test version December 31, 2026, freeze January 2.

## Concept

Each member picks one of two when starting or joining, and can change it at any time:

- **Position Only:** name, planet or moon, position to 0.1 m, how old it is, where they look, and a mark that says whether two members are on the same game server.
- **Full Status:** also up, down or dead, health, oxygen, heart rate, injuries, the gun in hand, primary, secondary and sidearm, spare magazines,
  medpens, oxypens, throwables, on foot, EVA or seated, and the ship and role in a seat.

With Position Only the others don't see that you are down.
**Never shared:** account, money, contracts, armor, logs, the server's name, anything about the PC. `sc_squad.pack()` is the only
place that builds a message, a test holds the list of fields.

**Forming a squad:** one member presses CREATE SQUAD and sends the code, like `7K3QF-9XW2M`, or reads it out. The others paste or type it. New code every time.
**Off by default.** While it is on, SQUAD with the number of members is in Kestrel's top bar.
**It ends** with LEAVE, which asks once, when you leave the party in game, when the game closes, when CSR closes, and after 12 hours at the latest.
The code is only in memory. A squad does not come back by itself after a restart.

**On the map:** a number per member, the same in the list and on every map.

| State | When | Marker |
|---|---|---|
| Live | up to 8 s old | white |
| Other floor | live, another floor | white outline, ▲1 or ▼1 |
| Down | game says downed | red dome, red ring with a slow pulse |
| Badly hurt | health 35 % or less, oxygen 20 % or less, a severe injury | amber ring |
| Last known | over 8 s | amber, dashed, with its age |
| No signal | nothing for 60 s | gray, dashed, with its age, off the list after 10 min |
| No data | in the party, not in the squad | list only |
| Other server | another game server | list only |

**In the list** per member: number, name, distance and direction, health, the worst injury, gun in hand, spare magazines. A tap opens the rest.
**Stands out:** only down is red: a lit edge, the number, the word DOWN. The row pulses twice, then stays dark. Badly hurt and no magazines are amber.
ROUTE draws a straight line to the member and keeps distance, direction and floor up to date. It knows no doors or stairs.

## Look

- The map is the blueprint cut from the game's own 3D files: one picture per floor, the site from above outdoors. Not redrawn, not recoloured, only
  dimmed a little. The user: "use the blueprint from the 3d game files, those look a lot better. you can overlay on top of that with some flat stuff."
- On it lie flat, crisp marks: members, view direction, markers, orders. Doors, turrets, safes and terminals are smaller and grayer than the squad's.
- A floor shows with the site darker around it. Members and markers on other floors are outlined or faded. OUT shows the site alone.
- Keys, plates and bars have a slight depth, less than MAIN's own: a fine light edge, a lamp, a shallow well.
- Only down is red, a warm one. Badly hurt is amber.

## Where It Lives

The user: "we will probably need a new tab, or use PPL tab for creating squad or joining squad [...] currently shown to be in NAV, which is incorrect."
Proposed, waits for the user: PPL becomes SQUAD, no eighth tab. The label fits on iPad, Edge and phone.

- **SQUAD without a squad:** your party from the log, CREATE SQUAD, JOIN SQUAD, and what you share. Nothing is sent before one of the two is pressed.
- **SQUAD in a squad:** code, roster, what you share, LEAVE. Party members who aren't in the squad are listed too. The code is covered until SHOW,
  a stream or a screenshot doesn't give it away. LEAVE asks once, the question goes away by itself after 6 s.
- **NAV:** the map, member and marker lists, MARK MY SPOT, REGROUP ON ME, CENTER. No code, no roster, no LEAVE.
- A tap on a member on MAIN or NAV centers the map on them and switches to their floor. A tap on the squad's head opens SQUAD.

### People Seen and Ships Go to FEED

The user: "the ships destroyed and people seen should probably be in another tab then? since they have become irrelevant in a SQUAD tab?" Approved 2026-12-28 and built
(`sc_feed.py`, `sc_slate_feed.py`). FEED had 13 filters before, most of them empty, and none was called COMBAT. Now there are seven, every old group has a place:

| New | Takes in |
|---|---|
| ALL | everything, as today |
| COMBAT | ALERTS, SHIP LOST, CRIME STAT, on top the session numbers and the ships destroyed nearby |
| PEOPLE | PEOPLE, on top the people seen |
| MISSIONS | MISSIONS, CONTRACT |
| REWARDS | REWARDS, on top this session's blueprints with picture and contract |
| ZONES | the same |
| SYSTEM | SHIP, CONNECTION, RADIATION, TIP |

- ANSWER IN GAME stays beside every filter, on the phone above it.
- A ship in the list isn't repeated under EVENTS, a person with a line of their own neither. ALL still has them in order.
- People seen today are only those who destroyed a ship near you. New: who sent a party invite, a friend request or money, the log names them too.
- A blueprint's receipt names no contract. It comes 1 to 3 s after one that promises a blueprint, 28 of 28 in the logs did. Within 6 s it counts as its
  contract, else none is shown.
- PPL keeps its lists until a relay is entered and the tab becomes SQUAD.
- **Where** isn't in the log line. CSR has to keep the place you were at then, `sc_livelog.py` would add it to each entry. Older entries have none.

### How to Join

| Way | For | Against |
|---|---|---|
| **Copy and paste over the PC** | two taps, nothing to type, works with Discord | needs a chat outside the game |
| QR code | no typing | members sit in different homes, only works in one room or through a stream |
| Shorter code | quicker to type | the code is the key: with 6 characters whoever runs the relay could try them all and read along |
| Typing 10 characters | works by voice alone | slow, about half a minute with gloves |

Pick: COPY TO PC puts `CSR Squad 7K3QF-9XW2M` on the PC's clipboard, the owner pastes it into their chat. PASTE FROM PC reads the clipboard once, at that tap,
and takes only a code out of it. Typing stays for voice, SHOW has the spelling words (KILO, QUEBEC) for it. The privacy text needs a line for the clipboard.

**Later idea, joining by itself:** the game log has only names and entity numbers of a party, people near you can know both. They can't be a key.
What works: two CSRs that were in a squad once keep a secret made from that squad's key. When both are in the same party again, one leaves an invite for the
other that only this secret opens, Kestrel offers the squad with one tap. A stranger with the right name has no secret. It means keeping secrets on
the disk, so it needs its own switch and a way to forget people.

## On MAIN

The user: "we cant be looking at nav to see quick info [...] we need those quick info on the main page." MAIN gets the quick info, NAV keeps the map.

**On foot** the squad takes the place of the OUTSIDE and RADIATION gauges, which have the most room and matter least in a fight. Both become one line each and
still turn red or amber. The heart curve, PRIMARY, SECOND, SIDEARM and GRAVITY go, YOU still has the guns. Heart rate, MAGS, THROW, PENS, HAND and AIR stay.
**In a seat** it takes the place of your vitals: five fields with number, arrow, distance and health. Your health and oxygen move into the headline. Food, water
and heart rate go, their warnings still come. Injury and magazines are only in the details there. The flight instruments stay as they are.
**Without a squad** nothing changes, compared in the page's HTML on foot and in a seat.

- Room for five rows from the start, nothing on the page moves when members come and go. With one member the rest stays empty.
- With six or more: four rows, then "6 MORE" with their numbers, amber for low health or no magazines. A tap opens NAV.
- Order by number. Down goes to the top in red, badly hurt after it in amber. Down has ROUTE in the row.
- An order for you, else the newest marker for 8 s, is one line at the bottom of the scene with arrow and distance. An order has ON IT and CAN'T.
- Two more keys on foot: MARK SPOT and REGROUP.
- The arrow points relative to where you look (`log.server.look.head`). When that is missing or older than 6 s, the direction stands there as letters.
- A tap on a member opens NAV centered on them, a tap on the head opens SQUAD. The details are in the roster there.
- Alarms, party invites and contract shares have their own place (`#pin`) and are never covered. When you are down or dead yourself, the squad makes room.

## Markers and Orders

The user: "say i want someone to check out this area. i need to be able to tap on a map and give isntructions. or if someone found a weapon or loot
somewhere. everyone should be able to do as well."

Tap and hold on the map opens a ring of eight keys around the finger. One tap sends, UNDO stays for 5 s. Under the ring: ALL or a member's number, for orders.
Near an edge the ring moves in, a line shows the spot. MARK MY SPOT opens the same ring where you stand, REGROUP ON ME sends at once.

| Kind | For | Goes away |
|---|---|---|
| GO HERE | one or all | reached (8 m, same floor, outside up to 30 m of height), cancelled, 30 min |
| WATCH | one or all | cancelled, 10 min |
| REGROUP | all, one at a time | reached, cancelled, 30 min |
| ENEMY | all | 1 min |
| LOOT, WEAPON, AMMO, MEDICAL | all | anyone says TAKEN, 2 h |

- Who gets an order answers ON IT or CAN'T, reaching the place answers by itself. The sender sees it at the marker.
- Five open markers per member, the oldest goes first. Members on another game server neither get nor send any to yours.
- A marker goes out within 0.2 s of the tap and is with the others about a second later.
- When a member leaves, their orders end, what they found stays with the others until the squad ends.
- The message can carry a note of 20 characters. No key for it yet.
- Sounds: two soft tones for an order, one for a find. In the clickable mockup, the user picks them before they go in.

`sc_squad_marks.py`: every message has all your own markers and answers, like the status. A marker missing from its sender's next message is gone.
`MODEL.squad.marks = [{ref, kind, by, to, x, y, z, body, age, note, answers: [{n, says}], you, forYou}]`, `by` and `to` are members' numbers, 0 is you,
`to` null is everyone.

## What the Values Are Worth

Checked with 14 game logs from December 24 to 27, 2026. Everything takes the 1 s of the relay on top.

| Value | From | How fresh | Limits |
|---|---|---|---|
| Health, oxygen, heart rate, seat | telemetry | 20 a second | needs Game Telemetry on |
| Down, dead | telemetry | at once | the rule lives in the page (`k2Life`), the PC needs it too |
| Injuries | log notice | at once | go away at a med bed, on respawn and with the heal lines the log has. A heal the log doesn't write stays |
| Gun in hand | log | at once | a gun dropped from the hand writes nothing, it stays until the next item |
| Spare magazines | log | at once | see below |
| Medpens, oxypens | log | at once, a used pen leaves its slot | only those in pen slots, not in the backpack |
| Throwables | log | at once when put away | a thrown one not checked |
| Rounds in the magazine | nowhere | | not shown |

**Magazines:** a reload takes one off the belt in the same second. An empty one is dropped and gone, a half empty one goes back to its slot and still
counts. In one long session the count stayed near 7 for hours, from swapping and from picked up ones. So CSR also counts how many were in a gun before: "6 MAGS, 2 USED".
Used ones may hold any number of rounds, also after repacking. After a restart of the game CSR no longer knows which were used.
Only magazines for the gun in hand count. That worked for all 6 guns in the logs. Magazines in the backpack don't count.

**Rounds off the screen:** possible in a later beta, not a small thing. Windows' text reader took 29 ms for a small picture and got clean,
made-up numbers right in 19 of 30 tries. It needs several readings per look like the position does, about 0.1 to 0.2 s of one core every 2 s.
The number sits elsewhere with each helmet, gun and resolution, and is gone while you sprint or lower the gun.
It takes 20 to 30 real screenshots of different guns and helmets before it is clear whether it works at all.

## How It Works

- `relay/csr_relay.py` on a small Linux VM behind Caddy with a certificate, one open port. Standard library only, nothing on disk,
  positions gone after 15 s. It gets a squad id and sealed messages of one fixed size.
- `sc_squad.py` on every PC. The code goes through scrypt, out of that come the squad's id and the key. Messages are sealed with
  AES-256-GCM from Windows' `bcrypt.dll`. Changed, swapped and repeated messages are dropped.
- One request a second sends your position and brings everyone else's.
- Every message holds the whole status, not only what changed. The relay keeps just the last message, a member who joins or misses one
  would otherwise have gaps. All messages have the same size, a smaller one would tell the relay that something happened. It costs 1.5 KB a second.
- A new field gets a new letter, older CSRs skip it. A value that makes no sense is dropped alone. `v` only goes up when an older CSR could not read on.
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
A member sends about 1.5 KB and receives 2.7 to 9 KB a second, 19 KB in a full squad.

## Data for the Page

`MODEL.squad = {on, code, error, members: [{id, n, name, body, x, y, z, look, age, link, shard, status}]}`. `status` is null with Position
Only, else `{st, hp, o2, hr, injuries, hand, primary, secondary, sidearm, mags: [all, used], med, oxy, throw, seat, ship, role}`, null for what isn't known. x, y, z are km in the planet's turning
frame, like `log.server.ground`. `link` is live, stale or lost, `shard` is same, other or null. You are not in the list.
The plan and the surface map are the existing ones, Squad only adds markers and the list.

The site plan is Atlas's `sc_slate_plan.py`, `sc_slate_squad_nav.py` draws into it. Places without a plan get a metre grid there, north up, heights
instead of floors, only while a squad is on. NAV has FOLLOW already, the mockup's CENTER key was left out.


- `planAt(x, y, z)` gives `{px, py, h, floor, inside}`, or null over 1.5 km from the middle. `px`, `py` are metres in the plan's SVG, y down.
- `floor` is an index into `plan.floors` (`{name, lo, hi, building}`), null outside. `planFloor()` is the one on screen, null for the whole site.
- Floors up or down only count within one building. In another building the list says its name.
- Markers go into `<g id="planSquad">`, each as `<g transform="translate(px py)"><g class="k">`. Class `k` keeps the size while zooming.
- `SP.pick(clientX, clientY)` turns a tap into `{px, py, h, floor, inside, x, y, z}`, `SP.toScreen(px, py)` goes back. A marker keeps x, y, z only.
  Outside (`inside` false) its height can be a few metres off, it goes out as `rough`.
- Every building on Nyx I has a picture per floor, 28 in all, 24 pixels a metre with a clear background, 1.3 MB with the site's tiles so far. Atlas's plan places them,
  the squad only draws on top.
- `plan.north` is degrees anticlockwise from right. Directions in the list come from it.

## Open

- Stations and open space: positions in the star system, turned into the station's frame by K7PLAN. No height there before a capture inside a station.
- Whether the position is readable inside buildings and while sprinting. Needs a test in the game.

## PRIVACY.md

The Squad section is in PRIVACY.md. The first draft:

> ## Squad
> Off by default. When you start or join a squad, CSR sends data to the other members once a second, through the relay server you entered.
> You choose how much:
>
> - **Position Only:** your name in the game, planet or moon, position, where you look, and a mark for the game server you are on.
> - **Full Status:** also whether you are up, down or dead, health, oxygen, heart rate, injuries, your guns, spare magazines, pens and
>   throwables, and whether you are on foot, in EVA or seated, with ship and role.
>
> Markers and orders you put on the map, and your answers to them, go to the squad with either choice. Nothing else is sent.
>
> - It is encrypted on your PC. Only members with the squad code can read it. The relay can't.
> - The relay sees your IP address, when your squad is active and how many are in it. It writes no positions to disk
>   and forgets them after 15 seconds. It belongs to whoever gave you the link.
> - Other members see your last position and status for up to 10 minutes after you lose the connection.
> - It ends when you press LEAVE, leave the party, close the game or close CSR, and after 12 hours at the latest.
> - The relay's link is kept in `csr_config.json`. The squad code and what other members send are never saved.
