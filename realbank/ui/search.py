"""[Chercher]: multi-criteria search, saved searches."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import logic  # noqa: E402
from ..i18n import _, status_label, kind_label  # noqa: E402
from . import common  # noqa: E402

MATCH_HELP = lambda: {"=": _("égal à"), "≠": _("différent de"), "[…": _("commence par"), "…]": _("finit par"),  # noqa: E731
                      "[…]": _("contient"), "[x]": _("ne contient pas")}
CMP_HELP = lambda: {"=": _("égal à"), "≠": _("différent de"), "<": _("inférieur à"), ">": _("supérieur à"),  # noqa: E731
                    "<->": _("compris entre")}


class SearchDialog(common.Dialog):
    def __init__(self, win):
        super().__init__(win, _("Chercher"), 640, -1)
        self.win = win
        acc = win.account
        g = common.grid()
        self.checks = {}

        def row(key, title, *widgets):
            cb = Gtk.CheckButton(label=title)
            self.checks[key] = cb
            g.attach(cb, 0, g._row, 1, 1)
            for i, w in enumerate(widgets):
                g.attach(w, 1 + i, g._row, 1, 1)
            g._row += 1

        text_matches = [f"{k}  {v}" for k, v in MATCH_HELP().items()]
        cmps = [f"{k}  {v}" for k, v in CMP_HELP().items()]
        self.label_m = common.dropdown(text_matches, text_matches[4])
        self.label = common.entry(width=24)
        row("label", _("Libellé"), self.label_m, self.label)
        self.post = common.dropdown(acc.post_names())
        self.splits = Gtk.CheckButton(label=_("inclure la ventilation"))
        row("post", _("Poste"), self.post, self.splits)
        self.mode = common.dropdown(acc.mode_names())
        row("mode", _("Mode"), self.mode)
        self.ref_m = common.dropdown(text_matches, text_matches[4])
        self.ref = common.entry(width=24)
        row("reference", _("Référence"), self.ref_m, self.ref)
        self.status = common.dropdown([status_label(i) for i in range(3)])
        row("status", _("Statut"), self.status)
        self.kind = common.dropdown([kind_label(0), kind_label(1)])
        row("kind", _("Sens"), self.kind)
        self.amount_c = common.dropdown(cmps, cmps[0])
        self.amount_a = common.money_entry(width=10)
        self.amount_b = common.money_entry(width=10)
        row("amount", _("Montant"), self.amount_c, common.hbox(self.amount_a, Gtk.Label(label=_("et")), self.amount_b))
        self.date_c = common.dropdown(cmps, cmps[4])
        self.date_a = common.DateEntry()
        self.date_b = common.DateEntry()
        row("date", _("Date"), self.date_c, common.hbox(self.date_a, Gtk.Label(label=_("et")), self.date_b))
        self.note_m = common.dropdown(text_matches, text_matches[4])
        self.note = common.entry(width=24)
        row("note", _("Note"), self.note_m, self.note)
        cb = Gtk.CheckButton(label=_("Avec pièce jointe"))
        self.checks["attachment"] = cb
        g.attach(cb, 0, g._row, 2, 1)
        g._row += 1
        self.content.append(g)
        self.any = Gtk.CheckButton(label=_("au moins un critère (sinon : tous les critères)"))
        self.content.append(self.any)
        self.save_name = common.entry(width=24, placeholder=_("Nom pour enregistrer la recherche"))
        self.content.append(common.hbox(self.save_name, common.button(_("Enregistrer la recherche"), self.save)))
        saved = win.settings["saved_searches"]
        if saved:
            self.saved = common.dropdown([s["name"] for s in saved])
            self.content.append(common.hbox(common.label(_("Recherches enregistrées")), self.saved,
                                            common.button(_("Supprimer"), self.delete_saved)))
        self.add_button(_("Annuler"))
        self.add_button(_("Chercher"), self.run, suggested=True)

    @staticmethod
    def _code(dd):
        return common.dd_value(dd).split("  ")[0]

    def criteria(self):
        c = logic.Criteria(match_all=not self.any.get_active())
        on = lambda k: self.checks[k].get_active()  # noqa: E731
        if on("label"):
            c.label, c.label_match = self.label.get_text(), self._code(self.label_m)
        if on("post"):
            c.post = common.dd_value(self.post)
            c.include_splits = self.splits.get_active()
        if on("mode"):
            c.mode = common.dd_value(self.mode)
        if on("reference"):
            c.reference, c.reference_match = self.ref.get_text(), self._code(self.ref_m)
        if on("status"):
            c.status = self.status.get_selected()
        if on("kind"):
            c.kind = self.kind.get_selected()
        if on("amount"):
            c.amount = (common.entry_amount(self.amount_a), common.entry_amount(self.amount_b))
            c.amount_cmp = self._code(self.amount_c)
        if on("date"):
            c.date = (self.date_a.get_date(), self.date_b.get_date())
            c.date_cmp = self._code(self.date_c)
        if on("note"):
            c.note, c.note_match = self.note.get_text(), self._code(self.note_m)
        c.has_attachment = on("attachment")
        return c

    def run(self):
        c = self.criteria()
        if c.is_empty():
            common.alert(self, _("Cochez au moins un critère."))
            return True
        ids = logic.search(self.win.account.operations, self.win.account.splits, c)
        self.win.apply_filter(ids, self.save_name.get_text().strip() or _("Recherche"))
        return None

    def save(self):
        name = self.save_name.get_text().strip()
        c = self.criteria()
        if not name or c.is_empty():
            return common.alert(self, _("Donnez un nom et cochez au moins un critère."))
        s = self.win.settings
        s["saved_searches"] = [x for x in s["saved_searches"] if x["name"] != name] + [{"name": name, "criteria": c.to_dict()}]
        s.save()
        self.win.update_searches_menu()
        common.alert(self, _("Recherche « {name} » enregistrée dans le menu Recherches.").format(name=name))

    def delete_saved(self):
        name = common.dd_value(self.saved)
        s = self.win.settings
        s["saved_searches"] = [x for x in s["saved_searches"] if x["name"] != name]
        s.save()
        self.win.update_searches_menu()
        self.close()
