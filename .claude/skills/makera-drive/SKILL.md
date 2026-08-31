---
name: makera-drive
description: Drive Makera Studio (Wine CAM app for the Carvera Z1) via the nested Xephyr display — launching, clicking, dialogs, vector import, tool library edits, contour/tab setup, simulation capture. Use whenever asked to run, drive, automate, or screenshot Makera Studio, edit its projects/toolpaths, or work with .mks files.
---

# Driving Makera Studio under Wine

Makera Studio 0.1.1.0 runs under Wine 11 (prefix `~/Claude/wine-makera`, LogPixels=192).
Never drive it on the host display — that fights the user's mouse and the Wayland
compositor eats synthetic clicks. Always use the nested Xephyr display.

## Dependencies

Base stack (installed by `~/Claude/makera/setup.sh` after a container rebuild):
winehq-stable, ocl-icd-libopencl1 (+ `/etc/OpenCL/vendors/nvidia.icd`), clinfo, winbind,
desktop-file-utils, xsel, xclip, libmtdev1, xdotool, x11-apps, imagemagick.
Additionally needed for driving: **xserver-xephyr, openbox, ffmpeg, sqlite3**
(`sudo apt-get install -y xserver-xephyr openbox ffmpeg sqlite3`).
Python PIL (python3-pil) is present for screenshot cropping.

## Launch

```bash
~/Claude/makera/bin/makera-studio-nested > /tmp/ms.log 2>&1 &
```

Starts Xephyr `:7` (2000x1500 @ 192 DPI — one window on the user's desktop), openbox,
the login-callback watcher, and the app at 2× scale. ALL interaction uses `DISPLAY=:7`
with ROOT coordinates taken from `import -window root shot.png`.

- Main window: title `MakeraStudio` (home) / `MakeraStudio-[<project>]`; the 1200x1026
  `MakeraStudio` window is the splash — ignore it.
- "Recovery Notification" after an unclean exit: click **No** (restoring the auto-save
  has crashed the app) and open the saved .mks from Recent Project Files instead.
- Close cleanly: activate main window, `xdotool key alt+F4` — avoids the recovery
  dialog AND the stale single-instance lock. After force-killing, always
  `WINEPREFIX=~/Claude/wine-makera wineserver -k` or the next launch exits instantly.
- Wizard settings (machine, brass, stock dims, quick-align) persist between projects.

## Interaction rules (hard-won)

- **Screenshot root, crop with PIL, read, then act.** UI-unchanged after a click means
  a hidden modal is blocking — hunt for windows named `Tip`, `Tips`, `Auto Assign`,
  `Recovery Notification` and answer them (activate + Return hits the default button).
- **Click** = `xdotool mousemove X Y; sleep 1; xdotool click 1`. Reliable inside Xephyr.
- **Comboboxes**: click to open, then Arrow keys + Return — popup rows misregister
  mouse clicks. Screenshot the open popup first to learn option order.
- **Type into text fields**: click field → `key ctrl+a` → `type` → **Return** (numeric
  fields only commit on Return). For Wine file dialogs prefer
  `xdotool type --window <dialogid>`.
- **Never type paths** (backslash mangling): symlink files into the app dir
  (`~/Claude/wine-makera/drive_c/users/lizjames/AppData/Local/Programs/Makera Studio/`)
  and type the bare filename. File dialogs are 1320x938: name field ≈ (678,869),
  Open/Save ≈ (1131,911); filter combo (bottom-right) has a "Vector File(*.dxf *.svg)"
  entry — clicking too far right hits it by accident.
- **Selecting objects for transforms**: viewport clicks and rubber-band DON'T select.
  Open **Object** panel (top-left) → **Layers** tab → right-click the layer row →
  **Select** from the context menu (Select/Active/Show/Hide/Rename/Delete/Insert).
  Only then does Move show the 2D X/Y editor bound to the object.
- **Move panel**: with a vector selected it shows X/Y only; type value + Return per
  field — moves the object's anchor to that stock coordinate (stock origin =
  bottom-left corner; coin centre = 31.75, 30 on the 63.5×60 blank). Skip the
  "Center to Center" C2C mode — its click-to-pick rarely registers.
- **Hamburger menu** (top-left, next to home): New/Open/**Save Ctrl+S**/SaveAs
  Ctrl+Shift+S/Material Lib/Tool Lib.
- **Generate Toolpath must be clicked** after any tool/param change — the circular
  arrow on the button is static decoration, not a progress spinner.
- **Preview flow**: Preview → pre-flight dialog (999x714, Preview at 842,674). Tool
  number collisions raise a Tips dialog EVERY time: **Auto Assign** (869,884) →
  **Yes** (948,903). Then player appears bottom of viewport: Play ≈ (482,1320), 20×
  preselected. Sim completion = two consecutive identical root screenshots.
- **Record sims**: `ffmpeg -nostdin -f x11grab -framerate 15 -video_size 2000x1500
  -i :7 -filter:v "crop=W:H:X:Y" -c:v libx264 -preset veryfast -pix_fmt yuv420p out.mp4`
  then `pkill -INT -f 'ffmpeg -nostdin'` (INT finalizes the mp4; -9 corrupts it).

## Tool library = SQLite (UI dialogs are click-deaf)

`~/Claude/wine-makera/drive_c/users/lizjames/AppData/Roaming/MakeraStudio/makera_library.db`
— edit with the app CLOSED. `t_CustomCutterList`: `cutterDiameter`=SHANK (3.175),
`cutterMaxDiameter`=cutting dia, `cutterCornerRadius`=ball radius, categoryId 0=Ball
Nose, metalDuty 1; group row in `t_CustomerCutterGroup` (parentId=''); per-material
feeds in `t_CustomerCutterProperties` (copy the 13 rows from a `t_MakeraCutterProperties`
sibling). The tool appears under Custom Tools; assign to an op via the library icon
next to the op's Tool dropdown → pick group → row → **Select** button — the op's inline
dropdown only lists stock tools of the op's own category.

## CAM recipes for the coin projects

- Read `ncc-coins/README.md` first. One coin per project; disclite STLs; wizard order:
  3-Axis Relief Carving → stock (Copper Alloys→Brass, 63.5×60×4.76) → load STL (bare
  name; auto-centres at 31.75/30) → roughing **Ø1.5 ball** (default 1.5 FLAT is the
  67-minute trap) → finishing: Ø1.0 ball placeholder, swap to custom
  `3.175*0.5*3mm Ball Nose(Metal)` (My Tools) in the editor; keep the wizard's 0.3mm
  30° engraver as a detail pass. Face A: DELETE the contour stage op. Face B: delete
  the AUTO contour, then add the reeded 2D contour (below).
- **Reeded/knurled edge** (face B final op): DXF polar sinusoid
  r(θ)=R−a+a·cos(Nθ), R=20, a=0.15, N=40 (valley curvature ≈1.67mm > Ø2 tool radius);
  generator + file at `ncc-coins/03-cam/vectors/24-reeded-contour-d40.dxf`. Import via
  Add (Vector filter), Move to 31.75/30 (layer context-menu Select first), then
  Add Toolpath → 2D Contour: picks up the selected vector automatically. Set Start 0 /
  **End Depth 4.20**, **Auto Tab ON**, Position **Outside**, tool
  **3.175*2*8mm Flat End(Metal)** (Down×2 in dropdown). Verify tab size/count in the op
  params (sliders icon) against README spec (3 tabs, 1.5×1.2).
- Projects live at `ncc-coins/03-cam/*.mks`, symlinked into the app dir so Recent
  Files resolves: `ncc-obverse-faceA.mks`, `ncc-together-faceB.mks`.
- Before real brass: check roughing depth cap (README: 1.2mm, not 4mm) and the
  engraving pass runtime in the op parameter dialogs.
