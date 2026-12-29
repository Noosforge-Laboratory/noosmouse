#!/bin/sh
# Installs noosmouse for the current user. No root needed. Run with --remove to take it away again.
set -eu
id=noosmouse@noosforge
to="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$id"
if [ "${1:-}" = --remove ]; then
    gnome-extensions disable "$id" 2>/dev/null || true
    rm -rf "$to"
    echo "noosmouse is removed."
    exit
fi
python3 -c 'import gi; gi.require_version("Atspi", "2.0")' 2>/dev/null ||
    echo "Labels (A) need AT-SPI for Python. On Ubuntu: sudo apt install python3-gi gir1.2-atspi-2.0"
mkdir -p "$to"
cp "$(dirname "$0")/$id"/* "$to/"
if gnome-extensions enable "$id" 2>/dev/null; then
    echo "Installed. After an update, log out and in again to load the new version."
else
    echo "Installed. Log out and in again, then run: gnome-extensions enable $id"
fi
