**English** | [简体中文](README.zh-CN.md)

# AutoRoad for RoadCraft (`v1.0.1-beta`)

A road-building mod for **RoadCraft**. It adds a 5th tab (**Road Planning**) to the in-game map so you can draw custom asphalt roads anywhere, run a 4-vehicle AI construction crew, and take over stuck trucks in place without breaking the job.

> [!NOTE]
> **Beta notice (`v1.0.1-beta`)**
> This is an early public beta and testing is still incomplete. Single-player works well in testing, while **co-op has only been tested with 2 players so far** (3–4 player sessions still need feedback). Back up your saves before installing or changing modes. If something breaks, export a diagnostics `.zip` from `AutoRoad-Setup.bat` and open an issue on [GitHub Issues](https://github.com/FMlag/RoadCraft-AutoRoad/issues).

## Screenshots

| Road Planning tab | Player Roads (`1/2`) & In-Place Rescue |
| :---: | :---: |
| ![Road Planning tab](docs/images/01-plan-road-panel.jpg) | ![Player Roads and In-Place Rescue](docs/images/02-player-roads-rescue.jpg) |
| 5th map tab with Auto Crew, Difficulty, Follow Dirt Roads, and Gather Missing Trucks. | Up to 15 custom roads per map (`8 + 7` pages) with Details, In-Place Rescue, and Cancel. |

| Native Infrastructure Details | Finished custom asphalt road |
| :---: | :---: |
| ![Infrastructure Details](docs/images/03-native-dispatch-details.jpg) | ![Finished asphalt road](docs/images/04-finished-asphalt-road.jpg) |
| Custom roads open in the game's normal Infrastructure Details panel. | Curved asphalt road finished by the 4-truck crew. |

| Ground wireframe & slope warning | Long curved route following dirt roads (629 m, 24 segments) |
| :---: | :---: |
| ![Work-zone wireframe warning](docs/images/05-work-zone-wireframe-warning.jpg) | ![629m dirt-road route](docs/images/06-long-curved-route-629m.jpg) |
| Route preview, endpoint work zones, sand/trip estimate, and terrain warning. | Follow Dirt Roads snaps along existing tracks and bridges (up to 1,200 m / 32 segments). |

| Submission banner & Gather Missing Trucks |
| :---: |
| ![Submitted banner and gathering](docs/images/07-submitted-banner-gathering.jpg) |
| Banner after submitting a road while Gather Missing Trucks calls in missing crew vehicles. |

## What it does

**Map planning & routing**
- Adds a **Road Planning** tab next to Infrastructure, Objectives, Vehicles, and Bridges, keeping custom roads separate from campaign roads.
- Draw routes up to 1,200 m / 32 segments: left-click to place or drag points, right-click to undo or delete, double-click to submit.
- Optional **Follow Dirt Roads** snaps routes along existing dirt tracks and bridges and estimates length, segments, sand tonnage, and dump-truck trips.
- If a start or end work zone lands on a cliff, steep slope, or deep water, AutoRoad shifts it up to 19.5 m to nearby flat ground without messing up undo history. If there is no flat ground nearby, a ground wireframe warning stays on screen.
- Supports up to 15 custom roads per map (`8 + 7` pages in **Player Roads**), opens directly in the game's Infrastructure Details view, and asks for 3 clicks before canceling a road.

**Construction crew & rescue**
- Runs all 4 roles automatically in parallel: Dump Truck (sand), Dozer, Asphalt Paver, and Asphalt Roller.
- **Gather Missing Trucks** (single-player and co-op host) teleports missing crew vehicles to the work zone and tells you per role if a truck is missing, busy, unsupported, or blocked by steep terrain.
- **In-Place Rescue** works for all 4 roles: if an AI truck gets wedged on a tree or slope, click **In-Place Rescue** to release it where it sits, drive past the obstacle, park facing the build direction, exit the truck, and click **Hand Over to AI** to resume mid-route.
- **Normal / Easy** difficulty can be toggled in-game anytime. Normal keeps standard logistics; Easy auto-delivers available trucks and refills sand remotely. Manual dispatch and manual sand refill also work.

**Co-op, Free Construction & language**
- **Co-op (experimental, 2 players tested)** works on campaign Maps 02–14 (Map 01 tutorial stays single-player). The host gets 3 live room toggles in the Road Planning tab: **Member Planning**, **Member Difficulty Toggle**, and **Member In-Place Rescue** (host initiates release/hand-back; any player can drive the released truck).
- **Free Construction** (single-player only) lifts terrain protection restrictions across all 14 maps.
- **English / 简体中文** can be switched right in `AutoRoad-Setup.bat` and applies to both the installer and the in-game UI.

## Install & usage

1. Download `AutoRoad-v1.0.1-beta-Portable.zip` from [Releases](https://github.com/FMlag/RoadCraft-AutoRoad/releases) and extract the whole archive to a normal folder (for example `D:\Mods\AutoRoad\`). Do not run the `.bat` files from inside the ZIP preview.
2. Close RoadCraft and wait for Steam Cloud sync to finish.
3. Run `AutoRoad-Setup.bat` and pick **English** or **简体中文** at the top right.
4. Pick an action and click **Run**:
   - **Install or Upgrade**: Select **All 14 Maps** (recommended) or a single map, choose Single-player or Co-op, pick your default crew/difficulty preset, and run. You can also click **Edit Road Names...** to rename up to 15 roads, then re-install.
   - **Record Game Log**: Run this (or `AutoRoad-Record-Log.bat`), then launch RoadCraft from Steam as usual. When you exit the game, a diagnostics `.zip` is saved to your Desktop.
   - **Export Diagnostics**: Generates a Desktop diagnostics `.zip` anytime for bug reports.
   - **Restore Stock**: Stop all mod trucks, save, and exit the game first, then run Restore Stock. Your saves are backed up before original game files are restored.

Folder layout after extracting:

```text
AutoRoad/
├── AutoRoad-Setup.bat          # Bilingual Win32 installer & diagnostics UI
├── AutoRoad-Record-Log.bat     # Game log recorder + auto diagnostics export
├── LICENSE                     # CC BY-NC-SA 4.0
├── THIRD-PARTY-LICENSES.txt    # PSF License v2 (Python 3.14.2 runtime)
├── README.md
├── README.zh-CN.md
├── runtime/                    # Official signed Python 3.14.2 embeddable runtime
└── src/                        # Plain-text Python source files
```

## Compatibility & notes

- **Platform & build**: Windows 64-bit, Steam **RoadCraft Build `27055285`** only. AutoRoad checks the Steam manifest before patching and on startup. If the game updates to a newer build, it stops patching (and disables itself while backing up saves) instead of risking your save. Do not bypass the build check.
- **Patched files & conflicts**: Normal install patches `default_ssl.pak`. Enabling **Free Construction** (single-player only) also patches `default_other.pak`. Not compatible with other script mods that edit those same `.pak` files.
- **Co-op**: Everyone in the session must use the same AutoRoad version, map selection (`All 14 Maps` covers Maps 02–14 in co-op), and custom road names. Co-op does not support Free Construction or Map 01.
- **Saves & uninstall**:
  - Back up your campaign saves before your first install or before turning on Free Construction.
  - Before first install or **Restore Stock**, stop all AutoRoad trucks, save, exit RoadCraft, and wait for Steam Cloud sync.
  - Terrain changes made under **Free Construction** stay in your save even after restoring stock files.
  - Custom roads 9–15 will not be kept if you downgrade to an older 8-road version or revert to stock.

## Why there is no custom `.exe`

The portable package has no custom-compiled `.exe` files:
- The only `.exe` files inside are the unmodified, digitally signed **Python 3.14.2 Windows embeddable binaries** from Python.org (`runtime/python.exe` and `runtime/pythonw.exe`).
- All mod code and the setup UI live as plain `.py` files under `src/`, started by `AutoRoad-Setup.bat` and `AutoRoad-Record-Log.bat`.
- No original RoadCraft files are included; everything is patched locally from your own Steam install.
- Everything runs offline with no telemetry. Exported diagnostics `.zip` files strip Windows usernames (`<user>`) and SteamIDs (`<steam>`), skip save files, and only log crash metadata instead of attaching raw dumps.

## Bug reports

If you hit a bug, desync, or crash (especially in 3–4 player co-op):
1. Reproduce it with **Record Game Log**, or click **Export Diagnostics** right after.
2. Open a report at [GitHub Issues](https://github.com/FMlag/RoadCraft-AutoRoad/issues) using the Bug Report form.
3. Drag the `AutoRoad-*.zip` from your Desktop into the issue, and mention whether any new `.ssldmp` crash files appeared.

## License

- **AutoRoad** © 2026 **FMlag**, licensed under **CC BY-NC-SA 4.0** ([LICENSE](LICENSE)). Commercial use, paid resale, paywalled redistribution, and commercial bundling are not allowed.
- The bundled **Python 3.14.2 Windows Embeddable Package** is licensed under the **Python Software Foundation License Version 2 (PSF-2.0)** ([THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt)).
- *RoadCraft* is a trademark of Saber Interactive / Focus Entertainment. This is an unofficial, non-commercial fan mod.
