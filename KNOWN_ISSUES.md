# Known Issues

Last updated: 2026-12-29 · CSR v2.0.0-beta.43

Limits marked *Game* come from Star Citizen itself and can't be fixed in CSR.

## Kestrel: Controls

| Issue | Workaround |
|---|---|
| **Helmet.** HELMET on Kestrel takes the helmet off into your hand. The keyboard's normal helmet key can't put it back on then. | Press RAlt + H, or HELMET on Kestrel. |
| **Power Pips, Display.** *Game.* The game doesn't report its pips. Kestrel shows the steps it has sent since the last reset. | Press RESET or a preset on Kestrel after changing pips with the keyboard. |
| **Power Pips, Full Column.** Presses on a full column are still counted. | Press RESET or a preset. |
| **Power Pips, MAX.** *Game.* MAX can take pips from the other groups. Kestrel doesn't show that. | Check the ship's own display. |
| **Power Pips, Other Windows.** Pips are sent as key presses and only reach the game while its window is in front. | Keep the game in front when using a tablet or phone. |

## Kestrel: No Live Data

| Issue | Workaround |
|---|---|
| **Port 2942.** *Windows.* With WSL, Docker or Hyper-V, Windows can reserve the port the game uses for live data. The game's log then says "Service Startup Failed". | Run the command below as administrator, then restart the game. |

```powershell
net stop winnat; netsh int ipv4 add excludedportrange protocol=tcp startport=2942 numberofports=1 store=persistent; net start winnat
```

## Kestrel: Position and Maps

| Issue | Workaround |
|---|---|
| **Position.** *Game.* The exact position is only available from the game's display info. | Enter `r_displayinfo 4` in the game's console. |
| **Position, Delay.** A new position arrives about every 3 seconds. At a run the marker is about 5 m off. | None. |
| **Position, Other Windows.** No new position while another window is in front of the game. | Return to the game. |
| **Site and Floor Plans.** Your live position on Nyx I only. Stations and facilities have plans without it. | None. |
| **Parked Ship.** Shown where you left the seat. Direction unknown in space. | REMOVE on the ship's card. |

## Kestrel: Squad (Beta)

| Issue | Workaround |
|---|---|
| **Uplink.** A squad needs the server of your group. | Ask for an invite, or add your own under Settings > Kestrel. |
| **Positions.** Every member needs the display info for their own position. | Enter `r_displayinfo 4` in the game's console. |
| **Tested With.** One player and a simulated member, in the game on Nyx I. Several players and invites between them are untested. | Report what you see. |

## Kestrel: Vehicles

| Issue | Workaround |
|---|---|
| **Ground Vehicles.** *Game.* Wheeled vehicles send no speed, hull or power. Tested: Cyclone, Greycat MFC, UTV, Ursa Rover and HM6 Spartan. | None. |

## Temperature

| Issue | Workaround |
|---|---|
| **Forecast.** Nyx I only, accurate to about 5 °C. It can differ by several degrees within one site. | OUTSIDE on Kestrel shows the measured value. |
| **Rain, Snow and Fog.** *Game.* Not reported by the game. | None. |

## CSR

| Issue | Workaround |
|---|---|
| **FPS Kills, K/D and Accuracy.** *Game.* No longer in the game's logs. | None. |
| **Choose Log Folder.** The Windows dialog can open behind the browser. | Check the taskbar, or paste the folder path. |
| **3D Ships, Other Parts.** Racks of another kind and tractor beams don't change on the 3D ship. The Ballista can't launch. | The list of parts shows them. |
| **Model-K2, Pictures.** The Catalog's pictures still show a light front. | Open the rifle in 3D. |
| **Model-K2 "Metallic Gray".** The front is too light in 3D and in the pictures. | None. |
| **3D Ships, VTOL.** No VTOL button on the Cutlass Black and Steel, Prowler, Fury and a few others. | None. |
| **3D Ships, Javelin.** *Game.* Engines and side turrets missing, the game files have no models for them. | None. |
| **3D Ships.** Not tested on PCs without a dedicated graphics card. | Settings > Downloads > 3D Models. |

## Report an Issue

Open an issue on [GitHub](https://github.com/archelium/csr/issues) with your CSR version, the ship or place, and what you expected to see.
