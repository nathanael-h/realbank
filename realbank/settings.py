"""Application preferences, stored as JSON in $XDG_CONFIG_HOME/realbank/settings.json (%APPDATA%\\realbank on Windows)."""

import json
import os

DEFAULTS = {
    "language": "auto",                  # auto | fr | en
    # Démarrage
    "auto_open_enabled": False,
    "auto_open_path": "",
    "backup_on_open": False,
    "global_window_at_start": False,
    # Affichage
    "font": "",                          # "" = system font, else a Pango description ("Sans 11")
    "alternate_rows": True,
    "alternate_color": "#f2f4f8",
    "future_rows": True,
    "future_color": "#fff6e0",
    "grid_lines": True,
    "newest_at_bottom": True,
    "color_mode": "BEP",                 # BEP (Banque/Engagé/Prévu) | RD (Recettes/Dépenses)
    "color_bank": "#1a5fb4",
    "color_engaged": "#26a269",
    "color_planned": "#c01c28",
    "color_income": "#1a5fb4",
    "color_expense": "#c01c28",
    "currency": "€",
    "currency_after": True,
    "decimals": 2,
    "thousands": True,
    # Impression
    "print_font": "Sans 9",
    "print_numbering": True,
    "print_timestamp": True,
    "print_headers": True,
    "print_hlines": True,
    "print_vlines": False,
    # Graphique
    "chart_signed": True,
    "chart_values": "top",               # top | center | none
    "chart_budget_color": "#e01b24",
    # Autres
    "csv_separator": ";",
    "csv_delimiter": '"',
    "csv_encoding": "UTF-8",
    "label_history": True,
    "mirror_pointing": False,
    "accounts_dir": "",
    "backup_dir": "",
    "attachments_dir": "",
    "downloads_dir": "",
    # État
    "recent": [],
    "global_accounts": [],
    "global_currency": "",
    "saved_searches": [],                # [{"name": str, "criteria": dict}]
    "window_sizes": {},
}


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or (os.name == "nt" and os.environ.get("APPDATA")) \
        or os.path.expanduser("~/.config")
    return os.path.join(base, "realbank")


def documents_dir():
    try:
        from gi.repository import GLib
        d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
    except Exception:
        d = None
    return d or os.path.expanduser("~")


class Settings(dict):
    def __init__(self, path=None):
        super().__init__(DEFAULTS)
        self.path = path or os.path.join(config_dir(), "settings.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                stored = json.load(f)
            self.update({k: v for k, v in stored.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(self), f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def reset(self):
        keep = {k: self[k] for k in ("recent", "global_accounts", "global_currency", "saved_searches")}
        self.clear()
        self.update(DEFAULTS)
        self.update(keep)
        self.save()

    def add_recent(self, path):
        path = os.path.abspath(path)
        self["recent"] = [path] + [p for p in self["recent"] if p != path][:14]
        self.save()

    def default_folder(self, key="accounts_dir"):
        d = self.get(key) or ""
        if d and os.path.isdir(d):
            return d
        default = os.path.join(documents_dir(), "Comptes RealBank")
        return default if os.path.isdir(default) else documents_dir()

    def money(self, value, symbol=None):
        """Formats an amount with the preferences (French separators: 1 234,56 €)."""
        dec = int(self["decimals"])
        s = f"{abs(value):,.{dec}f}" if self["thousands"] else f"{abs(value):.{dec}f}"
        from .i18n import language
        if language() == "fr":
            s = s.replace(",", "\u202f").replace(".", ",")
        if value < 0 and round(abs(value), dec) != 0:
            s = "-" + s
        sym = self["currency"] if symbol is None else symbol
        if not sym:
            return s
        return f"{s} {sym}" if self["currency_after"] else f"{sym} {s}"
