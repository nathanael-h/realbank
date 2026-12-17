"""Global window "Mes comptes": balances of all your accounts and their total."""

import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import logic  # noqa: E402
from ..i18n import _  # noqa: E402
from ..rbk import RBKFile, RBKError, Balances, r2  # noqa: E402
from . import common  # noqa: E402
from .common import text_column  # noqa: E402


def account_balances(path):
    f = RBKFile(path, readonly=True)
    try:
        initial, _cached = f.load_balances()
        return logic.balances(initial, f.load_operations())
    finally:
        f.close()


class GlobalWindow(Gtk.Window):
    def __init__(self, app):
        super().__init__(title=_("Mes comptes"), application=app)
        self.app = app
        self.set_default_size(720, 360)
        box = common.vbox()
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(10)
        money = lambda v: app.settings.money(v) if v is not None else "—"  # noqa: E731
        cols = [text_column(_("Compte"), lambda r: r[0], lambda r: ["total-row"] if r[2] else [], expand=True,
                            tooltip=lambda r: r[1]),
                text_column(_("Banque"), lambda r: money(r[3].bank) if r[3] else _("illisible"), lambda r: ["st-bank"], xalign=1.0, width=130),
                text_column(_("Engagé"), lambda r: money(r[3].engaged) if r[3] else "", lambda r: ["st-engaged"], xalign=1.0, width=130),
                text_column(_("Prévu"), lambda r: money(r[3].planned) if r[3] else "", lambda r: ["st-planned"], xalign=1.0, width=130)]
        self.store = common.store([])
        self.view, self.sel = common.column_view(self.store, cols)
        self.view.connect("activate", lambda _v, pos: self.open(pos))
        box.append(common.scrolled(self.view, 220))
        box.append(common.hbox(
            common.button(_("Ajouter…"), self.add, icon="list-add-symbolic"),
            common.button(_("Retirer"), self.remove, icon="list-remove-symbolic"),
            common.button(_("Ouvrir"), lambda: self.open(self.sel.get_selected()), icon="document-open-symbolic"),
            common.button(_("Balance consolidée…"), self.balance, icon="x-office-spreadsheet-symbolic")))
        box.append(common.label(_("Double-cliquez sur un compte pour l'ouvrir."), css="dim-label"))
        self.set_child(box)
        self.connect("close-request", self.on_close)
        self.refresh()

    def on_close(self, *_a):
        self.app.global_window = None
        return False

    def refresh(self):
        rows, total = [], Balances()
        for p in self.app.settings["global_accounts"]:
            win = self.app.windows.get(p)
            try:
                b = win.account.balances if win else (account_balances(p) if os.path.exists(p) else None)
            except RBKError:
                b = None
            if b:
                total = Balances(r2(total.bank + b.bank), r2(total.engaged + b.engaged), r2(total.planned + b.planned))
            rows.append((os.path.splitext(os.path.basename(p))[0], p, False, b))
        rows.append((_("Total"), "", True, total))
        self.store.splice(0, self.store.get_n_items(), [common.Row(r) for r in rows])

    def add(self):
        def chosen(path):
            path = os.path.abspath(path)
            s = self.app.settings
            if path not in s["global_accounts"]:
                s["global_accounts"].append(path)
                s.save()
            self.refresh()
        common.open_file(self, _("Ajouter un compte"), chosen, [common.RBK_FILTER()], self.app.settings.default_folder())

    def _path(self, pos):
        if pos is None or pos >= self.store.get_n_items() or pos == Gtk.INVALID_LIST_POSITION:
            return None
        r = self.store.get_item(pos).data
        return None if r[2] else r[1]

    def remove(self):
        p = self._path(self.sel.get_selected())
        if p:
            s = self.app.settings
            s["global_accounts"] = [x for x in s["global_accounts"] if x != p]
            s.save()
            self.refresh()

    def open(self, pos):
        p = self._path(pos)
        if p:
            self.app.open_account(p)

    def balance(self):
        from ..account import Account
        from .balance import BalanceSetupDialog
        accs = []
        for p in self.app.settings["global_accounts"]:
            try:
                accs.append(self.app.windows[p].account if p in self.app.windows else Account(p, readonly=True))
            except (RBKError, OSError):
                pass
        if not accs:
            return common.alert(self, _("Ajoutez d'abord des comptes."))
        self.settings = self.app.settings
        BalanceSetupDialog(self, accs).present()
