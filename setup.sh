#!/bin/bash
# Re-provision the container for Makera Studio + Carvera Controller after a rebuild.
# The Wine prefix (~/Claude/wine-makera), this script, and the launchers live on
# persistent host mounts; everything apt-installed does not. Run this once after
# any container rebuild — it is idempotent.
set -euo pipefail

MAKERA_DIR="$HOME/Claude/makera"

# --- WineHQ stable (Debian 12's wine 8.0 is too old) ---
sudo dpkg --add-architecture i386
sudo mkdir -pm755 /etc/apt/keyrings
sudo wget -q -O /etc/apt/keyrings/winehq-archive.key https://dl.winehq.org/wine-builds/winehq.key
sudo wget -q -NP /etc/apt/sources.list.d/ https://dl.winehq.org/wine-builds/debian/dists/bookworm/winehq-bookworm.sources
sudo apt-get update -qq
sudo apt-get install -y --install-recommends winehq-stable ocl-icd-libopencl1 clinfo winbind \
  desktop-file-utils xsel xclip libmtdev1 xdotool x11-apps imagemagick \
  xserver-xephyr openbox ffmpeg sqlite3

# --- OpenCL: register the NVIDIA driver injected by CDI ---
sudo mkdir -p /etc/OpenCL/vendors
echo 'libnvidia-opencl.so.1' | sudo tee /etc/OpenCL/vendors/nvidia.icd >/dev/null
clinfo -l   # must list the NVIDIA platform

# --- Launcher + desktop entries (symlinks into container-layer dirs) ---
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
chmod +x "$MAKERA_DIR/makera-studio"
ln -sf "$MAKERA_DIR/makera-studio" "$HOME/.local/bin/makera-studio"
ln -sf "$MAKERA_DIR/makera-studio.desktop" "$HOME/.local/share/applications/makera-studio.desktop"
ln -sf "$MAKERA_DIR/makera-studio-url-handler.desktop" "$HOME/.local/share/applications/makera-studio-url-handler.desktop"
update-desktop-database "$HOME/.local/share/applications" || true
xdg-mime default makera-studio-url-handler.desktop x-scheme-handler/makera-studio || true

# --- Carvera Controller (native Linux) ---
if [ -d "$MAKERA_DIR/carvera-controller" ]; then
  ln -sf "$MAKERA_DIR/carvera-controller/CarveraController" "$HOME/.local/bin/carvera-controller" 2>/dev/null || true
fi

# Optional HiDPI fix for Wine's file dialogs (Qt windows scale on their own).
# Uncomment for a 2x display; use 144 for 1.5x:
# export WINEPREFIX="$HOME/Claude/wine-makera"
# wine reg add "HKCU\\Control Panel\\Desktop" /v LogPixels /t REG_DWORD /d 192 /f
# wine reg add "HKLM\\System\\CurrentControlSet\\Hardware Profiles\\Current\\Software\\Fonts" /v LogPixels /t REG_DWORD /d 192 /f

echo "Done. Launch with: makera-studio  (CAM)  or  carvera-controller  (machine control)"
