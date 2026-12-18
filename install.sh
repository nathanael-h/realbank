#!/bin/sh
# Installs RealBank: launcher, menu entry, icon, .rbk file type, AppStream metadata.
# Usage: ./install.sh                  install for the current user (~/.local, no root needed)
#        ./install.sh --remove         uninstall it
#        PREFIX=/app ./install.sh      install into a prefix (Flatpak, Snap, distribution packages)
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
ID=fr.isidorus.RealBank
if [ -n "$PREFIX" ]; then
    BIN="$PREFIX/bin"; SHARE="$PREFIX/share"
else
    BIN="$HOME/.local/bin"; SHARE="${XDG_DATA_HOME:-$HOME/.local/share}"
fi
if [ "$1" = "--remove" ]; then
    rm -f "$BIN/realbank" "$SHARE/applications/$ID.desktop" "$SHARE/icons/hicolor/scalable/apps/$ID.svg" \
          "$SHARE/mime/packages/$ID.xml" "$SHARE/metainfo/$ID.metainfo.xml"
    rm -rf "$SHARE/realbank"
else
    python3 -c 'import gi; gi.require_version("Gtk", "4.0"); gi.require_foreign("cairo"); from gi.repository import Gtk' \
        || { echo "GTK 4 and PyGObject with Cairo support are required (Arch: pacman -S python-gobject gtk4; Debian/Ubuntu: apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0)"; exit 1; }
    mkdir -p "$BIN" "$SHARE/applications" "$SHARE/icons/hicolor/scalable/apps" "$SHARE/mime/packages" \
             "$SHARE/metainfo" "$SHARE/realbank"
    rm -rf "$SHARE/realbank/realbank" "$SHARE/realbank/docs"
    cp -r "$SRC/realbank" "$SRC/docs" "$SHARE/realbank/"
    find "$SHARE/realbank" -name __pycache__ -prune -exec rm -rf {} +
    printf '#!/bin/sh\nPYTHONPATH="%s${PYTHONPATH:+:$PYTHONPATH}" exec python3 -m realbank "$@"\n' \
        "${LAUNCHER_PATH:-$SHARE/realbank}" > "$BIN/realbank"
    chmod +x "$BIN/realbank"
    cp "$SRC/data/$ID.desktop" "$SHARE/applications/"
    cp "$SRC/data/icons/hicolor/scalable/apps/$ID.svg" "$SHARE/icons/hicolor/scalable/apps/"
    cp "$SRC/data/$ID.xml" "$SHARE/mime/packages/"
    cp "$SRC/data/$ID.metainfo.xml" "$SHARE/metainfo/"
fi
if [ -z "$PREFIX" ]; then  # packages build their own caches
    update-mime-database "$SHARE/mime" 2>/dev/null || true
    update-desktop-database "$SHARE/applications" 2>/dev/null || true
    gtk-update-icon-cache -q "$SHARE/icons/hicolor" 2>/dev/null || true
fi
echo "Done."
