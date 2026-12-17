"""Operation editor (RealBank's "Nouvelle opération" / "Modifier" sheet)."""

import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import hfs, logic  # noqa: E402
from ..i18n import _, status_label  # noqa: E402
from ..rbk import Operation, SubOperation, DEBIT, CREDIT, ENGAGED, DEFAULT_SPLIT_LABEL, r2  # noqa: E402
from . import common  # noqa: E402


class OperationEditor(common.Dialog):
    def __init__(self, win, op):
        super().__init__(win, _("Modifier l'opération") if op else _("Nouvelle opération"), 620, -1)
        self.win = win
        self.acc = win.account
        self.op = op
        self.link_file = op.link_file if op else ""
        self.subs = [SubOperation(label=s.label, post=s.post, amount=s.amount) for s in self.acc.splits_of(op.id)] if op else []
        acc = self.acc

        g = common.grid()
        self.predef = common.dropdown([p.name for p in acc.predefined], allow_empty=True)
        self.predef.connect("notify::selected", lambda *_a: self.apply_predefined())
        if not op and acc.predefined:
            common.grid_row(g, _("Opération prédéfinie"), self.predef)
        self.date = common.DateEntry(op.date if op else None)
        common.grid_row(g, _("Date"), self.date)
        self.label = common.entry(op.label if op else "", 40)
        if self.win.settings["label_history"]:
            self.attach_completion(self.label, acc.labels())
        common.grid_row(g, _("Libellé"), self.label)
        self.post = common.dropdown(acc.post_names(), op.post if op else None, allow_empty=True)
        common.grid_row(g, _("Poste"), self.post)
        self.mode = common.dropdown(acc.mode_names(), op.mode if op else None, allow_empty=True)
        self.mode.connect("notify::selected", lambda *_a: self.mode_changed())
        self.reference = common.entry(op.reference if op else "", 16)
        self.check_btn = common.button(_("N° de chèque"), self.next_check, tooltip=_("Prendre le numéro suivant du chéquier"))
        common.grid_row(g, _("Mode"), self.mode)
        common.grid_row(g, _("Référence"), common.hbox(self.reference, self.check_btn))
        self.debit = Gtk.CheckButton(label=_("Débit"))
        self.credit = Gtk.CheckButton(label=_("Crédit"), group=self.debit)
        (self.credit if op and op.kind == CREDIT else self.debit).set_active(True)
        self.amount = common.money_entry(abs(op.amount) if op else None)
        common.grid_row(g, _("Montant"), common.hbox(self.amount, self.debit, self.credit))
        self.status = common.dropdown([status_label(i) for i in range(3)])
        self.status.set_selected(op.status if op else ENGAGED)
        common.grid_row(g, _("Statut"), self.status)

        # internal transfer
        self.transfer = Gtk.CheckButton(label=_("Virement interne vers / depuis :"))
        self.transfer_path = None
        self.transfer_label = Gtk.Label(xalign=0.0)
        if op:
            self.transfer.set_sensitive(False)
            if op.is_transfer:
                self.transfer.set_active(True)
                self.transfer_label.set_text(hfs.file_name(op.link_path))
            common.grid_row(g, "", common.hbox(self.transfer, self.transfer_label))
        else:
            self.transfer.connect("toggled", lambda b: b.get_active() and self.choose_transfer())
            common.grid_row(g, "", common.hbox(self.transfer, self.transfer_label))

        # attachment
        self.att_label = Gtk.Label(xalign=0.0, ellipsize=3, hexpand=True)
        self.update_attachment()
        common.grid_row(g, _("Pièce jointe"), common.hbox(
            self.att_label, common.button(_("Choisir…"), self.choose_attachment),
            common.button(_("Retirer"), lambda: self.set_attachment(""))))

        self.content.append(g)

        # note
        self.note = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD)
        self.note.get_buffer().set_text(op.note if op else "")
        self.content.append(common.frame(_("Note"), common.scrolled(self.note, 60)))

        # splits
        self.splits_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.content.append(common.frame(_("Ventilation"), self.splits_box))
        self.render_splits()

        self.add_button(_("Annuler"))
        if not op:
            self.add_button(_("Valider et continuer"), lambda: self.save(again=True))
        self.add_button(_("Valider"), self.save, suggested=True)
        self.mode_changed()
        if acc.readonly:
            for b in self.buttons:
                b.set_sensitive(b.get_label() == _("Annuler"))

    # -- helpers ----------------------------------------------------------------------------------

    @staticmethod
    def attach_completion(entry, words):
        """Simple label history: a popover listing matching labels while typing."""
        pop = Gtk.Popover(autohide=False, has_arrow=False)
        pop.set_parent(entry)
        box = Gtk.ListBox()
        pop.set_child(box)

        def changed(e):
            text = logic.fold(e.get_text())
            while (child := box.get_first_child()):
                box.remove(child)
            matches = [w for w in words if text and logic.fold(w).startswith(text) and w != e.get_text()][:8]
            for w in matches:
                box.append(Gtk.Label(label=w, xalign=0.0))
            pop.popup() if matches and e.has_focus() else pop.popdown()

        def chosen(_b, row):
            entry.set_text(row.get_child().get_text())
            entry.set_position(-1)
            pop.popdown()
        entry.connect("changed", changed)
        box.connect("row-activated", chosen)
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", lambda *_a: pop.popdown())
        entry.add_controller(focus)

    def apply_predefined(self):
        name = common.dd_value(self.predef)
        p = next((x for x in self.acc.predefined if x.name == name), None)
        if not p:
            return
        label = logic.expand(p.label, self.date.get_date() or __import__("datetime").date.today())
        if logic.needs_answer(p.label):
            label = label.replace("<?>", "")
        self.label.set_text(label)
        common.dd_set(self.post, p.post)
        common.dd_set(self.mode, p.mode)
        self.amount.set_text(f"{abs(p.amount):.2f}".replace(".", ","))
        (self.credit if p.kind == CREDIT else self.debit).set_active(True)
        self.status.set_selected(p.status)
        if p.target_account:
            path = hfs.resolve(p.target_account, self.acc.path)
            if path:
                self.transfer_path = path
                self.transfer.set_active(True)
                self.transfer_label.set_text(os.path.basename(path))

    def mode_changed(self):
        _i, book = self.acc.checkbook_for_mode(common.dd_value(self.mode))
        self.check_btn.set_visible(book is not None and not self.op)

    def next_check(self):
        number, last = self.acc.use_check_number(common.dd_value(self.mode))
        if not number:
            return common.alert(self, _("Le chéquier est épuisé."), _("Ajoutez un nouveau chéquier dans Configurer."))
        self.reference.set_text(number)
        if last:
            common.alert(self, _("C'était le dernier chèque de ce chéquier."))

    def choose_transfer(self):
        def chosen(path):
            if os.path.abspath(path) == self.acc.path:
                self.transfer.set_active(False)
                return common.alert(self, _("Choisissez un autre compte."))
            self.transfer_path = path
            self.transfer_label.set_text(os.path.basename(path))
            if not common.dd_value(self.mode):
                common.dd_set(self.mode, "Virement")
        self.transfer.set_active(False)
        common.open_file(self, _("Compte destinataire du virement"),
                         lambda p: (self.transfer.set_active(True), chosen(p)),
                         [common.RBK_FILTER()], os.path.dirname(self.acc.path))

    def update_attachment(self):
        self.att_label.set_text(hfs.file_name(self.link_file) if self.link_file else _("(aucune)"))

    def set_attachment(self, value):
        self.link_file = value
        self.update_attachment()

    def choose_attachment(self):
        common.open_file(self, _("Joindre un fichier"), lambda p: self.set_attachment(hfs.to_hfs(p)),
                         folder=self.win.settings["attachments_dir"] or None)

    # -- splits -----------------------------------------------------------------------------------

    def render_splits(self):
        box = self.splits_box
        while (child := box.get_first_child()):
            box.remove(child)
        self.split_rows = []
        for s in self.subs:
            lab = common.entry(s.label, 20)
            post = common.dropdown(self.acc.post_names(), s.post, allow_empty=True)
            amt = common.money_entry(abs(s.amount), 10)
            rm = common.button("", lambda s=s: self.remove_split(s), icon="list-remove-symbolic", tooltip=_("Retirer"))
            default = s.label == DEFAULT_SPLIT_LABEL and s is self.subs[0]
            amt.set_sensitive(not default)
            if default:
                amt.set_tooltip_text(_("Calculé : montant de l'opération moins les autres lignes"))
            self.split_rows.append((s, lab, post, amt))
            box.append(common.hbox(lab, post, amt, rm))
        box.append(common.button(_("Ajouter une ligne de ventilation"), self.add_split, icon="list-add-symbolic"))

    def read_splits(self):
        sign = 1 if self.credit.get_active() else -1
        for s, lab, post, amt in self.split_rows:
            s.label = lab.get_text()
            s.post = common.dd_value(post)
            s.amount = sign * abs(common.entry_amount(amt))

    def add_split(self):
        self.read_splits()
        if not self.subs:
            self.subs.append(SubOperation(label=DEFAULT_SPLIT_LABEL, post=common.dd_value(self.post)))
        self.subs.append(SubOperation(label="", post=""))
        self.render_splits()

    def remove_split(self, s):
        self.read_splits()
        self.subs.remove(s)
        if len(self.subs) == 1 and self.subs[0].label == DEFAULT_SPLIT_LABEL:
            self.subs = []
        self.render_splits()

    # -- save -------------------------------------------------------------------------------------

    def save(self, again=False):
        d = self.date.get_date()
        if d is None:
            common.alert(self, _("Date invalide."))
            return True
        amount = common.entry_amount(self.amount, None)
        if amount is None:
            common.alert(self, _("Montant invalide."))
            return True
        self.read_splits()
        kind = CREDIT if self.credit.get_active() else DEBIT
        total = r2(abs(amount)) * (1 if kind == CREDIT else -1)
        others = r2(sum(s.amount for s in self.subs[1:]))
        if self.subs and abs(others) > abs(total) + 0.001:
            common.alert(self, _("La ventilation dépasse le montant de l'opération."))
            return True
        buf = self.note.get_buffer()
        fields = dict(date=d, label=self.label.get_text().strip(), post=common.dd_value(self.post),
                      mode=common.dd_value(self.mode), reference=self.reference.get_text().strip(), kind=kind,
                      amount=total, status=self.status.get_selected(), link_file=self.link_file,
                      note=buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False))
        if self.op:
            op = Operation(**{**self.op.__dict__, **fields})
            self.win.warn(self.acc.update(op, self.subs, self.win.settings["mirror_pointing"]))
        else:
            target = self.transfer_path if self.transfer.get_active() else None
            _id, w = self.acc.add(Operation(**fields), self.subs, transfer_to=target)
            self.win.warn(w)
        self.win.refresh()
        if again:
            self.label.set_text("")
            self.amount.set_text("")
            self.reference.set_text("")
            self.note.get_buffer().set_text("")
            self.subs = []
            self.render_splits()
            self.set_attachment("")
            self.transfer.set_active(False)
            self.transfer_path = None
            self.transfer_label.set_text("")
            self.label.grab_focus()
            return True
        return None
