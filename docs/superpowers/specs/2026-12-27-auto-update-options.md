# Auto-Update: Options And Build Plan

Status: panel layout decided on 2026-12-27, the dialog. Update way (button, or button plus Automatic) still open. Nothing built. The mockups are kept outside the repo, they show real play stats.

## Recommendation

One **Update** button in the notice CSR already shows, plus an **Automatic** setting for people who want no clicks.
Ask First is the default. CSR replaces its own exe. No installer, no second program, no new dependency.

## Options

| | What the user sees | Effort | What can go wrong |
|---|---|---|---|
| **A. One-click button** | Notice, Update, progress, CSR restarts | Medium | Swap or start fails. Covered by the undo below |
| **B. A plus Automatic setting (recommended)** | As A. With Automatic on, only "CSR updated" afterwards | Medium, a little over A | As A, plus choosing a bad moment. Covered by the idle rules |
| **C. Fully silent for everyone** | Nothing | As B | A bad beta reaches everyone in 6 hours. 74 MB without asking |
| **D. Separate updater or installer** | An installer, then as A | Large | A second unsigned exe for antivirus to flag. No longer portable |
| **E. winget** | `winget upgrade` in a terminal | Small, repeated per release | A manifest review per release, too slow for daily betas. Poor fit for a portable exe with data beside it |

## How It Works Today

- `check_updates()` reads the release list every 6 hours, `update_info()` picks the newest stable and beta. The card
  links to GitHub. It drops the asset list, so size, digest and download address are not kept.
- Restart: `/api/restart` runs `_power_down(True)`, which starts the same exe with `PYINSTALLER_RESET_ENVIRONMENT=1`.
- `CSR.exe` is one-file PyInstaller 6.22, 74 MB, not signed (checked). beta.24 to beta.26 carry `CSR.exe` as an asset,
  beta.23 and older only the zip.
- The dashboard refuses POSTs from other websites (`local_request_ok`), so another page can't start an update.

## Problems Found That Must Be Fixed First

1. **HTTPS is not verified.** `sc_names._SSL` turns certificate checks off and the update check uses it. A digest read
   that way proves nothing. The updater needs its own verifying context. It works against api.github.com (tested).
2. **An unreadable archive is lost.** `load_archive()` returns an empty list when the file can't be read, and the next
   scan saves over it. `save_archive()` writes in place, so a kill mid-write is enough. Reproduced with a cut-short file:
   sessions whose logs are gone don't come back. Write through a temp file, refuse to overwrite an unreadable archive.
3. **Shut down during a scan leaves the scan workers running.** Eight `CSR.exe` processes were still there 9 s later,
   with the temp folder. Seen on beta.25, the code is the same in beta.26. No update while a scan runs, and stop the pool on exit.
4. **The release list holds 30 entries.** After about 30 more betas the newest stable drops off the page. Ask for 100.

## The Swap

1. Download to `CSR-data\update\CSR.exe.part`, resumable. Check size and SHA-256.
2. Run the new exe with `--self-test <file>`. It loads its modules, writes its version and exits. The version must match
   the release. A broken build, an antivirus block or Smart App Control shows up here, with nothing changed yet.
3. Copy `csr_archive.json`, `csr_config.json` and `csr_prefs.json` to `CSR-data\before-update`.
4. Close the server, the recorder and the tray icon. Release the instance lock.
5. `ReplaceFileW`: the new exe takes the name, the old one becomes `CSR-previous.exe`.
6. Start the new one. The old process waits up to 60 s for `/api/status` to report the new version.
7. No answer: stop the new one, rename both files back, restore the three files, start the old version, remember the
   failed version so Automatic skips it.

### Proof

Six runs with small one-file test exes (windowed, worker pool, folder names with spaces), on this PC:

| Case | Result |
|---|---|
| Good update | Swapped while running, new version answered after 0.5 s, data file untouched, old temp folder gone |
| New exe quits at start | Old version back after 1.4 s |
| New exe hangs | Old version back right after the 8 s test limit |
| Self-test fails | Nothing changed |
| Wrong SHA-256 | Refused, nothing ran |
| Folder without write access | Swap refused by Windows, old version restarts |

What the proof taught:

- **After the swap the old process can't import anything new.** PyInstaller reads modules from the exe by path and finds
  the new file. Everything the updater needs must be loaded before the swap.
- **`ReplaceFileW` can't undo.** The old exe is still running and Windows refuses it as the source. Plain renames work.
- A new version that is killed leaves its temp folder behind. Delete it after an undo.

Not proven: the real 74 MB exe swapping itself, the admin prompt, an antivirus program reacting. A copy of the real exe
answered 1.3 s after start.

## Folders Without Write Access

- Program Files: CSR asks Windows for admin rights for the swap only (`runas` on the installed exe with
  `--apply-update <file> <sha256>`). That helper copies the file in, checks the SHA-256 again on the copy, swaps and
  exits. CSR itself restarts without admin rights. Declined: nothing changes, the card stays.
- Automatic never opens an admin prompt. It downloads and shows the card.
- One prompt per update. To avoid them, CSR has to live in a normal folder. In Program Files the data is in
  `%LOCALAPPDATA%\CSR`, elsewhere it is `CSR-data` beside the exe, so moving the exe alone starts with an empty record.
  The data has to be copied too.
- Downloads and desktop: works without a prompt.

## Interface

- **Sidebar entry:** one slim row above About & legal. It opens the update panel and shows the percentage while the panel is
  closed. On narrow screens it is an icon at the end of the rail.
- **Update panel, a dialog (decided):** version, date, size, the four steps Download, Verify, Install, Restart and one main button on
  the left. What's New on the right, all skipped versions merged under Added, Changed and Fixed, two lines each, click for
  the rest. A drawer with one block per version was the other choice.
- **Fixed size:** every part keeps its place in every state. Checked in the mockup on desktop and phone.
- **Restart:** the panel stays on the page and polls `/api/status`. When the new version answers, the page reloads and opens
  the same panel as What's New, once per version.
- **Failure:** same panel. What Happened, Running Now, Career Data, then Try Again or Download From GitHub.
- **Settings:** an Updates block at the top of Backup & Transfer. Version, last check, tiles for Ask First, Automatic and Off, a switch for
  Include Betas.
- **Kestrel:** shows nothing new. It reconnects by itself and has NEW VERSION, TAP TO RELOAD already.
- The release notes come from the release list CSR already reads. They must be shown as text, never as HTML from GitHub.

### Flow And Texts

The look may change, this part stays. Four steps, always in view: Download, Verify, Install,
Restart. One status line, one main button, one small link. "Mockup" says whether the state is drawn.

| State | Status line | Main button | Link | Next | Mockup |
|---|---|---|---|---|---|
| New version | Career data stays untouched | Update | Not Now | Download | yes |
| Star Citizen running | Star Citizen is running | Update After Playing | Not Now | Queued | yes |
| Queued | Starts after you play | Cancel | Hide | Download, 10 minutes after the game closed | yes |
| Download | 31.2 of 74.2 MB, 7.7 MB/s | Cancel | Hide | Verify | yes |
| Verify | Verifying | Cancel | Hide | Install | yes |
| Windows prompt | Answer the Windows prompt | Cancel | Prompt hidden? Check the taskbar. | Install, or Declined | yes |
| Install | Installing | none | none | Restart | yes |
| Restart | CSR is restarting | none | none | Updated, Failed or No answer | yes |
| Updated | CSR is up to date | Done | none | closed for good | yes |
| Ready (Automatic) | Ready to install | Restart Now | Later | Install when all CSR pages are closed | yes |
| Failed to start | Back on beta.23 | Try Again | Download From GitHub | Download | yes |
| Damaged download | Still on beta.23 | Try Again | Download From GitHub | Download | yes |
| No answer | CSR is not running | Try To Reconnect | Download From GitHub | Restart | yes |
| Prompt declined | Windows prompt declined | Try Again | Not Now | Windows prompt, no new download | no |
| No connection | Download stopped at 31.2 MB | Try Again | Download From GitHub | Download, resumes | no |
| Game started during the update | Star Citizen is running | Cancel | Hide | Queued, keeps what is downloaded | no |

- One click on Update runs all four steps, also with the panel hidden. Cancel works until Install starts.
- Not Now closes the panel. The sidebar row stays.
- Check Now in the settings answers in place: "Up to date", "beta.26 available" or "GitHub did not answer".

## Safety

- Verified HTTPS only. Asset name exactly `CSR.exe`, address under `github.com/archelium/csr/releases/download/`,
  redirects only to GitHub's own hosts, size limit 300 MB.
- SHA-256 from GitHub's `digest` field, checked before the file runs. No digest, no update.
- Only a version newer than the running one (`version_key`).
- The digest comes from the same account as the exe. It catches damaged and swapped downloads, not a stolen GitHub
  account. Two-factor sign-in and **immutable releases** (off today, free) help: files and tags can't be changed after
  publishing, notes still can.
- SmartScreen checks files marked as downloaded by a browser. A file CSR downloads has no mark, so the blue warning
  is not expected. Smart App Control, where it is on, can block any unsigned exe. The self-test catches that.
  Antivirus can flag each new build, as today.
- **Signing:** Microsoft's Artifact Signing is listed at about 10 USD a month, for individuals in the USA and Canada only. SignPath
  Foundation signs open source for free, with its own name as publisher and an approval per release. Signing satisfies
  Smart App Control and names the publisher in the admin prompt. SmartScreen trust still builds up over time. Not needed to start.

## Betas And Stable

- `Include Betas` starts on when the running version is a beta, off otherwise.
- On: the newest of both. Off: stable only.
- Off while on a beta: stay until a newer stable is out. No downgrade.

## When

- Never while StarCitizen.exe runs, a recording is open, or a scan runs. Checked again right before the swap.
- Ask First: the click starts the download. During play the button is **Update After Playing** and waits.
- Automatic: starts 10 minutes after the game closed. Installs when no CSR or Kestrel page was open for 10 minutes. With a page open,
  the card says Ready.

## Way Back

`CSR-previous.exe` and `CSR-data\before-update` stay until the next update. Going back by hand: quit, rename the exe, copy the
three files back. An older version re-reads the logs once. Sessions whose logs are gone stay in the archive.
A version that changes the archive format raises `ARCHIVE_VERSION`, and older versions refuse to write over a newer one.

## Privacy Text

For `PRIVACY.md`, replacing the api.github.com line:

> - **api.github.com** — the list of CSR releases, once every 6 hours while CSR runs. GitHub sees your IP address and
>   "CSR-update-check". Nothing about you is sent.
> - **github.com** / **release-assets.githubusercontent.com** — the new `CSR.exe`, when you click **Update** or have
>   **New Versions** on Automatic. GitHub counts downloads. Turn it all off with **New Versions: Off**.

## First Step For Users

beta.26 and older can't update themselves. One last update by hand, said at the top of that release's notes:
"Last update by hand. From here CSR updates itself."

## Build Plan

New module `sc_update.py`, so `sc_stats.py` only gets routes, settings and cards. No changes in `sc_slate*.py`.

| # | Step | Tests |
|---|---|---|
| 1 | Bring in 388e820 (archive written safely with a `.bak`, scan workers stopped on exit). Then: never write over an archive with a newer `ARCHIVE_VERSION` | Newer `v` is not overwritten, by a scan or an import. The tests from 388e820 still pass |
| 2 | Release list with assets, verified HTTPS, 100 entries, beta choice | Fake lists: beta and stable, missing `CSR.exe`, missing digest, foreign address, older version |
| 3 | Download: resume, cancel, size and SHA-256 | Local server: cut off, wrong hash, too big, redirect to a foreign host, disk full |
| 4 | `--self-test`, swap, health check, undo | Temp folders with fake files for each failure point. The six proof cases with test exes, run before a release |
| 5 | Admin helper for Program Files | Hash checked on the copy, wrong path refused, declined prompt. The prompt itself by hand |
| 6 | Cards, settings, status menu | State to card text, foreign Origin refused, light and dark theme, narrow screen |
| 7 | Automatic mode and idle rules | Fake clock: game running, recording open, scan running, page open, failed version skipped |
| 8 | `PRIVACY.md`, `README.md`, `CHANGELOG.md`, `docs/RELEASING.md` | Release check script: `CSR.exe` attached before publishing, digest matches |

Steps 1 to 6 are option A. Step 7 makes it B. After step 6: a real test from one test build to the next, in a folder of
its own, before any release.

The release after the one that ships this is the first real update. Keep it small.

## Sources

- [GitHub: immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)
- [Microsoft: code signing options](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options)
- [Microsoft: Artifact Signing](https://azure.microsoft.com/en-us/products/artifact-signing)
- [Microsoft: Smart App Control](https://learn.microsoft.com/windows/apps/develop/smart-app-control/overview)
- [SignPath Foundation terms](https://signpath.org/terms)
- [winget 1.3, portable apps](https://devblogs.microsoft.com/commandline/windows-package-manager-1-3/)
