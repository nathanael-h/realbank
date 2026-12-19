# RealBank

**RealBank is a personal bank account manager for Linux and Windows that opens and edits RealBank Mac (`.rbk`) files directly.**
RealBank Mac was a Mac OS X application by Pierre-Jean Goulier (Realworks). RealBank lets RealBank Mac users keep
managing their finances the same way on Linux or Windows: same account window, same three balances
(Banque / Engagé / Prévu), categories and budgets, scheduled transactions, internal transfers, category report.

*RealBank est un gestionnaire de comptes bancaires pour Linux et Windows qui ouvre et modifie directement les fichiers
RealBank (`.rbk`). Interface en français et en anglais.*

![Account window](docs/images/fenetre-compte.png)

## Install

[![Get it from the Snap Store](https://snapcraft.io/static/images/badges/en/snap-store-black.svg)](https://snapcraft.io/realbank)

| System | How |
|---|---|
| Linux (Snap) | `sudo snap install realbank` — [snapcraft.io/realbank](https://snapcraft.io/realbank) |
| Linux (Flatpak) | download `realbank-<version>-x86_64.flatpak` from the [latest release](https://github.com/nathanael-h/realbank/releases/latest), then `flatpak install --user realbank-*.flatpak` |
| Windows | download `RealBank-<version>-windows.zip` from the [latest release](https://github.com/nathanael-h/realbank/releases/latest), unzip it, run `RealBank\RealBank.exe` |
| Linux (from source) | see [Running](#running) |

On Windows, preferences are kept in `%APPDATA%\realbank`.

## Features

- Opens RealBank 1.8 and 2.x accounts with no conversion. The files stay readable by RealBank.
- Account window:
  - Bank / Committed / Planned balances, selection totals, running balance;
  - clearing with a tick box;
  - expandable split transactions, notes and attachments.
- Transaction entry:
  - predefined transactions and label tags (`<M>`, `<A-1>`, `<?>`…);
  - label history;
  - automatic cheque numbers;
  - splits;
  - internal transfers, with the mirror transaction kept in step in the other account.
- Configuration: categories with budgets and colours, category groups, payment modes, chequebooks, cards, predefined and scheduled transactions. Missed occurrences are caught up when an account opens, after confirmation.
- Multi-criteria search and saved searches.
- Category report: month × category table coloured against the budget; bar chart, pie chart and balance curve.
- Bank statements:
  - import from OFX, QIF and CSV;
  - automatic clearing with a statement;
  - CSV export.
- Printing: account, selection, bank details (RIB), cheque deposit slip.
- Utilities: bulk change, renaming, duplicates, balance corrections, currency conversion, forecasts, card check, purge with archive, file check.
- Global window "My accounts" with a consolidated report.
- French and English interface.

## Running

RealBank needs Python ≥ 3.10, GTK 4 and PyGObject (Arch: `pacman -S python-gobject gtk4`;
Debian/Ubuntu: `apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0`; Fedora: `dnf install python3-gobject gtk4`).

```sh
python3 -m realbank                 # from this folder
./install.sh                         # installs for your user: command, menu entry, icon, .rbk file type
./install.sh --remove                # uninstalls (accounts and preferences are kept)
```

## Building and releasing

The [Build workflow](.github/workflows/build.yml) runs the tests on Linux and on a Windows desktop, then builds the
packages (downloadable from each run's artifacts):

| Package | Built from |
|---|---|
| Snap | `snap/snapcraft.yaml` (core24, GNOME extension) |
| Flatpak | `fr.isidorus.RealBank.yml` (GNOME 51 runtime) |
| Windows zip | `packaging/windows/realbank.spec` (MSYS2 + PyInstaller) |

**Release.** Bump `__version__` in `realbank/__init__.py` (and add a `<release>` to
`data/fr.isidorus.RealBank.metainfo.xml`), commit, then:

```sh
git tag v1.0.1 && git push origin main v1.0.1
```

The tag publishes the snap to the Snap Store `stable` channel and creates the
[GitHub release](https://github.com/nathanael-h/realbank/releases) with the Flatpak and Windows packages attached
and notes listing the commits since the previous tag (`packaging/release-notes.sh`). Every push to `main` publishes
the snap to the `edge` channel.

**Snap Store access** (done once; the workflow skips publishing while the secret is missing):

```sh
snapcraft register realbank
# to a file: with "-", snapcraft wraps the credentials in explanatory text
snapcraft export-login --snaps=realbank --acls package_access,package_push,package_update,package_release creds.txt
gh secret set SNAPCRAFT_STORE_CREDENTIALS < creds.txt && rm creds.txt
```

## Documentation

- [Manuel de l'utilisateur (français)](docs/manuel-utilisateur.md)
- [User manual (English)](docs/user-manual.md)
- [The `.rbk` file format](docs/FORMAT.md): what was learned from the RealBank 2.3.2 binary and from RealBank 1.8 files.

## Tests

```sh
python3 -m unittest discover -s tests -t .
```

The suite covers four areas:

- the file format, checked against real RealBank files, including the balances RealBank displays;
- transfers between two accounts, scheduled transactions, search, the category report, statements and utilities;
- the completeness of the English translation;
- a headless smoke test of every window. It runs on a private Broadway display and needs `gtk4-broadwayd`.

## Layout

| Path | Contents |
|---|---|
| `realbank/rbk.py` | Reading and writing `.rbk` files (SQLite) |
| `realbank/account.py` | An open account: transactions, transfers, scheduled transactions, utilities |
| `realbank/logic.py` | Balances, label tags, scheduling, search, category report, RIB/IBAN |
| `realbank/statements.py` | OFX / QIF / CSV parsing, automatic clearing, CSV export |
| `realbank/settings.py` | Preferences (`~/.config/realbank/settings.json`) |
| `realbank/i18n.py`, `realbank/en.py` | French / English interface |
| `realbank/ui/` | GTK 4 interface |

## Licence and credits

RealBank is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any
later version. See [LICENSE](LICENSE).

- RealBank Mac was written by Pierre-Jean Goulier (Realworks). RealBank is an independent reimplementation and contains none of RealBank Mac's code or resources.
- The documentation of the `.rbk` format and the test account files come from [MacBanque](https://github.com/jyleseigneur/MacBanque) (GPLv3), a RealBank clone for macOS.
