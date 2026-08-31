# Makera Studio on Linux (Wine) — setup, fixes, and an AI-drivable rig

Everything needed to run [Makera Studio](https://www.makera.com/pages/software)
(the Windows-only CAD/CAM app for the Carvera / Carvera Z1 CNC) on Linux under
Wine — including the pieces that make it drivable by an AI agent (Claude Code)
through a nested X display.

Full write-up: *Wine, a Nested X Server, and a Robot Machinist: CNC Coin CAM on
Linux* on [The Left Hand Scientist](https://ljames.dev).

## What's here

| Path | What it is |
|---|---|
| `setup.sh` | One-shot provisioning: WineHQ stable, OpenCL ICD registration, all driving dependencies (Xephyr, openbox, xdotool, imagemagick, ffmpeg, sqlite3…) |
| `bin/makera-studio` | Launcher for the host display: dedicated Wine prefix, mandatory `WINEDLLOVERRIDES="opencl=b"`, URL-open shim, login-callback watcher |
| `bin/makera-studio-nested` | Launcher for a nested Xephyr display (`:7` @ 192 DPI) — one window on your desktop, deterministic synthetic input for automation, no fighting over the mouse |
| `bin/xdg-open-shim` | Logs every URL the app opens and forwards to the real opener (install as `xdg-open` early in `PATH`) |
| `bin/callback-watcher` | Forwards `makera-studio://` login callbacks (written by the host browser handler) to the app's single-instance socket |
| `bin/mkdrive` | xdotool driving primitives for the host-display case (legacy; prefer the nested display) |
| `host-setup/` | Run `install.sh` on the host: registers the `makera-studio://` URL scheme so browser login round-trips into the app (container or not) |
| `.claude/skills/makera-drive/SKILL.md` | The Claude Code skill: the full operating manual for driving the app — launch procedure, click/dialog quirks, the SQLite tool library, custom tools, simulation video capture |

## The three fixes that matter

1. **OpenCL** — the Devices tab exits silently without an OpenCL platform.
   Install your GPU's ICD (`/etc/OpenCL/vendors/`) and force Wine's builtin
   loader: `WINEDLLOVERRIDES="opencl=b"`.
2. **Login** — Auth0 redirects to a `makera-studio://` URL scheme your browser
   doesn't know. `host-setup/` registers a handler that relays the callback to
   the app.
3. **DPI** — set `LogPixels` to 192 in the prefix registry or file dialogs are
   unreadable on HiDPI.

Paths in these scripts assume the layout described in the skill file
(prefix at `~/Claude/wine-makera`, scripts in `~/Claude/makera`); adjust to
taste. Tested with Wine 11 (WineHQ stable) on a Debian 12 rootless Podman
container over Fedora/KDE Wayland, Makera Studio 0.1.1.0.

## License

MIT. No affiliation with Makera Inc. — these are user-community notes.
