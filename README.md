**English** | [简体中文](README.zh-CN.md)

# AutoRoad for RoadCraft (`v1.0.0-beta`)

Plan, manage, and automatically build custom asphalt roads anywhere on the map directly inside **RoadCraft** — integrated into a native 5th map tab (**Road Planning**), complete with smart dirt-road routing, an automated 4-role construction crew, in-place stuck-truck rescue, and experimental co-op support.

> [!WARNING]
> **Public Beta & Testing Notice (`v1.0.0-beta`)**
> - This is an early **public beta** release and test coverage is not yet exhaustive.
> - The core **single-player** workflow has been verified in-game end-to-end.
> - **Co-op multiplayer has currently been live-tested with 2 players only.** 3–4 player sessions and extended multiplayer edge cases still need community testing and feedback.
> - **Always back up your campaign saves** before installing or switching modes.
> - If you run into any bug, desync, or crash, please export a Desktop diagnostics `.zip` via `AutoRoad-Setup.bat` and submit a report at **[GitHub Issues](https://github.com/FMlag/RoadCraft-AutoRoad/issues)**.

---

## Screenshots

| Native 5th Map Tab — **Road Planning** | **Player Roads (`1/2`)** List & **In-Place Rescue** |
| :---: | :---: |
| ![Road Planning Tab](docs/images/01-plan-road-panel.jpg) | ![Player Roads & Rescue](docs/images/02-player-roads-rescue.jpg) |
| *Native 5th map tab with Auto Crew, Difficulty, Follow Dirt Roads, and Gather Missing Trucks controls.* | *Paginated `8 + 7` custom road manager (up to 15 roads/map) with Dispatch Details, In-Place Rescue, and Cancel Road.* |

| Native **Infrastructure Details** Integration | Completed Custom Asphalt Road |
| :---: | :---: |
| ![Native Dispatch Details](docs/images/03-native-dispatch-details.jpg) | ![Finished Asphalt Road](docs/images/04-finished-asphalt-road.jpg) |
| *AutoRoad projects open directly in RoadCraft's native Infrastructure Details view with live stage progress and vehicle list.* | *Curved asphalt road paved end-to-end by the automated 4-role crew without leaving the map.* |

| Ground-Hugging Wireframe & Work-Zone Warning | Long Curved Dirt-Road Routing (`629 m / 24 segments`) |
| :---: | :---: |
| ![Work-Zone Wireframe Warning](docs/images/05-work-zone-wireframe-warning.jpg) | ![Long Curved Route 629m](docs/images/06-long-curved-route-629m.jpg) |
| *Live ground-hugging route preview, endpoint work-zone boxes, sand/trip estimate, and persistent terrain-warning wireframe.* | *Smart dirt-road-following pathfinder smoothly hugs existing roads and bridges up to `1,200 m / 32 segments`.* |

| Submission Confirmation & **Gather Missing Trucks** |
| :---: |
| ![Submitted Banner & Gathering](docs/images/07-submitted-banner-gathering.jpg) |
| *Native confirmation banner after submitting Road 2 while **Gather Missing Trucks** mobilizes missing crew vehicles (`[ Gathering ]`).* |

---

## Key Features

- **Native 5th Map Tab (`Road Planning`)**: Adds a dedicated **Road Planning** tab directly alongside *Infrastructure*, *Objectives*, *Vehicles*, and *Bridges*, keeping your custom roads neatly separated from stock campaign roads.
- **Smart Dirt-Road Routing (Up to `1,200 m` / `32` Segments)**: Left-click to place or drag waypoints, right-click to undo/delete, and double-click to submit. When *Follow Dirt Roads* is enabled, routes snap naturally along existing dirt tracks and bridges while displaying live length, segment count, estimated sand tonnage, and dump-truck trip count.
- **Automatic `19.5 m` Endpoint Leveling & Persistent Wireframe Warnings**: If a start or end work zone lands on a cliff, steep slope, or deep water, AutoRoad automatically nudges the endpoint within a `19.5 m` radius onto nearby flat ground (without polluting undo history). When no flat spot exists nearby, a persistent ground-hugging wireframe warning remains visible throughout planning.
- **Up to `15` Custom Roads per Map (`8 + 7` Two-Page List)**: Manage active custom roads in a clean two-page **Player Roads** view (`1/2` and `2/2`) with status labels (*Pending Sand*, *Pending Asphalt*, *Pending Rolling*), native dispatch details, and 3-click cancellation protection.
- **Automated 4-Role Construction Crew & `Gather Missing Trucks`**: Coordinates all 4 road-building roles (**Dump Truck / Sand**, **Dozer**, **Asphalt Paver**, **Asphalt Roller**) across stages automatically in parallel. The host/single-player **Gather Missing Trucks (`Gather`)** action teleports missing crew vehicles to the work zone and reports per-role status if a vehicle is missing, busy, unsupported, or blocked by steep terrain.
- **In-Place Rescue / Takeover for All 4 Vehicle Roles**: If any AI construction truck gets stuck on terrain or an obstacle, click **In-Place Rescue** in *Player Roads* to release it right where it sits, drive it past the obstacle manually, park facing the construction direction, exit the vehicle, and click **Hand Over to AI** to resume construction mid-route.
- **Normal & Easy Difficulty + Manual Sand Refill**: Switch difficulty in-game at any time. **Normal** uses regular manual logistics; **Easy** enables automatic vehicle delivery and remote sand refill for active dump trucks. Manual dispatch and manual sand-refill workflows are also supported.
- **13-Map Co-op Enhanced Mode & 3 Host Permissions** *(Experimental — 2P Tested)*: Supports campaign Maps `02–14` in co-op (Map `01` tutorial stays single-player). The host controls three live room-wide toggles directly in the *Road Planning* tab:
  1. **Member Planning** — allow clients to draw and submit roads (validated and numbered by the host)
  2. **Member Difficulty Toggle** — allow clients to switch room construction difficulty
  3. **Member In-Place Rescue** — allow clients to release and hand back stuck crew trucks
- **Normal & Free Construction Modes**: Optional **Free Construction** (single-player only) lifts terrain protection restrictions across all 14 campaign maps.
- **Bilingual UI (`English` / `简体中文`)**: Choose your language right at the top of `AutoRoad-Setup.bat`; both the setup GUI and the in-game AutoRoad UI follow your selection.
- **Automatic Stock Backup & One-Click Restore**: Original game files are backed up and verified automatically before patching, and **Restore Stock** backs up your current saves before restoring untouched stock files.

---

## Zero Custom `.exe` · Security & Privacy Transparency

AutoRoad is packaged specifically for maximum auditability and zero antivirus guesswork:

- **Zero Custom Unsigned `.exe` Files**: `AutoRoad-v1.0.0-beta-Portable.zip` contains **no custom-compiled executables**. The only `.exe` files inside the archive are the **unmodified, officially digitally signed Python 3.14.2 Windows embeddable binaries** (`AutoRoad/runtime/python.exe` and `AutoRoad/runtime/pythonw.exe`) from Python.org (see [THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt)).
- **100% Plain-Text Source Code**: All mod logic, patching scripts, and the native Win32 setup GUI live as readable `.py` files under `AutoRoad/src/`, launched by two tiny plain-text batch scripts (`AutoRoad-Setup.bat` and `AutoRoad-Record-Log.bat`). You can inspect every line before running anything.
- **Zero Vanilla Game Files Distributed**: Neither this repository nor any release archive contains a single byte of copyrighted RoadCraft assets. At install time, AutoRoad reads your own legally owned Steam installation locally and patches it on your machine.
- **100% Offline — Zero Telemetry**: AutoRoad makes **no network connections**, sends **no analytics or telemetry**, and installs **no background services or drivers**.
- **Privacy-Redacted Diagnostics**: Exporting a diagnostics `.zip` automatically redacts Windows usernames (`<user>`) and SteamIDs (`<steam>`), never packages your campaign save files, and only summarizes crash metadata instead of attaching large raw dumps.

---

## Compatibility & Important Notes

- **Supported Platform & Build**: Windows 64-bit, Steam version of **RoadCraft Build `27055285`** only.
  - AutoRoad verifies the Steam build manifest before installing and at startup. If RoadCraft updates to a newer build, AutoRoad automatically refuses to write (and disables itself while backing up saves) to protect your campaign from corruption. Do **not** bypass the build check.
- **Modified Game Files & Mod Conflicts**:
  - Standard installation patches **`default_ssl.pak`**.
  - Enabling **Free Construction** (single-player only) additionally patches **`default_other.pak`**.
  - **Not compatible** with other script mods that modify `default_ssl.pak` (or `default_other.pak` if using Free Construction).
- **Co-op Requirements**:
  - All players in a co-op session **must** use the exact same AutoRoad version, map selection (`All 14 Maps` covers Maps `02–14` in co-op), and custom road names.
  - Co-op does **not** support Free Construction or Map `01` (*Storm Preparation*).
- **Save Backup, Uninstall & Downgrade Rules**:
  - **Back up your saves** before your first install or before enabling Free Construction.
  - Before **first install** or **Restore Stock**, stop all AutoRoad construction vehicles, save your campaign, exit RoadCraft completely, and wait for Steam Cloud sync to finish.
  - **Free Construction terrain edits are permanent in your save**: restoring stock game files removes the mod, but will **not** revert terrain changes already saved into your campaign.
  - **Roads 9–15 downgrade notice**: Custom roads `9–15` will **not** be restored if you downgrade to an older 8-road version or revert to stock game files.

---

## Quick Start

1. **Download & Extract**: Download `AutoRoad-v1.0.0-beta-Portable.zip` and extract the **entire** archive to any folder (e.g., `D:\Mods\AutoRoad\`). Do not run the `.bat` files from inside the ZIP preview window.
2. **Close the Game**: Exit RoadCraft (and any editor) and wait for Steam Cloud sync to finish.
3. **Launch the Setup GUI**: Double-click **`AutoRoad-Setup.bat`**.
4. **Select Language**: Pick **English** or **简体中文** in the top-right language dropdown.
5. **Choose an Action**:
   - **Install or Upgrade**: Pick **All 14 Maps (Recommended)** (or a single map), choose **Single-player** or **Co-op Experimental (2P tested)**, pick your default crew/difficulty preset, and click **Run**. *(Optional: click **Edit Road Names...** to customize up to 15 road names, then re-install.)*
   - **Record Game Log**: Click **Run** (or double-click **`AutoRoad-Record-Log.bat`**), then start RoadCraft normally from Steam. After you exit the game, a redacted diagnostics `.zip` is automatically saved to your Desktop.
   - **Export Diagnostics**: Generates a redacted diagnostics `.zip` on your Desktop at any time for bug reports.
   - **Restore Stock**: Stop AutoRoad trucks, save, exit RoadCraft, then select **Restore Stock** and click **Run** to back up saves and restore the original untouched game files.

### Portable Archive Layout

```text
AutoRoad/
├── AutoRoad-Setup.bat          # Bilingual Win32 GUI installer & diagnostics launcher
├── AutoRoad-Record-Log.bat     # Direct game-log recorder + auto diagnostics export
├── LICENSE                     # CC BY-NC-SA 4.0 license
├── THIRD-PARTY-LICENSES.txt    # PSF License Version 2 (official Python 3.14.2 runtime)
├── README.md                   # English documentation
├── README.zh-CN.md             # Simplified Chinese documentation
├── runtime/                    # Unmodified official signed Python 3.14.2 embeddable runtime
└── src/                        # Plain-text, auditable Python source modules
```

---

## Reporting Issues & Contributing Feedback

Because `v1.0.0-beta` is a public beta — especially for 3–4 player co-op — detailed reports are hugely appreciated:

1. Reproduce the issue using **Record Game Log** (or run **Export Diagnostics** right after).
2. Open a new report at **[GitHub Issues](https://github.com/FMlag/RoadCraft-AutoRoad/issues)** using the **Bug Report** form.
3. Drag and drop the generated Desktop `AutoRoad-*.zip` diagnostics file into the issue, and note if any new `.ssldmp` crash dumps appeared.

---

## License & Third-Party Notices

- **AutoRoad** is copyright © 2026 **FMlag** and licensed under the **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (`CC BY-NC-SA 4.0`)** license. See [LICENSE](LICENSE) for the full legal text.
  - **Strictly Non-Commercial**: Commercial use, paid resale, paywalled redistribution, or paid bundling of this mod or derivative works is strictly prohibited.
  - Official source repository: `https://github.com/FMlag/RoadCraft-AutoRoad`
- **Bundled Runtime**: Portable release packages include the unmodified, officially signed **Python 3.14.2 Windows Embeddable Package**, licensed under the **Python Software Foundation License Version 2 (PSF-2.0)**. See [THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt) for full details.
- *RoadCraft* is a trademark of Saber Interactive / Focus Entertainment. AutoRoad is an independent, unofficial, non-commercial fan modification.
