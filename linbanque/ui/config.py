"""[Configurer]: posts, groups, payment modes, checkbooks, cards, predefined and scheduled operations.
One generic list editor per table, driven by a field description."""

import copy
import datetime as dt
import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import hfs  # noqa: E402
from ..i18n import _, status_label, kind_label, unit_label, tool_label  # noqa: E402
from ..rbk import (Post, PostGroup, PaymentMode, Checkbook, Card, Predefined, Scheduled, TOOL_CHECKBOOK, TOOL_CARD,  # noqa: E402
                   TOOL_OTHER, RESERVED_MODES)
from . import common  # noqa: E402

PAGES = ["posts", "groups", "modes", "checkbooks", "cards", "predefined", "scheduled"]


def page_specs(acc):
    """(key, title, factory, attribute, fields). A field: (attr, label, kind[, options])."""
    posts = acc.post_names()
    modes = acc.mode_names()
    choice = lambda labels: ("choice", labels)  # noqa: E731
    op_fields = [("label", _("Libellé"), "text"), ("post", _("Poste"), ("combo", posts)),
                 ("mode", _("Mode"), ("combo", modes)), ("kind", _("Sens"), choice([kind_label(0), kind_label(1)])),
                 ("amount", _("Montant"), "money"), ("status", _("Statut"), choice([status_label(i) for i in range(3)])),
                 ("target_account", _("Virement vers"), "account")]
    return [
        ("posts", _("Postes"), Post, "posts",
         [("name", _("Nom"), "text"), ("type", _("Type"), choice([_("Dépense"), _("Recette")])),
          ("budget", _("Budget mensuel"), "money"), ("color", _("Couleur"), "color")]),
        ("groups", _("Groupes"), PostGroup, "groups",
         [("name", _("Nom"), "text"), ("type", _("Type"), choice([_("Dépense"), _("Recette")])),
          ("budget", _("Budget mensuel"), "money"), ("color", _("Couleur"), "color"),
          ("posts", _("Postes du groupe"), ("multi", posts))]),
        ("modes", _("Modes de paiement"), PaymentMode, "modes",
         [("name", _("Nom"), "text"), ("type", _("Outil"), choice([tool_label(i) for i in range(3)])),
          ("tool_index", _("Chéquier / carte n°"), "index")]),
        ("checkbooks", _("Chéquiers"), Checkbook, "checkbooks",
         [("name", _("Nom"), "text"), ("start_serial", _("Premier numéro"), "int"), ("count", _("Nombre de chèques"), "int"),
          ("next_serial", _("Prochain numéro"), "int")]),
        ("cards", _("Cartes"), Card, "cards",
         [("name", _("Nom"), "text"), ("serial", _("Numéro"), "text"), ("expiry", _("Date d'expiration"), "date"),
          ("due_day", _("Jour d'arrêté (débit différé)"), "int"), ("monthly_limit", _("Plafond mensuel"), "money")]),
        ("predefined", _("Opérations prédéfinies"), Predefined, "predefined",
         [("name", _("Nom"), "text")] + op_fields),
        ("scheduled", _("Opérations programmées"), Scheduled, "scheduled",
         [("name", _("Nom"), "text")] + op_fields +
         [("start", _("Début"), "date"), ("end", _("Fin"), "date"), ("unlimited", _("Sans fin"), "bool"),
          ("every", _("Tous les"), "int"), ("unit", _("Période"), choice([unit_label(i) for i in range(5)])),
          ("days_before", _("Générer … jours avant"), "int"), ("next_date", _("Prochaine échéance"), "date"),
          ("active", _("Active"), "bool")]),
    ]


TAG_HELP = lambda: _(  # noqa: E731
    "Balises du libellé : <M> mois, <m> mois en chiffres, <A> année, <a> année sur 2 chiffres, <T> trimestre, "
    "<t> T1…T4, <s> semaine, <j> jour, <?> demandé à la saisie. Décalages : <M-1>, <A+1>…")


class ListEditor(Gtk.Box):
    def __init__(self, dialog, key, title, factory, attr, fields):
        super().__init__(spacing=10)
        self.dialog, self.key, self.factory, self.attr, self.fields = dialog, key, factory, attr, fields
        self.items = [copy.deepcopy(x) for x in getattr(dialog.acc, attr)]
        self.current = None
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.listbox.connect("row-selected", lambda _b, row: self.select(row.get_index() if row else None))
        left = common.vbox(common.scrolled(self.listbox, 300, 200), common.hbox(
            common.button("", self.add, icon="list-add-symbolic", tooltip=_("Ajouter")),
            common.button("", self.remove, icon="list-remove-symbolic", tooltip=_("Retirer")),
            common.button("", lambda: self.move(-1), icon="go-up-symbolic", tooltip=_("Monter")),
            common.button("", lambda: self.move(1), icon="go-down-symbolic", tooltip=_("Descendre"))))
        self.append(left)
        self.form = common.grid()
        self.widgets = {}
        for f in fields:
            w = self.make_widget(f)
            self.widgets[f[0]] = w
            common.grid_row(self.form, f[1], w)
        if key in ("predefined", "scheduled"):
            self.form.attach(common.label(TAG_HELP(), wrap=True, css="dim-label"), 0, self.form._row, 2, 1)
        self.form.set_sensitive(False)
        self.append(common.scrolled(self.form, 300, 380))
        self.refresh_list()

    def make_widget(self, f):
        kind = f[2]
        if kind == "text":
            return common.entry(width=28)
        if kind in ("money",):
            return common.money_entry()
        if kind in ("int", "index"):
            return Gtk.SpinButton.new_with_range(-1 if kind == "index" else 0, 99999999, 1)
        if kind == "bool":
            return Gtk.CheckButton()
        if kind == "date":
            return common.DateEntry(None, optional=f[0] == "next_date" or f[0] == "expiry")
        if kind == "color":
            return common.color_button((153, 153, 153))
        if kind == "account":
            e = common.entry(width=22)
            e.set_editable(False)
            box = common.hbox(e, common.button("…", lambda: self.choose_account(e)),
                              common.button("", lambda: e.set_text(""), icon="edit-clear-symbolic"))
            box._entry = e
            return box
        if kind[0] == "choice":
            dd = common.dropdown(kind[1])
            return dd
        if kind[0] == "combo":
            return common.dropdown(kind[1], allow_empty=True)
        if kind[0] == "multi":
            box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3)
            box._checks = {}
            for name in kind[1]:
                cb = Gtk.CheckButton(label=name)
                box._checks[name] = cb
                box.append(cb)
            return box
        raise ValueError(kind)

    def choose_account(self, e):
        common.open_file(self.dialog, _("Compte destinataire du virement"),
                         lambda p: e.set_text(hfs.to_hfs(p)), [common.RBK_FILTER()],
                         os.path.dirname(self.dialog.acc.path))

    def set_value(self, f, value):
        w, kind = self.widgets[f[0]], f[2]
        if kind == "text":
            w.set_text(value or "")
        elif kind == "money":
            w.set_text(f"{abs(value or 0):.2f}".replace(".", ","))
        elif kind in ("int", "index"):
            w.set_value(value or 0)
        elif kind == "bool":
            w.set_active(bool(value))
        elif kind == "date":
            w.set_active(value is not None)
            w.set_date(value or dt.date.today())
            w.set_active(value is not None)
        elif kind == "color":
            from gi.repository import Gdk
            c = Gdk.RGBA()
            c.parse(common.rgb_hex(value))
            w.set_rgba(c)
        elif kind == "account":
            w._entry.set_text(value or "")
        elif kind[0] == "choice":
            w.set_selected(int(value or 0))
        elif kind[0] == "combo":
            common.dd_set(w, value or "")
            if (value or "") not in w._items:
                w.set_selected(0)
        elif kind[0] == "multi":
            for name, cb in w._checks.items():
                cb.set_active(name in (value or []))

    def get_value(self, f, old):
        w, kind = self.widgets[f[0]], f[2]
        if kind == "text":
            return w.get_text().strip()
        if kind == "money":
            v = common.entry_amount(w)
            # budgets are stored signed like the operations: expenses negative
            if f[0] == "budget":
                return -abs(v) if self.widgets["type"].get_selected() == 0 else abs(v)
            return abs(v)
        if kind in ("int", "index"):
            return int(w.get_value())
        if kind == "bool":
            return w.get_active()
        if kind == "date":
            d = w.get_date()
            return d if d or f[0] in ("next_date", "expiry") else old
        if kind == "color":
            return common.color_of(w)
        if kind == "account":
            return w._entry.get_text()
        if kind[0] == "choice":
            return w.get_selected()
        if kind[0] == "combo":
            return common.dd_value(w)
        if kind[0] == "multi":
            return [n for n, cb in w._checks.items() if cb.get_active()]

    def refresh_list(self):
        while (row := self.listbox.get_row_at_index(0)):
            self.listbox.remove(row)
        for it in self.items:
            self.listbox.append(Gtk.Label(label=it.name, xalign=0.0, margin_start=6, margin_end=6))

    def store_current(self):
        if self.current is None or self.current >= len(self.items):
            return
        it = self.items[self.current]
        for f in self.fields:
            setattr(it, f[0], self.get_value(f, getattr(it, f[0])))
        if self.key == "modes" and it.type == TOOL_OTHER:
            it.tool_index = -1
        row = self.listbox.get_row_at_index(self.current)
        if row:
            row.get_child().set_text(it.name)

    def select(self, index):
        self.store_current()
        self.current = index
        self.form.set_sensitive(index is not None)
        if index is None:
            return
        it = self.items[index]
        for f in self.fields:
            self.set_value(f, getattr(it, f[0]))
        if self.key == "modes":
            self.widgets["name"].set_sensitive(not it.reserved)

    def add(self):
        self.store_current()
        it = self.factory()
        it.name = _("Sans titre")
        if self.key == "scheduled":
            it.next_date = it.start
            it.active = True
        self.items.append(it)
        self.refresh_list()
        self.current = None
        self.listbox.select_row(self.listbox.get_row_at_index(len(self.items) - 1))

    def remove(self):
        if self.current is None:
            return
        it = self.items[self.current]
        if self.key == "modes" and it.reserved:
            return common.alert(self.dialog, _("Les modes Virement, Remise et Fictif sont réservés."))
        del self.items[self.current]
        self.current = None
        self.refresh_list()
        self.form.set_sensitive(False)

    def move(self, delta):
        i = self.current
        if i is None or not 0 <= i + delta < len(self.items):
            return
        self.store_current()
        self.items[i], self.items[i + delta] = self.items[i + delta], self.items[i]
        self.current = None
        self.refresh_list()
        self.listbox.select_row(self.listbox.get_row_at_index(i + delta))

    def result(self):
        self.store_current()
        return self.items


class ConfigDialog(common.Dialog):
    def __init__(self, win, page="posts"):
        super().__init__(win, _("Configurer le compte"), 860, 520)
        self.win = win
        self.acc = win.account
        self.notebook = Gtk.Notebook(vexpand=True)
        self.editors = {}
        for key, title, factory, attr, fields in page_specs(self.acc):
            ed = ListEditor(self, key, title, factory, attr, fields)
            for m in ("top", "bottom", "start", "end"):
                getattr(ed, f"set_margin_{m}")(8)
            self.editors[key] = ed
            self.notebook.append_page(ed, Gtk.Label(label=title))
        self.notebook.set_current_page(PAGES.index(page) if page in PAGES else 0)
        self.content.append(self.notebook)
        self.add_button(_("Annuler"))
        self.add_button(_("Enregistrer"), self.save, suggested=True).set_sensitive(not self.acc.readonly)

    def save(self):
        values = {k: ed.result() for k, ed in self.editors.items()}
        names = [m.name for m in values["modes"]]
        for r in RESERVED_MODES:
            if r not in names:
                values["modes"].append(PaymentMode(name=r))
        for key in ("posts", "modes"):
            names = [x.name for x in values[key]]
            if len(set(names)) != len(names) or "" in names:
                common.alert(self, _("Chaque nom doit être unique et non vide."))
                return True
        for m in values["modes"]:
            limit = len(values["checkbooks"]) if m.type == TOOL_CHECKBOOK else len(values["cards"]) if m.type == TOOL_CARD else 0
            if m.type != TOOL_OTHER and not 0 <= m.tool_index < max(limit, 1):
                m.tool_index = 0
        self.acc.save_config(**values)
        self.win.refresh()
        return None
