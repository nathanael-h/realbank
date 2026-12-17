# LinBanque

**LinBanque is a personal bank account manager for Linux that opens and edits RealBank (`.rbk`) files directly.**
RealBank was a Mac OS X application by Pierre-Jean Goulier (Realworks). LinBanque lets RealBank users keep
managing their finances the same way on Linux: same account window, same three balances
(Banque / Engagé / Prévu), categories and budgets, scheduled transactions, internal transfers, category report.

*LinBanque est un gestionnaire de comptes bancaires pour Linux qui ouvre et modifie directement les fichiers
RealBank (`.rbk`). Interface en français et en anglais.*

![Account window](docs/images/fenetre-compte.png)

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

LinBanque needs Python ≥ 3.10, GTK 4 and PyGObject (Arch: `pacman -S python-gobject gtk4`;
Debian/Ubuntu: `apt install python3-gi gir1.2-gtk-4.0`; Fedora: `dnf install python3-gobject gtk4`).

```sh
python3 -m linbanque                 # from this folder
./install.sh                         # installs for your user: command, menu entry, icon, .rbk file type
./install.sh --remove                # uninstalls (accounts and preferences are kept)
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
| `linbanque/rbk.py` | Reading and writing `.rbk` files (SQLite) |
| `linbanque/account.py` | An open account: transactions, transfers, scheduled transactions, utilities |
| `linbanque/logic.py` | Balances, label tags, scheduling, search, category report, RIB/IBAN |
| `linbanque/statements.py` | OFX / QIF / CSV parsing, automatic clearing, CSV export |
| `linbanque/settings.py` | Preferences (`~/.config/linbanque/settings.json`) |
| `linbanque/i18n.py`, `linbanque/en.py` | French / English interface |
| `linbanque/ui/` | GTK 4 interface |

## Licence and credits

LinBanque is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any
later version. See [LICENSE](LICENSE).

- RealBank was written by Pierre-Jean Goulier (Realworks). LinBanque is an independent reimplementation and contains none of RealBank's code or resources.
- The documentation of the `.rbk` format and the test account files come from [MacBanque](https://github.com/jyleseigneur/MacBanque) (GPLv3), a RealBank clone for macOS.
