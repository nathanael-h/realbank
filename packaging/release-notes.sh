#!/bin/sh
# Release notes of a tag: download links, then the commits since the previous tag.
# Usage: packaging/release-notes.sh v1.0.1
set -e
TAG=$1
V=${TAG#v}
PREV=$(git describe --tags --abbrev=0 "$TAG^" 2>/dev/null || true)
URL=https://github.com/nathanael-h/realbank/releases/download/$TAG
cat <<NOTES
## Installer / Install

| | |
|---|---|
| **Linux – Snap Store** | [snapcraft.io/realbank](https://snapcraft.io/realbank) · \`sudo snap install realbank\` |
| **Linux – Flatpak** | [realbank-$V-x86_64.flatpak]($URL/realbank-$V-x86_64.flatpak) · \`flatpak install --user realbank-$V-x86_64.flatpak\` |
| **Windows** | [RealBank-$V-windows.zip]($URL/RealBank-$V-windows.zip) · unzip, run \`RealBank\\RealBank.exe\` |
| **Linux – from source** | \`./install.sh\` ([README](https://github.com/nathanael-h/realbank#running)) |

## Changements / Changes${PREV:+ since $PREV}

NOTES
git log --no-merges --reverse --format='- %s' ${PREV:+$PREV..}"$TAG"
