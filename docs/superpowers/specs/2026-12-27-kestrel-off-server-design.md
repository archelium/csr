# Kestrel: Off-Server Page

Picked by the user on 2026-12-27: direction A, the System Map. Later the same day the map was replaced by the Kestrel
emblem in brushed steel with lit teal glass, on the pad of the normal page.

**Why.** Off a server MAIN kept showing the last ship, dashes and keys that do nothing.

**Goal.** MAIN says where the game is: Game Closed, No Telemetry, Main Menu, Joining, Connection Lost.
While joining it leads with the new server's stats. Back in the game it becomes the normal page.
**Not part of it.** The other pages, the player count during a join, anything sent to the game.

## Approaches
- **A System Map (picked).** Can't be mistaken for a ship. The scene already eases from the map to the ship.
- B Hangar. Shows the last ship large, the original complaint.
- C Stopwatch. No 3D, loud.

## Which state
| State | Signal |
|---|---|
| normal page | `game.state` IN_GAME |
| Main Menu | `game.state` FRONT_END, or LOADING on the local shard |
| Joining | `game.state` LOADING on a `pub_` shard or after `<Join PU>` |
| Connection Lost | like Main Menu, the visit ended with another code than 30016. For 5 minutes, then Main Menu |
| Game Closed | no game process |
| No Telemetry | the game runs, no data for 15 s |

`actor` is no signal: it is gone for up to 10 s at a respawn. A build that sends no `game.state` falls back to the log.

## Rules
- The frame (scene, two cards, tray, right column) keeps its place, only the contents change.
- Old values carry their time. A value that is not sent yet is a dash in its place.
- The new server's values only once `debug.shard_id` is a `pub_` shard. Never the old server's.
- After the spawn the stats stay for 3 s, then the emblem gives way to the ship or the avatar. Ring and camera are in place before that.
- Last session, last position and load times are kept in `slate_last_session.json`, a crash or restart loses nothing.
- The ring shows the load in 72 segments up to 96 % at the longest usual time. It closes only once you are in, after the usual time it is amber.
- The emblem turns once in 13 s, its glass breathes. Joining: quicker glass, a light on the edge and on the ring. Spawned: on to the next front.
  Lost: coasts to a stop. Closed or no data: the same turn, dimmed. 30 pictures a second while it moves, none at rest or with prefers-reduced-motion.
- No alarms about air, health or radiation until three seconds after the spawn: the player comes in piece by piece.
- Phones and tablets without WebGL: the emblem as a picture, the ring drawn round it.

## Parts
- `sc_livelog.py`: `play` in the log state (phase, how it ended, the visit with its events, load times).
- `sc_off.py`: picks the state, keeps the last session.
- `sc_slate_off.py`: the page.
- `sc_slate_emblem.py`: the emblem in the scene and as a picture.
