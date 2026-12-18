"""[Importer] a bank statement as new operations, and [Pointage automatique]."""

import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import statements  # noqa: E402
from ..i18n import _, status_label  # noqa: E402
from ..rbk import POINTED  # noqa: E402
from . import common  # noqa: E402
from .common import Row, text_column, check_column  # noqa: E402

FILTER = lambda: common.file_filter(_("Relevés (OFX, QIF, CSV)"), ["*.ofx", "*.qfx", "*.qif", "*.csv", "*.txt", "*.exl"])  # noqa: E731


class _StatementDialog(common.Dialog):
    title = ""

    def __init__(self, win):
        super().__init__(win, self.title, 900, 560)
        self.win = win
        self.lines = []
        s = win.settings
        self.sep = common.entry(s["csv_separator"], 2)
        self.delim = common.entry(s["csv_delimiter"], 2)
        self.enc = common.dropdown(list(statements.ENCODINGS), s["csv_encoding"])
        self.skip = Gtk.CheckButton(label=_("Ignorer la 1re ligne"), active=True)
        self.file_label = Gtk.Label(label=_("(aucun fichier)"), xalign=0.0, hexpand=True)
        self.content.append(common.hbox(common.button(_("Choisir le relevé…"), self.choose, icon="document-open-symbolic"),
                                        self.file_label))
        self.content.append(common.hbox(common.label(_("CSV : séparateur")), self.sep, common.label(_("délimiteur")),
                                        self.delim, common.label(_("encodage")), self.enc, self.skip))
        self.store = common.store([])
        self.view, _sel = common.column_view(self.store, self.columns())
        self.content.append(common.scrolled(self.view, 300))
        self.info = common.label("", wrap=True)
        self.content.append(self.info)
        self.path = None

    def choose(self):
        common.open_file(self, _("Relevé de la banque"), self.load, [FILTER(), common.ALL_FILTER()],
                         self.win.settings["downloads_dir"] or os.path.expanduser("~/Téléchargements"))

    def load(self, path):
        self.path = path
        with open(path, "rb") as f:
            data = f.read()
        ext = os.path.splitext(path)[1]
        self.lines = statements.parse(data, ext, self.sep.get_text() or ";", self.delim.get_text(),
                                      common.dd_value(self.enc), self.skip.get_active())
        self.file_label.set_text(os.path.basename(path))
        if not self.lines:
            common.alert(self, _("Aucune opération reconnue dans ce fichier."),
                         _("Formats acceptés : OFX, QIF, CSV (date ; libellé ; montant ou date ; libellé ; débit ; crédit)."))
        if ext.lower() in (".ofx", ".qfx"):
            bank_code, teller, number = statements.ofx_account(statements.decode(data))
            b = self.win.account.file.load_bank()
            if number and b.account and number.lstrip("0")[-8:] not in b.account.replace(" ", ""):
                common.alert(self, _("Ce relevé semble concerner un autre compte ({n}).").format(n=number))
        self.loaded()

    def loaded(self):
        pass


class ImportDialog(_StatementDialog):
    title = property(lambda self: _("Importer des opérations"))

    def __init__(self, win):
        super().__init__(win)
        self.status = common.dropdown([status_label(i) for i in range(3)])
        self.post = common.dropdown(win.account.post_names(), allow_empty=True)
        self.mode = common.dropdown(win.account.mode_names(), allow_empty=True)
        self.content.append(common.hbox(common.label(_("Statut")), self.status, common.label(_("Poste")), self.post,
                                        common.label(_("Mode")), self.mode))
        self.add_button(_("Annuler"))
        self.add_button(_("Importer"), self.run, suggested=True)

    def columns(self):
        money = self.win.settings.money
        return [check_column("", lambda l: l.selected, lambda l, v: setattr(l, "selected", v)),
                text_column(_("Date"), lambda l: common.fmt_date(l.date), width=100),
                text_column(_("Libellé"), lambda l: l.label, expand=True),
                text_column(_("Référence"), lambda l: l.reference, width=100),
                text_column(_("Montant"), lambda l: money(l.amount), xalign=1.0, width=110)]

    def loaded(self):
        existing = {(o.date, round(o.amount, 2)) for o in self.win.account.operations}
        for l in self.lines:
            l.selected = (l.date, round(l.amount, 2)) not in existing
        self.store.splice(0, self.store.get_n_items(), [Row(l) for l in self.lines])
        n = sum(1 for l in self.lines if not l.selected)
        self.info.set_text(_("{n} lignes lues ; les lignes décochées existent déjà (même date et même montant).").format(
            n=len(self.lines)) if n else _("{n} lignes lues.").format(n=len(self.lines)))

    def run(self):
        chosen = [l for l in self.lines if l.selected]
        if not chosen:
            return None
        self.win.account.import_lines(chosen, self.status.get_selected(), common.dd_value(self.post),
                                      common.dd_value(self.mode))
        self.win.refresh()
        return None


class AutoPointDialog(_StatementDialog):
    title = property(lambda self: _("Pointage automatique"))

    def __init__(self, win):
        self.matches = {}
        super().__init__(win)
        self.tolerance = Gtk.SpinButton.new_with_range(0, 60, 1)
        self.tolerance.set_value(10)
        self.tolerance.connect("value-changed", lambda *_a: self.loaded())
        self.add_missing = Gtk.CheckButton(label=_("Ajouter les lignes sans correspondance comme opérations pointées"))
        self.content.append(common.hbox(common.label(_("Écart de dates toléré (jours)")), self.tolerance, self.add_missing))
        self.add_button(_("Annuler"))
        self.add_button(_("Pointer"), self.run, suggested=True)

    def columns(self):
        money = self.win.settings.money
        acc = self.win.account

        def match_text(l):
            op = acc.op(self.matches.get(l.uid))
            return f"{common.fmt_date(op.date)}  {op.label}" if op else _("— aucune —")
        return [check_column("", lambda l: l.selected, lambda l, v: setattr(l, "selected", v)),
                text_column(_("Date"), lambda l: common.fmt_date(l.date), width=100),
                text_column(_("Libellé du relevé"), lambda l: l.label, expand=True),
                text_column(_("Montant"), lambda l: money(l.amount), xalign=1.0, width=110),
                text_column(_("Opération du compte"), match_text, expand=True)]

    def loaded(self):
        if not self.lines:
            return
        self.matches = statements.match(self.lines, self.win.account.operations, int(self.tolerance.get_value()))
        for l in self.lines:
            l.selected = l.uid in self.matches
        self.store.splice(0, self.store.get_n_items(), [Row(l) for l in self.lines])
        self.info.set_text(_("{m} lignes sur {n} correspondent à une opération non pointée.").format(
            m=len(self.matches), n=len(self.lines)))

    def run(self):
        ids = [self.matches[l.uid] for l in self.lines if l.selected and l.uid in self.matches]
        self.win.warn(self.win.account.set_status(ids, POINTED, self.win.settings["mirror_pointing"]))
        if self.add_missing.get_active():
            missing = [l for l in self.lines if l.uid not in self.matches]
            self.win.account.import_lines(missing, POINTED)
        self.win.refresh()
        return None
