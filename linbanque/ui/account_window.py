"""Account window: toolbar, balances, operations table (RealBank's main window)."""

import datetime as dt
import os
import sqlite3
import traceback

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from .. import hfs, logic, rbk  # noqa: E402
from ..i18n import _, status_label  # noqa: E402
from ..rbk import POINTED, ENGAGED, PLANNED, RBKError  # noqa: E402
from . import common  # noqa: E402
from .common import Row, text_column, check_column, fmt_date  # noqa: E402


class SplitLine:
    """A sub-operation shown under its parent in the table."""

    def __init__(self, sub, parent):
        self.sub = sub
        self.parent = parent


TOOLBAR = [  # (label, icon, action, tooltip)
    ("Ajouter", "list-add-symbolic", "win.new-op", "Nouvelle opération"),
    ("Modifier", "document-edit-symbolic", "win.edit", "Modifier l'opération sélectionnée"),
    ("Effacer", "edit-delete-symbolic", "win.delete", "Effacer les opérations sélectionnées"),
    ("Joindre", "mail-attachment-symbolic", "win.attach", "Joindre un fichier à l'opération"),
    ("Configurer", "preferences-system-symbolic", "win.config::posts", "Postes, modes de paiement, opérations prédéfinies et programmées"),
    ("Chercher", "system-search-symbolic", "win.search", "Chercher des opérations"),
    ("Imprimer", "printer-symbolic", "win.print", "Imprimer le compte"),
    None,
    ("Pointage auto", "object-select-symbolic", "win.auto-point", "Pointer avec un relevé de la banque (OFX, QIF, CSV)"),
    ("Balance", "x-office-spreadsheet-symbolic", "win.balance", "Balance des postes et graphiques"),
    ("Banque", "bank-symbolic", "win.parameters", "Paramètres du compte : titulaire, banque, RIB"),
    None,
    ("Préférences", "emblem-system-symbolic", "app.preferences", "Préférences de LinBanque"),
    ("Mes comptes", "view-list-symbolic", "app.global", "Fenêtre globale de vos comptes"),
]


class AccountWindow(Gtk.ApplicationWindow):
    def __init__(self, app, account):
        super().__init__(application=app, show_menubar=True)
        self.app = app
        self.settings = app.settings
        self.account = account
        self.filter_ids = None          # set of operation ids shown, None = all
        self.filter_name = ""
        self.color_mode = self.settings["color_mode"]
        size = self.settings["window_sizes"].get(account.path, [1100, 700])
        self.set_default_size(*size)
        self.update_title()
        self.add_actions()
        self.build()
        self.refresh()
        self.connect("close-request", self.on_close)

    def update_title(self):
        ro = "  " + _("(lecture seule)") if self.account.readonly else ""
        self.set_title(f"{self.account.name}{ro} — LinBanque")

    # -- layout -----------------------------------------------------------------------------------

    def build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for m in ("start", "end", "bottom"):
            getattr(root, f"set_margin_{m}")(8)
        root.set_margin_top(4)

        bar = Gtk.Box(spacing=2)
        for item in TOOLBAR:
            if item is None:
                bar.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
                continue
            text, icon, action, tip = item
            b = Gtk.Button(has_frame=False)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            img = Gtk.Image(icon_name=icon, pixel_size=24)
            if icon == "bank-symbolic":
                img.set_from_icon_name("go-home-symbolic")
            box.append(img)
            box.append(Gtk.Label(label=_(text), css_classes=["caption"]))
            b.set_child(box)
            b.set_tooltip_text(_(tip))
            if "::" in action:
                name, target = action.split("::")
                b.set_detailed_action_name(f"{name}::{target}")
            else:
                b.set_action_name(action)
            bar.append(b)
        root.append(bar)

        # balances and selection totals
        tops = Gtk.Box(spacing=12, homogeneous=True)
        self.bal_labels = {}
        self.sel_labels = {}
        for title, store_, prefix in ((_("Soldes"), self.bal_labels, "bal"), (_("Cumuls de la sélection"), self.sel_labels, "sel")):
            g = Gtk.Grid(column_spacing=12, row_spacing=2, column_homogeneous=True)
            for i, (key, name) in enumerate((("bank", _("Banque")), ("engaged", _("Engagé")), ("planned", _("Prévu")))):
                g.attach(Gtk.Label(label=name, css_classes=["caption"]), i, 0, 1, 1)
                lab = Gtk.Label(label="", selectable=True)
                lab.add_css_class(f"bal-{key}")
                g.attach(lab, i, 1, 1, 1)
                store_[key] = lab
            tops.append(common.frame(title, g))
        root.append(tops)

        # operations table
        cols = [
            text_column(_("Date"), self.c_date, self.c_css, tree=True, width=140, tooltip=self.c_tooltip),
            text_column("", self.c_flags, width=34, tooltip=self.c_tooltip),
            text_column(_("Libellé"), self.c_label, self.c_css, expand=True, tooltip=self.c_tooltip),
            text_column(_("Poste"), self.c_post, self.c_css, width=110),
            text_column(_("Mode"), self.c_mode, self.c_css, width=105),
            text_column(_("Référence"), self.c_ref, self.c_css, width=80),
            text_column(_("Dépense"), self.c_expense, self.c_css, xalign=1.0, width=105),
            text_column(_("Recette"), self.c_income, self.c_css, xalign=1.0, width=105),
            check_column(_("Pt"), self.c_pointed, self.on_point_toggled, lambda d: not self.account.readonly),
            text_column(_("Solde Prog."), self.c_running, self.c_css, xalign=1.0, width=110),
        ]
        self.root_store = Gio.ListStore(item_type=Row)
        self.tree = Gtk.TreeListModel.new(self.root_store, False, False,
                                          lambda item: common.store(item.children) if item.children else None)
        self.view, self.selection = common.column_view(self.tree, cols, multiple=True)
        self.view.add_css_class("ops")
        self.view.set_show_column_separators(self.settings["grid_lines"])
        self.view.set_show_row_separators(self.settings["grid_lines"])
        self.view.connect("activate", lambda *_a: self.on_edit())
        self.selection.connect("selection-changed", lambda *_a: self.update_selection_totals())
        click = Gtk.GestureClick(button=3)
        click.connect("pressed", self.on_context_menu)
        self.view.add_controller(click)
        self.scroller = common.scrolled(self.view, 300)
        root.append(self.scroller)

        # bottom bar
        bottom = Gtk.Box(spacing=6)
        bottom.append(common.button(_("Pièce jointe"), self.on_open_attachment, icon="mail-attachment-symbolic",
                                    tooltip=_("Ouvrir le fichier joint à l'opération sélectionnée")))
        bottom.append(common.button(_("Note"), self.on_read_note, icon="accessories-text-editor-symbolic",
                                    tooltip=_("Lire la note de l'opération sélectionnée")))
        self.searches_button = Gtk.MenuButton(label=_("Recherches"), icon_name="system-search-symbolic")
        self.searches_button.set_always_show_arrow(True)
        bottom.append(self.searches_button)
        self.status = Gtk.Label(xalign=0.0, hexpand=True)
        bottom.append(self.status)
        bep = Gtk.CheckButton(label="BEP")
        rd = Gtk.CheckButton(label="RD", group=bep)
        (bep if self.color_mode == "BEP" else rd).set_active(True)
        bep.set_tooltip_text(_("Couleurs : Banque / Engagé / Prévu"))
        rd.set_tooltip_text(_("Couleurs : Recettes / Dépenses"))
        bep.connect("toggled", lambda b: b.get_active() and self.set_color_mode("BEP"))
        rd.connect("toggled", lambda b: b.get_active() and self.set_color_mode("RD"))
        bottom.append(bep)
        bottom.append(rd)
        root.append(bottom)
        self.set_child(root)

    def set_color_mode(self, mode):
        self.color_mode = mode
        self.refresh()

    # -- cells ---------------------------------------------------------------------------------------

    def c_date(self, d):
        return "" if isinstance(d, SplitLine) else fmt_date(d.date)

    def c_flags(self, d):
        if isinstance(d, SplitLine):
            return ""
        return ("📎" if d.link_file else "") + ("🗒" if d.note else "") + ("⇄" if d.is_transfer else "")

    def c_tooltip(self, d):
        if isinstance(d, SplitLine):
            return None
        tips = []
        if d.note:
            tips.append(_("Note : {note}").format(note=d.note))
        if d.link_file:
            tips.append(_("Pièce jointe : {name}").format(name=hfs.file_name(d.link_file)))
        if d.is_transfer:
            tips.append(_("Virement interne avec « {name} »").format(name=hfs.file_name(d.link_path)))
        tips.append(status_label(d.status))
        return "\n".join(tips)

    def c_label(self, d):
        return d.sub.label if isinstance(d, SplitLine) else d.label

    def c_post(self, d):
        return d.sub.post if isinstance(d, SplitLine) else d.post

    def c_mode(self, d):
        return "" if isinstance(d, SplitLine) else d.mode

    def c_ref(self, d):
        return "" if isinstance(d, SplitLine) else d.reference

    def _amount(self, d):
        return d.sub.amount if isinstance(d, SplitLine) else d.amount

    def c_expense(self, d):
        a = self._amount(d)
        return self.settings.money(-a) if a < 0 else ""

    def c_income(self, d):
        a = self._amount(d)
        return self.settings.money(a) if a > 0 else ""

    def c_pointed(self, d):
        return None if isinstance(d, SplitLine) else d.status == POINTED

    def c_running(self, d):
        if isinstance(d, SplitLine):
            return ""
        v = self.running.get(d.id)
        return "" if v is None else (("+" if v > 0 else "") + self.settings.money(v))

    def c_css(self, d):
        op = d.parent if isinstance(d, SplitLine) else d
        classes = ["split"] if isinstance(d, SplitLine) else []
        if self.color_mode == "RD":
            classes.append("rd-income" if self._amount(d) > 0 else "rd-expense")
        else:
            classes.append(("st-bank", "st-engaged", "st-planned")[op.status] if 0 <= op.status <= 2 else "st-engaged")
        if self.settings["future_rows"] and op.date > dt.date.today():
            classes.append("future")
        return classes

    # -- data -----------------------------------------------------------------------------------------

    def reload(self):
        self.account.reload()
        self.refresh()

    def refresh(self):
        acc = self.account
        self.running = acc.running()
        ops = logic.chronological(acc.operations)
        if self.filter_ids is not None:
            ops = [o for o in ops if o.id in self.filter_ids]
        if not self.settings["newest_at_bottom"]:
            ops.reverse()
        splits = {}
        for s in acc.splits:
            splits.setdefault(s.parent_id, []).append(s)
        rows = [Row(o, [Row(SplitLine(s, o)) for s in splits.get(o.id, [])] if o.has_splits else []) for o in ops]
        self.root_store.splice(0, self.root_store.get_n_items(), rows)
        b = acc.balances
        for key in ("bank", "engaged", "planned"):
            self.bal_labels[key].set_text(self.settings.money(getattr(b, key)))
        if self.filter_ids is None:
            self.status.set_text(_("{n} opérations").format(n=len(acc.operations)))
        else:
            self.status.set_markup("<b>" + GLib.markup_escape_text(
                _("Sélection « {name} » : {n} opérations sur {total}").format(
                    name=self.filter_name, n=len(ops), total=len(acc.operations))) + "</b>")
        self.view.set_show_column_separators(self.settings["grid_lines"])
        self.view.set_show_row_separators(self.settings["grid_lines"])
        self.update_selection_totals()
        self.update_searches_menu()
        if self.settings["newest_at_bottom"]:
            GLib.idle_add(self.scroll_to_end)
        self.app.account_changed(self)

    def scroll_to_end(self):
        adj = self.scroller.get_vadjustment()
        adj.set_value(adj.get_upper())
        return False

    def selected(self):
        """Selected operations (a split line selects its parent)."""
        out, seen = [], set()
        for d in common.selected_rows(self.selection):
            op = d.parent if isinstance(d, SplitLine) else d
            if op.id not in seen:
                seen.add(op.id)
                out.append(op)
        return out

    def single(self):
        sel = self.selected()
        if len(sel) != 1:
            common.alert(self, _("Sélectionnez une opération.") if not sel else _("Sélectionnez une seule opération."))
            return None
        return sel[0]

    def update_selection_totals(self):
        t = logic.selection_totals(self.selected())
        for key in ("bank", "engaged", "planned"):
            self.sel_labels[key].set_text(self.settings.money(getattr(t, key)))

    def update_searches_menu(self):
        menu = Gio.Menu()
        menu.append(_("Tout afficher"), "win.show-all")
        sec = Gio.Menu()
        for i, s in enumerate(self.settings["saved_searches"]):
            item = Gio.MenuItem.new(s["name"], None)
            item.set_action_and_target_value("win.saved-search", GLib.Variant.new_int32(i))
            sec.append_item(item)
        menu.append_section(None, sec)
        menu.append(_("Chercher…"), "win.search")
        self.searches_button.set_menu_model(menu)

    def apply_filter(self, ids, name):
        self.filter_ids = set(ids)
        self.filter_name = name
        self.refresh()

    # -- actions --------------------------------------------------------------------------------------

    def add_actions(self):
        simple = {
            "close": self.close, "import": self.on_import, "export": self.on_export, "save-copy": self.on_save_copy,
            "print": self.on_print, "print-selection": self.on_print_selection, "select-all": self.on_select_all,
            "new-op": self.on_new_op, "duplicate": self.on_duplicate, "edit": self.on_edit, "delete": self.on_delete,
            "toggle-point": self.on_toggle_point, "deposit": self.on_deposit, "attach": self.on_attach,
            "open-attachment": self.on_open_attachment, "read-note": self.on_read_note, "search": self.on_search,
            "show-all": self.on_show_all, "parameters": self.on_parameters, "print-rib": self.on_print_rib,
            "balance": self.on_balance, "auto-point": self.on_auto_point, "grouped-change": self.on_grouped_change,
            "rename-post": lambda: self.util("rename_post"), "rename-mode": lambda: self.util("rename_mode"),
            "duplicates": lambda: self.util("duplicates"), "correct-balance": lambda: self.util("correct_balance"),
            "initial-balances": lambda: self.util("initial_balances"), "convert": lambda: self.util("convert"),
            "forecasts": lambda: self.util("forecasts"), "check-cards": lambda: self.util("check_cards"),
            "label-history": lambda: self.util("label_history"), "purge": lambda: self.util("purge"),
            "check-file": lambda: self.util("check_file"), "password": lambda: self.util("password"),
            "add-to-global": self.on_add_to_global, "bank-site": self.on_bank_site,
        }
        for name, cb in simple.items():
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda _a, _p, cb=cb: self.guard(cb))
            self.add_action(a)
        a = Gio.SimpleAction.new("config", GLib.VariantType.new("s"))
        a.connect("activate", lambda _a, p: self.guard(lambda: self.on_config(p.get_string())))
        self.add_action(a)
        a = Gio.SimpleAction.new("saved-search", GLib.VariantType.new("i"))
        a.connect("activate", lambda _a, p: self.guard(lambda: self.run_saved_search(p.get_int32())))
        self.add_action(a)

    def guard(self, fn):
        """Runs an action, showing errors instead of crashing."""
        try:
            fn()
        except RBKError as e:
            common.alert(self, str(e))
        except (sqlite3.Error, OSError) as e:
            traceback.print_exc()
            common.alert(self, _("Erreur"), str(e))

    def warn(self, warnings):
        warnings = [w for w in (warnings if isinstance(warnings, list) else [warnings]) if w]
        if warnings:
            common.alert(self, _("Attention"), "\n".join(warnings))

    def on_close(self, *_a):
        w, h = self.get_default_size()
        self.settings["window_sizes"][self.account.path] = [w, h]
        self.settings.save()
        self.account.close()
        self.app.account_closed(self)
        return False

    def on_select_all(self):
        self.selection.select_all()

    def on_new_op(self):
        from .editor import OperationEditor
        OperationEditor(self, None).present()

    def on_edit(self):
        op = self.single()
        if op:
            from .editor import OperationEditor
            OperationEditor(self, op).present()

    def on_duplicate(self):
        op = self.single()
        if op:
            self.account.duplicate(op.id)
            self.refresh()

    def on_delete(self):
        ops = self.selected()
        if not ops:
            return common.alert(self, _("Sélectionnez une opération."))
        linked = any(o.is_transfer for o in ops)

        def doit():
            self.warn(self.account.delete([o.id for o in ops]))
            self.refresh()
        common.confirm(self, _("Effacer {n} opération(s) ?").format(n=len(ops)),
                       _("Cette opération est irréversible.") +
                       ("\n" + _("Les virements internes seront aussi effacés dans l'autre compte.") if linked else ""),
                       doit, yes=_("Effacer"), destructive=True)

    def on_point_toggled(self, op, active):
        if self.account.readonly:
            return
        status = POINTED if active else ENGAGED
        if op.status == status:
            return

        def apply():
            self.guard(lambda: self.warn(self.account.set_status([op.id], status, self.settings["mirror_pointing"])))
            self.refresh()
            return False
        GLib.idle_add(apply)

    def on_toggle_point(self):
        ops = self.selected()
        if not ops:
            return
        status = ENGAGED if all(o.status == POINTED for o in ops) else POINTED
        self.warn(self.account.set_status([o.id for o in ops], status, self.settings["mirror_pointing"]))
        self.refresh()

    def on_context_menu(self, gesture, _n, x, y):
        menu = Gio.Menu()
        for text, action in ((_("Modifier…"), "win.edit"), (_("Dupliquer"), "win.duplicate"),
                             (_("Pointer / dépointer"), "win.toggle-point"), (_("Effacer…"), "win.delete")):
            menu.append(text, action)
        sec = Gio.Menu()
        for text, action in ((_("Changement groupé…"), "win.grouped-change"), (_("Joindre un fichier…"), "win.attach"),
                             (_("Lire le fichier joint"), "win.open-attachment"), (_("Lire la note jointe"), "win.read-note")):
            sec.append(text, action)
        menu.append_section(None, sec)
        pop = Gtk.PopoverMenu.new_from_model(menu)
        pop.set_parent(self.view)
        rect = Gdk_rect(x, y)
        pop.set_pointing_to(rect)
        pop.set_has_arrow(False)
        pop.connect("closed", lambda p: GLib.idle_add(p.unparent))
        pop.popup()

    def on_attach(self):
        op = self.single()
        if not op:
            return

        def chosen(path):
            op.link_file = hfs.to_hfs(path)
            self.warn(self.account.update(op))
            self.refresh()
        common.open_file(self, _("Joindre un fichier"), chosen, folder=self.settings["attachments_dir"] or None)

    def on_open_attachment(self):
        op = self.single()
        if not op:
            return
        if not op.link_file:
            return common.alert(self, _("Cette opération n'a pas de pièce jointe."))
        path = hfs.resolve(op.link_file, self.account.path)
        if not path and self.settings["attachments_dir"]:
            cand = os.path.join(self.settings["attachments_dir"], hfs.file_name(op.link_file))
            path = cand if os.path.exists(cand) else None
        if not path:
            return common.alert(self, _("Pièce jointe introuvable"),
                                _("Le fichier « {name} » n'a pas été trouvé. Placez-le à côté du compte ou dans le "
                                  "dossier des pièces jointes (Préférences).").format(name=hfs.file_name(op.link_file)))
        common.open_uri(path, self)

    def on_read_note(self):
        op = self.single()
        if not op:
            return
        if not op.note:
            return common.alert(self, _("Cette opération n'a pas de note."))
        d = common.Dialog(self, _("Note"), 360, 240)
        tv = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD)
        tv.get_buffer().set_text(op.note)
        d.content.append(common.scrolled(tv, 160))
        d.add_button(_("Fermer"), suggested=True)
        d.present()

    def on_config(self, page):
        from .config import ConfigDialog
        ConfigDialog(self, page).present()

    def on_search(self):
        from .search import SearchDialog
        SearchDialog(self).present()

    def on_show_all(self):
        self.filter_ids = None
        self.filter_name = ""
        self.refresh()

    def run_saved_search(self, i):
        s = self.settings["saved_searches"][i]
        c = logic.Criteria.from_dict(s["criteria"])
        self.apply_filter(logic.search(self.account.operations, self.account.splits, c), s["name"])

    def on_parameters(self):
        from .params import ParametersDialog
        ParametersDialog(self).present()

    def on_balance(self):
        from .balance import BalanceSetupDialog
        BalanceSetupDialog(self, [self.account]).present()

    def on_import(self):
        from .importer import ImportDialog
        ImportDialog(self).present()

    def on_auto_point(self):
        from .importer import AutoPointDialog
        AutoPointDialog(self).present()

    def on_export(self):
        from ..statements import export_csv, ENCODINGS
        ops = self.selected() if len(self.selected()) > 1 else self.account.operations

        def save(path):
            text = export_csv(ops, self.settings["csv_separator"], self.settings["csv_delimiter"])
            with open(path, "w", encoding=ENCODINGS.get(self.settings["csv_encoding"], "utf-8"), errors="replace") as f:
                f.write(text)
        common.save_file(self, _("Exporter"), self.account.name + ".csv", save)

    def on_save_copy(self):
        def save(path):
            self.account.file.copy_to(path)
        common.save_file(self, _("Enregistrer une copie"), os.path.basename(rbk.backup_path(self.account.path)), save,
                         folder=self.settings["backup_dir"] or os.path.dirname(self.account.path))

    def on_print(self):
        from .printing import PrintSetupDialog
        PrintSetupDialog(self, None).present()

    def on_print_selection(self):
        ops = self.selected()
        if not ops and self.filter_ids is not None:
            ops = [o for o in self.account.operations if o.id in self.filter_ids]
        if not ops:
            return common.alert(self, _("Sélectionnez des opérations, ou faites une recherche."))
        from .printing import print_operations
        print_operations(self, ops, _("Sélection"), selection=True)

    def on_print_rib(self):
        from .printing import print_rib
        print_rib(self)

    def on_deposit(self):
        from .deposit import DepositDialog
        DepositDialog(self).present()

    def on_grouped_change(self):
        from .utilities import GroupedChangeDialog
        if len(self.selected()) < 2:
            return common.alert(self, _("Sélectionnez au moins deux opérations."))
        GroupedChangeDialog(self).present()

    def util(self, name):
        from . import utilities
        getattr(utilities, name)(self)

    def on_add_to_global(self):
        p = self.account.path
        if p not in self.settings["global_accounts"]:
            self.settings["global_accounts"].append(p)
            self.settings.save()
        if not self.app.global_window:
            self.app.on_global()
        else:
            self.app.global_window.refresh()

    def on_bank_site(self):
        url = self.account.file.load_bank().webaddress.strip()
        if not url:
            return common.alert(self, _("Aucune adresse web n'est renseignée dans les paramètres du compte."))
        common.open_uri(url if "://" in url else "https://" + url, self)

    # -- scheduled operations at opening ------------------------------------------------------------

    def run_scheduled(self):
        if self.account.readonly:
            return False
        created, updated = self.account.due_scheduled()
        if not created:
            return False
        from .utilities import ScheduledDueDialog
        ScheduledDueDialog(self, created, updated).present()
        return False


def Gdk_rect(x, y):
    from gi.repository import Gdk
    r = Gdk.Rectangle()
    r.x, r.y, r.width, r.height = int(x), int(y), 1, 1
    return r
