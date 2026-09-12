---
name: makera-drive
description: Drive Makera Studio (Wine CAM app for the Carvera/Makera Z1) and author its .mks projects programmatically — building CAM projects and toolpaths from a spec, launching and clicking the GUI via nested Xephyr, vector import, tool library edits, simulation capture, probing and job setup. Use whenever asked to run, drive, automate or screenshot Makera Studio, create or edit projects/toolpaths/CAM operations, or work with .mks files.
---

# Makera Studio: authoring projects, and driving the GUI

Makera Studio 0.1.1.0 runs under Wine 11 (prefix `~/Claude/wine-makera`,
LogPixels=192). Never drive it on the host display — that fights the user's
mouse and the Wayland compositor eats synthetic clicks. Always use the nested
Xephyr display.

## Author the project file; click only where you must

A `.mks` is a ZIP whose `makera.prj` is plain JSON. Operations, depths, tools
and object selections are all editable text. Building toolpaths by clicking
means rubber-banding hundreds of objects and hoping the selection survives the
next click — it repeatedly does not.

So the division of labour is:

| GUI, unavoidably | script |
|---|---|
| wizard: machine, material, stock dims | every operation |
| DXF import (geometry blob can't be authored) | depths, tool assignment, contour position |
| assigning each tool once, to harvest its block | object selection, by layer name |
| **Generate Toolpath** and save | verification |

### The loop

```bash
S=.claude/skills/makera-drive/scripts

# 1. In the GUI: new project, stock setup, import every DXF layer, save as base.mks
#    (no operations). Assign each tool once in any project and save, then:
python3 $S/mks.py tools saved.mks -o tools.json

# 2. Check the import landed
python3 $S/mks.py layers base.mks          # object counts must match the DXFs

# 3. Author the jobs from a spec (see `mks.py --help` for the schema)
python3 $S/mks.py build spec.json

# 4. In the GUI: open each job, Generate Toolpath on every op, Ctrl+S

# 5. Verify what it will ACTUALLY cut
python3 $S/verify_mks.py front.mks back.mks
```

**Step 5 is not optional.** Studio shows a green tick whether or not an
operation produced any G-code. `verify_mks.py` compares objects selected against
G-code meshes produced, per operation, and is the only thing between a silent
CAM failure and finding out at the spindle.

Order matters: `gcodemeshuuidmap` is populated by Studio, so a freshly authored
file reports zero for everything. The verifier says `NOT GENERATED` for that
case rather than failing — a real failure is `N of M objects produced no G-code`.

`mks.py` is importable as a library too (`read_base`, `layer_meshes`,
`make_path`, `build`, `harvest_tools`) when a job needs computed geometry rather
than a static spec.

**Read `reference/mks-format.md`** before editing project JSON by hand, and
**`reference/cam-constraints.md`** before designing geometry — it covers the
constraints that decide what Studio can cut at all. The short version:

- **No engrave operation exists.** Contour rejects open geometry. Engraved lines
  must be closed polygons, traced out and back — double the time.
- **Zero-area closed shapes are silently dropped**, green tick and all. Give
  every stroke a 0.02 mm sliver width.
- **Depths are from the original stock top**, not the current surface. After
  facing 3 mm off, the next op starts at 3.00.
- **Chamfer = Contour On Vector on the profile line with a V-bit**, run *before*
  the profile cut.
- Drop `safeZ` to 3 mm for multi-contour engraving; the estimate reads 0.1 min
  for any multi-object op and is meaningless there.

## Dependencies

Base stack (installed by `~/Claude/makera/setup.sh` after a container rebuild):
winehq-stable, ocl-icd-libopencl1 (+ `/etc/OpenCL/vendors/nvidia.icd`), clinfo,
winbind, desktop-file-utils, xsel, xclip, libmtdev1, xdotool, x11-apps,
imagemagick. Additionally needed for driving: **xserver-xephyr, openbox, ffmpeg,
sqlite3** (`sudo apt-get install -y xserver-xephyr openbox ffmpeg sqlite3`).
Python PIL (python3-pil) is present for screenshot cropping.

## Launch

```bash
~/Claude/makera/bin/makera-studio-nested > /tmp/ms.log 2>&1 &
```

Starts Xephyr `:7` (2000x1500 @ 192 DPI — one window on the user's desktop),
openbox, the login-callback watcher, and the app at 2× scale. ALL interaction
uses `DISPLAY=:7` with ROOT coordinates taken from `import -window root shot.png`.

- Main window: title `MakeraStudio` (home) / `MakeraStudio-[<project>]`; the
  1200x1026 `MakeraStudio` window is the splash — ignore it.
- **Close cleanly with `xdotool key alt+F4`** on the activated main window.
  Force-killing raises a "Recovery Notification" on next launch that slows the
  restart, and leaves a stale single-instance lock. If you do force-kill, run
  `WINEPREFIX=~/Claude/wine-makera wineserver -k` or the next launch exits
  instantly. At the Recovery Notification click **No** — restoring the auto-save
  has crashed the app — and open the saved .mks from Recent Project Files.
- **`pkill` patterns must bracket the first letter**: `pkill -f '[M]akeraStudio.exe'`,
  `pkill -f '[X]ephyr'`. Without it the pattern matches pkill's own command line
  and kills the shell.
- Wizard settings (machine, brass, stock dims, quick-align) persist between
  projects.

## Interaction rules (hard-won)

- **Screenshot root, crop with PIL, read, then act.** UI-unchanged after a click
  usually means a hidden modal — hunt for windows named `Tip`, `Tips`,
  `Auto Assign`, `Recovery Notification` and answer them (activate + Return hits
  the default button).
- **Use `xdotool search --onlyvisible` when hunting for dialogs.** Studio
  pre-creates dozens of hidden dialog windows at startup (there are 8 "Machine
  Alarm" objects with nothing on screen). An unfiltered window list will make
  you believe input is blocked when it is not.
- **Click** = `xdotool mousemove X Y; sleep 1; xdotool click 1`. Reliable inside
  Xephyr. Verify a checkbox actually toggled by screenshot — coordinates in
  dense option rows are easy to get wrong twice.
- **Comboboxes**: click to open, then Arrow keys + Return — popup rows
  misregister mouse clicks. Screenshot the open popup first to learn option order.
- **Type into text fields**: click field → `key ctrl+a` → `type` → **Return**
  (numeric fields only commit on Return). For Wine file dialogs prefer
  `xdotool type --window <dialogid>`.
- **Never type paths** (backslash mangling): symlink files into the app dir
  (`~/Claude/wine-makera/drive_c/users/lizjames/AppData/Local/Programs/Makera Studio/`)
  and type the bare filename. File dialogs are 1320x938: name field ≈ (678,869),
  Open/Save ≈ (1131,911); filter combo (bottom-right) has a
  "Vector File(*.dxf *.svg)" entry — clicking too far right hits it by accident.
- **Import one vector file at a time**, verifying the filename field before each
  Open. Batching clicks races against the import of a large file.
- **Selecting objects for a transform**: viewport clicks and rubber-band are not
  dependable. Open **Object** panel (top-left) → **Layers** tab → right-click the
  layer row → **Select**. Only then does Move show the 2D X/Y editor bound to the
  object. (For toolpath object selection, don't select in the GUI at all —
  author the JSON.)
- **Move panel**: with a vector selected it shows X/Y only; type value + Return
  per field — moves the object's anchor to that stock coordinate (stock origin =
  bottom-left corner). Skip the "Center to Center" C2C mode — its click-to-pick
  rarely registers. Better still, bake stock coordinates into the DXF and skip
  Move entirely.
- **Hamburger menu** (top-left, next to home): New/Open/**Save Ctrl+S**/SaveAs
  Ctrl+Shift+S/Material Lib/Tool Lib.
- **Generate Toolpath must be clicked** after any tool/param change — the
  circular arrow on the button is static decoration, not a progress spinner.
- **Preview flow**: Preview → pre-flight dialog (999x714, Preview at 842,674).
  Tool number collisions raise a Tips dialog EVERY time: **Auto Assign**
  (869,884) → **Yes** (948,903). Then player appears bottom of viewport: Play ≈
  (482,1320), 20× preselected. Sim completion = two consecutive identical root
  screenshots.
- **Record sims**: `ffmpeg -nostdin -f x11grab -framerate 15 -video_size 2000x1500
  -i :7 -filter:v "crop=W:H:X:Y" -c:v libx264 -preset veryfast -pix_fmt yuv420p out.mp4`
  then `pkill -INT -f '[f]fmpeg -nostdin'` (INT finalizes the mp4; -9 corrupts it).

## Tool library = SQLite (UI dialogs are click-deaf)

`~/Claude/wine-makera/drive_c/users/lizjames/AppData/Roaming/MakeraStudio/makera_library.db`
— edit with the app CLOSED. `t_CustomCutterList`: `cutterDiameter`=SHANK (3.175),
`cutterMaxDiameter`=cutting dia, `cutterCornerRadius`=ball radius, categoryId 0=Ball
Nose, metalDuty 1; group row in `t_CustomerCutterGroup` (parentId=''); per-material
feeds in `t_CustomerCutterProperties` (copy the 13 rows from a `t_MakeraCutterProperties`
sibling). The tool appears under Custom Tools; assign to an op via the library icon
next to the op's Tool dropdown → pick group → row → **Select** button — the op's
inline dropdown only lists stock tools of the op's own category.

Note the DB schema is **not** the project-JSON tool-block schema. To get a block
for authoring, assign the tool in the GUI once, save, and harvest it with
`mks.py tools` — don't translate a DB row by hand.

## Project recipes

- **Bookmark / 2D engraving** — read `alci-birthday/README.md`. Worked example of
  the whole authoring loop: six DXF layers, two setups, facing + single-stroke
  engraving + V-bit chamfers + profile. Generator and spec in
  `alci-birthday/04-source/`.
- **Coins (3D relief)** — read `ncc-coins/README.md` first. One coin per project;
  disclite STLs; wizard order: 3-Axis Relief Carving → stock (Copper Alloys→Brass,
  63.5×60×4.76) → load STL (bare name; auto-centres at 31.75/30) → roughing
  **Ø1.5 ball** (the default 1.5 FLAT is the 67-minute trap) → finishing: Ø1.0
  ball placeholder, swap to custom `3.175*0.5*3mm Ball Nose(Metal)` (My Tools) in
  the editor; keep the wizard's 0.3mm 30° engraver as a detail pass. Face A:
  DELETE the contour stage op. Face B: delete the AUTO contour, then add the
  reeded 2D contour below.
- **Reeded/knurled edge** (coin face B final op): DXF polar sinusoid
  r(θ)=R−a+a·cos(Nθ), R=20, a=0.15, N=40 (valley curvature ≈1.67mm > Ø2 tool
  radius); generator + file at `ncc-coins/03-cam/vectors/24-reeded-contour-d40.dxf`.
  Import via Add (Vector filter), Move to 31.75/30 (layer context-menu Select
  first), then Add Toolpath → 2D Contour. Set Start 0 / **End Depth 4.20**,
  **Auto Tab ON**, Position **Outside**, tool `3.175*2*8mm Flat End(Metal)`
  (Down×2 in dropdown). Verify tab size/count against README spec (3 tabs, 1.5×1.2).
- Coin projects live at `ncc-coins/03-cam/*.mks`, symlinked into the app dir so
  Recent Files resolves: `ncc-obverse-faceA.mks`, `ncc-together-faceB.mks`.
  Before real brass: check roughing depth cap (README: 1.2mm, not 4mm) and the
  engraving pass runtime in the op parameter dialogs.
