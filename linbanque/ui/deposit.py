"""[Remise de chèques]: enter the cheques deposited, create one "Remise" credit split per cheque,
print the deposit slip. RealBank's own .chq slip files are not read (format unknown)."""

import datetime as dt

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..i18n import _  # noqa: E402
from ..rbk import Operation, SubOperation, CREDIT, ENGAGED, r2  # noqa: E402
from . import common  # noqa: E402
from .printing import TablePrint  # noqa: E402


class DepositDialog(common.Dialog):
    def __init__(self, win):
        super().__init__(win, _("Remise de chèques"), 640, 480)
        self.win = win
        g = common.grid()
        self.date = common.DateEntry(dt.date.today())
        self.ref = common.entry(width=16)
        self.post = common.dropdown(win.account.post_names(), allow_empty=True)
        common.grid_row(g, _("Date"), self.date)
        common.grid_row(g, _("N° de bordereau"), self.ref)
        common.grid_row(g, _("Poste"), self.post)
        self.content.append(g)
        self.rows_box = common.vbox(spacing=4)
        self.content.append(common.frame(_("Chèques remis (émetteur, banque, montant)"), common.scrolled(self.rows_box, 220)))
        self.total = common.label("", bold=True)
        self.content.append(common.hbox(common.button(_("Ajouter un chèque"), self.add_row, icon="list-add-symbolic"),
                                        self.total))
        self.rows = []
        for _i in range(3):
            self.add_row()
        self.print_slip = Gtk.CheckButton(label=_("Imprimer le bordereau"), active=True)
        self.content.append(self.print_slip)
        self.add_button(_("Annuler"))
        self.add_button(_("Valider"), self.save, suggested=True)

    def add_row(self):
        who, bank, amt = common.entry(width=22, placeholder=_("Émetteur")), common.entry(width=16, placeholder=_("Banque")), \
            common.money_entry(width=10)
        amt.connect("changed", lambda *_a: self.update_total())
        self.rows.append((who, bank, amt))
        self.rows_box.append(common.hbox(who, bank, amt))

    def cheques(self):
        return [(w.get_text().strip(), b.get_text().strip(), r2(abs(common.entry_amount(a))))
                for w, b, a in self.rows if common.entry_amount(a)]

    def update_total(self):
        t = sum(c[2] for c in self.cheques())
        self.total.set_text(_("Total : {t}").format(t=self.win.settings.money(t)))

    def save(self):
        cheques = self.cheques()
        if not cheques:
            common.alert(self, _("Saisissez au moins un chèque."))
            return True
        d = self.date.get_date() or dt.date.today()
        total = r2(sum(c[2] for c in cheques))
        post = common.dd_value(self.post)
        label = _("Remise de {n} chèque(s)").format(n=len(cheques))
        subs = [SubOperation(label=f"{w} {b}".strip() or _("Chèque"), post=post, amount=a) for w, b, a in cheques]
        if len(subs) == 1:
            subs = []
        self.win.account.add(Operation(date=d, label=label, post=post, mode="Remise", reference=self.ref.get_text().strip(),
                                       kind=CREDIT, amount=total, status=ENGAGED), subs)
        self.win.refresh()
        if self.print_slip.get_active():
            o = self.win.account.file.load_owner()
            b = self.win.account.file.load_bank()
            money = self.win.settings.money
            TablePrint(self.win.settings, _("Bordereau de remise de chèques"),
                       [f"{o.first} {o.name}".strip(), _("Compte : {n}").format(n=f"{b.code} {b.teller} {b.account} {b.key}".strip()),
                        _("Date : {d}").format(d=common.fmt_date(d))],
                       [(_("Émetteur"), 3, 0), (_("Banque"), 2, 0), (_("Montant"), 1, 1)],
                       [[w, bk, money(a)] for w, bk, a in cheques],
                       _("Total : {t} — {n} chèque(s)").format(t=money(total), n=len(cheques))).run(self.win)
        return None
