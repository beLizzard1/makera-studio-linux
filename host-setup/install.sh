#!/bin/bash
# Run this ON THE HOST (Fedora), once. Registers a makera-studio:// URL handler
# so Firefox can hand the Auth0 login callback back to Makera Studio in the
# container (via the shared ~/Claude folder).
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
install -m755 "$D/makera-studio-host-handler" "$HOME/.local/bin/makera-studio-host-handler"
sed "s|__HOME__|$HOME|" "$D/makera-studio-handler.desktop" \
  > "$HOME/.local/share/applications/makera-studio-handler.desktop"
update-desktop-database "$HOME/.local/share/applications"
# gio writes mimeapps.list directly; KDE's xdg-mime needs qtpaths, often absent
if command -v gio >/dev/null; then
  gio mime x-scheme-handler/makera-studio makera-studio-handler.desktop
else
  xdg-mime default makera-studio-handler.desktop x-scheme-handler/makera-studio
fi
echo "Host handler installed. Firefox will now offer 'Makera Studio (login callback)' for makera-studio:// links."
