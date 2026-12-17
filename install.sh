#!/bin/sh
# Installs LinBanque for the current user (no root needed): launcher, menu entry, icon, .rbk file type.
# Usage: ./install.sh            install
#        ./install.sh --remove   uninstall
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
BIN="$HOME/.local/bin"
SHARE="${XDG_DATA_HOME:-$HOME/.local/share}"
if [ "$1" = "--remove" ]; then
    rm -f "$BIN/linbanque" "$SHARE/applications/fr.linbanque.LinBanque.desktop" \
          "$SHARE/icons/hicolor/scalable/apps/linbanque.svg" "$SHARE/mime/packages/linbanque-mime.xml"
    rm -rf "$SHARE/linbanque"
else
    python3 -c 'import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk' \
        || { echo "GTK 4 and PyGObject are required (Arch: pacman -S python-gobject gtk4; Debian/Ubuntu: apt install python3-gi gir1.2-gtk-4.0)"; exit 1; }
    mkdir -p "$BIN" "$SHARE/applications" "$SHARE/icons/hicolor/scalable/apps" "$SHARE/mime/packages" "$SHARE/linbanque"
    rm -rf "$SHARE/linbanque/linbanque" "$SHARE/linbanque/docs"
    cp -r "$SRC/linbanque" "$SRC/docs" "$SHARE/linbanque/"
    find "$SHARE/linbanque" -name __pycache__ -prune -exec rm -rf {} +
    printf '#!/bin/sh\nPYTHONPATH="%s${PYTHONPATH:+:$PYTHONPATH}" exec python3 -m linbanque "$@"\n' "$SHARE/linbanque" > "$BIN/linbanque"
    chmod +x "$BIN/linbanque"
    cp "$SRC/data/fr.linbanque.LinBanque.desktop" "$SHARE/applications/"
    cp "$SRC/data/icons/hicolor/scalable/apps/linbanque.svg" "$SHARE/icons/hicolor/scalable/apps/"
    cp "$SRC/data/linbanque-mime.xml" "$SHARE/mime/packages/"
fi
update-mime-database "$SHARE/mime" 2>/dev/null || true
update-desktop-database "$SHARE/applications" 2>/dev/null || true
gtk-update-icon-cache -q "$SHARE/icons/hicolor" 2>/dev/null || true
echo "Done."
