"""Application: menus, accelerators, opening accounts, global state."""

import os
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from .. import APP_ID, APP_NAME, __version__, account as account_mod, rbk  # noqa: E402
from ..account import Account  # noqa: E402
from ..i18n import _, set_language, language  # noqa: E402
from ..settings import Settings  # noqa: E402
from . import common  # noqa: E402

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "docs")

# (menu label, action, accelerator) — None = separator; a list = submenu (title, items)
MENUS = lambda: [  # noqa: E731
    (_("Fichier"), [
        (_("Créer un compte…"), "app.new", "<Control><Shift>n"),
        (_("Ouvrir un compte…"), "app.open", "<Control>o"),
        ("RECENT",),
        (_("Fermer"), "win.close", "<Control>w"),
        (_("Effacer un compte…"), "app.delete-account", None),
        None,
        (_("Importer…"), "win.import", "<Control>i"),
        (_("Exporter…"), "win.export", "<Control>e"),
        (_("Enregistrer une copie…"), "win.save-copy", None),
        None,
        (_("Imprimer…"), "win.print", "<Control>p"),
        (_("Imprimer la sélection…"), "win.print-selection", "<Control><Alt>p"),
        None,
        (_("Réinitialiser les préférences…"), "app.reset-prefs", None),
        (_("Quitter"), "app.quit", "<Control>q"),
    ]),
    (_("Édition"), [
        (_("Tout sélectionner"), "win.select-all", "<Control>a"),
        None,
        (_("Préférences…"), "app.preferences", "<Control>comma"),
    ]),
    (_("Compte"), [
        (_("Nouvelle opération"), "win.new-op", "<Control>n"),
        (_("Dupliquer"), "win.duplicate", "<Control>d"),
        (_("Modifier…"), "win.edit", "<Control><Shift>m"),
        (_("Effacer…"), "win.delete", "<Control><Shift>Delete"),
        (_("Pointer / dépointer"), "win.toggle-point", "<Control>t"),
        None,
        (_("Remise de chèques…"), "win.deposit", "<Control>r"),
        (_("Joindre un fichier…"), "win.attach", "<Control>j"),
        (_("Lire le fichier joint"), "win.open-attachment", "<Control><Shift>j"),
        (_("Lire la note jointe"), "win.read-note", "<Control>l"),
        None,
        (_("Postes…"), "win.config::posts", None),
        (_("Groupes de postes…"), "win.config::groups", None),
        (_("Modes de paiement…"), "win.config::modes", None),
        (_("Chéquiers…"), "win.config::checkbooks", None),
        (_("Cartes…"), "win.config::cards", None),
        (_("Opérations prédéfinies…"), "win.config::predefined", None),
        (_("Opérations programmées…"), "win.config::scheduled", None),
        None,
        (_("Chercher…"), "win.search", "<Control>f"),
        (_("Tout afficher"), "win.show-all", "<Control><Shift>f"),
        None,
        (_("Paramètres du compte…"), "win.parameters", "<Control>k"),
        (_("Imprimer un RIB…"), "win.print-rib", "<Control><Shift>r"),
        (_("Balance des postes…"), "win.balance", "<Control>b"),
        (_("Pointage automatique…"), "win.auto-point", "<Control>asterisk"),
    ]),
    (_("Utilitaires"), [
        (_("Changement groupé…"), "win.grouped-change", "<Control>g"),
        (_("Renommer un poste…"), "win.rename-post", None),
        (_("Renommer un mode de paiement…"), "win.rename-mode", None),
        (_("Supprimer les doublons…"), "win.duplicates", None),
        None,
        (_("Correction du solde pointé…"), "win.correct-balance", None),
        (_("Correction des soldes initiaux…"), "win.initial-balances", None),
        (_("Conversion de devise…"), "win.convert", None),
        None,
        (_("Prévisions…"), "win.forecasts", "<Control><Shift>v"),
        (_("Vérification des cartes…"), "win.check-cards", None),
        (_("Historique des libellés…"), "win.label-history", "<Control><Shift>h"),
        None,
        (_("Ajouter dans la fenêtre globale"), "win.add-to-global", "<Control><Shift>a"),
        (_("Purge des écritures…"), "win.purge", None),
        (_("Vérifier le fichier…"), "win.check-file", None),
        (_("Mot de passe…"), "win.password", None),
    ]),
    (_("Contact"), [
        (_("Se connecter à ma banque"), "win.bank-site", None),
    ]),
    (_("Fenêtre"), [
        (_("Ouvrir / fermer la fenêtre globale"), "app.global", "<Control><Shift>w"),
    ]),
    (_("Aide"), [
        (_("Manuel de l'utilisateur"), "app.manual", "F1"),
        (_("À propos de RealBank"), "app.about", None),
    ]),
]


class Application(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN | Gio.ApplicationFlags.NON_UNIQUE)
        self.settings = Settings()
        set_language(self.settings["language"])
        self.windows = {}          # path -> AccountWindow
        self.global_window = None
        self.css = None
        account_mod.linked_file_changed = self.linked_file_changed

    # -- startup -------------------------------------------------------------------------------

    def do_startup(self):
        Gtk.Application.do_startup(self)
        GLib.set_application_name(APP_NAME)
        icons = os.path.join(os.path.dirname(DOCS), "data", "icons")
        if os.path.isdir(icons):  # running from the source tree
            Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(icons)
        Gtk.Window.set_default_icon_name(APP_ID)
        self.apply_css()
        for name, cb in (("new", self.on_new), ("open", self.on_open), ("delete-account", self.on_delete_account),
                         ("reset-prefs", self.on_reset_prefs), ("quit", self.on_quit), ("preferences", self.on_prefs),
                         ("global", self.on_global), ("manual", self.on_manual), ("about", self.on_about),
                         ("clear-recent", self.on_clear_recent)):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda _a, _p, cb=cb: cb())
            self.add_action(a)
        a = Gio.SimpleAction.new("open-recent", GLib.VariantType.new("s"))
        a.connect("activate", lambda _a, p: self.open_account(p.get_string()))
        self.add_action(a)
        self.build_menubar()

    def build_menubar(self):
        bar = Gio.Menu()
        for title, items in MENUS():
            menu = Gio.Menu()
            section = Gio.Menu()
            for it in items:
                if it is None:
                    menu.append_section(None, section)
                    section = Gio.Menu()
                elif it == ("RECENT",):
                    self.recent_menu = Gio.Menu()
                    section.append_submenu(_("Ouvrir un compte récent"), self.recent_menu)
                else:
                    label_, action, accel = it
                    section.append(label_, action)
                    if accel:
                        self.set_accels_for_action(action, [accel] + (["Delete"] if action == "win.delete" else []))
            menu.append_section(None, section)
            bar.append_submenu(title, menu)
        self.set_menubar(bar)
        self.refresh_recent()

    def refresh_recent(self):
        self.recent_menu.remove_all()
        sec = Gio.Menu()
        for p in self.settings["recent"]:
            item = Gio.MenuItem.new(os.path.basename(p), None)
            item.set_action_and_target_value("app.open-recent", GLib.Variant.new_string(p))
            sec.append_item(item)
        self.recent_menu.append_section(None, sec)
        clear = Gio.Menu()
        clear.append(_("Effacer le menu"), "app.clear-recent")
        self.recent_menu.append_section(None, clear)

    def apply_css(self):
        s = self.settings
        css = f"""
        .st-bank {{ color: {s['color_bank']}; }}
        .st-engaged {{ color: {s['color_engaged']}; }}
        .st-planned {{ color: {s['color_planned']}; }}
        .rd-income {{ color: {s['color_income']}; }}
        .rd-expense {{ color: {s['color_expense']}; }}
        .bal-bank {{ color: {s['color_bank']}; font-weight: bold; font-size: 120%; }}
        .bal-engaged {{ color: {s['color_engaged']}; font-weight: bold; font-size: 120%; }}
        .bal-planned {{ color: {s['color_planned']}; font-weight: bold; font-size: 120%; }}
        .split {{ font-style: italic; }}
        .over-budget {{ background-color: #f6c1c1; color: #000; }}
        .in-budget {{ background-color: #c8ecc8; color: #000; }}
        .total-row {{ font-weight: bold; }}
        .ops row:nth-child(even) {{ background-color: {s['alternate_color'] if s['alternate_rows'] else 'transparent'}; }}
        .ops row.future {{ background-color: {s['future_color']}; }}
        .balance-box {{ padding: 6px; border-radius: 6px; background-color: alpha(currentColor, 0.05); }}
        """
        if s.get("font"):
            from gi.repository import Pango
            fd = Pango.FontDescription.from_string(s["font"])
            css += f".ops {{ font-family: '{fd.get_family()}'; font-size: {max(6, fd.get_size() // Pango.SCALE)}pt; }}"
        if self.css is None:
            self.css = Gtk.CssProvider()
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.css.load_from_string(css)

    def do_activate(self):
        opened = False
        if self.settings["auto_open_enabled"] and self.settings["auto_open_path"]:
            p = self.settings["auto_open_path"]
            if os.path.exists(p):
                opened = self.open_account(p)
            else:
                common.alert(None, _("Le compte à ouvrir au démarrage est introuvable."), p)
        if self.settings["global_window_at_start"]:
            self.on_global()
            opened = True
        if not opened:
            self.show_welcome()

    def do_open(self, files, _n, _hint):
        for f in files:
            self.open_account(f.get_path())

    def show_welcome(self):
        from .welcome import WelcomeWindow
        win = WelcomeWindow(self)
        win.present()

    # -- accounts ---------------------------------------------------------------------------------

    def open_account(self, path, readonly=False):
        from .account_window import AccountWindow
        path = os.path.abspath(path)
        if path in self.windows:
            self.windows[path].present()
            common.alert(self.windows[path], _("Ce compte est déjà ouvert."))
            return True
        if not os.path.exists(path):
            common.alert(self.get_active_window(), _("Compte introuvable"),
                         _("Le fichier « {path} » a été déplacé, renommé ou supprimé.").format(path=path))
            self.settings["recent"] = [p for p in self.settings["recent"] if p != path]
            self.settings.save()
            self.refresh_recent()
            return False
        try:
            probe = rbk.RBKFile(path, readonly=True)
            protected = probe.password_enabled()
            probe.close()
        except rbk.RBKError as e:
            common.alert(self.get_active_window(), _("Impossible d'ouvrir ce fichier"),
                         _("« {name} » n'est pas un compte RealBank lisible ({err}).").format(name=os.path.basename(path), err=e))
            return False
        if protected and not readonly:
            def choice(i):
                if i == 1:
                    self._open(path, True)
                elif i == 2:
                    self._open(path, False)
                elif i == 3:
                    rbk.backup(path, self.settings["backup_dir"] or None)
                    f = rbk.RBKFile(path)
                    f.remove_password()
                    f.close()
                    self._open(path, False)
            common.choose(self.get_active_window(), _("Compte protégé par un mot de passe"),
                          _("Ce compte était protégé par un mot de passe dans RealBank. Le mot de passe ne chiffre pas "
                            "les données : il ne faisait que bloquer l'ouverture dans RealBank Mac, et RealBank ne sait pas "
                            "le vérifier. Vous pouvez ouvrir le compte en lecture seule, l'ouvrir en conservant la "
                            "protection (RealBank la demandera toujours), ou retirer la protection (une copie de sécurité "
                            "est faite avant)."),
                          [_("Annuler"), _("Lecture seule"), _("Ouvrir"), _("Retirer la protection")], choice)
            return True
        return self._open(path, readonly)

    def _open(self, path, readonly):
        from .account_window import AccountWindow
        if self.settings["backup_on_open"] and not readonly:
            try:
                rbk.backup(path, self.settings["backup_dir"] or None)
            except OSError as e:
                common.alert(None, _("La copie de sécurité a échoué."), str(e))
        try:
            acc = Account(path, readonly=readonly)
        except rbk.RBKError as e:
            common.alert(self.get_active_window(), _("Impossible d'ouvrir ce fichier"), str(e))
            return False
        win = AccountWindow(self, acc)
        self.windows[path] = win
        self.settings.add_recent(path)
        self.refresh_recent()
        win.present()
        GLib.idle_add(win.run_scheduled)
        for w in self.get_windows():
            if getattr(w, "is_welcome", False):
                w.close()
        if self.global_window:
            self.global_window.refresh()
        return True

    def account_closed(self, win):
        self.windows.pop(win.account.path, None)
        if self.global_window:
            self.global_window.refresh()

    def linked_file_changed(self, path):
        win = self.windows.get(os.path.abspath(path))
        if win:
            GLib.idle_add(win.reload)
        if self.global_window:
            GLib.idle_add(self.global_window.refresh)

    def account_changed(self, win):
        if self.global_window:
            self.global_window.refresh()

    # -- actions ------------------------------------------------------------------------------------

    def on_new(self):
        from .params import CreateAccountDialog
        CreateAccountDialog(self, self.get_active_window()).present()

    def on_open(self):
        common.open_file(self.get_active_window(), _("Ouvrir un compte"), self.open_account,
                         [common.RBK_FILTER(), common.ALL_FILTER()], self.settings.default_folder())

    def on_delete_account(self):
        def chosen(path):
            path = os.path.abspath(path)
            if path in self.windows:
                common.alert(self.get_active_window(), _("Fermez d'abord ce compte."))
                return

            def doit():
                try:
                    Gio.File.new_for_path(path).trash(None)
                except GLib.Error:
                    os.remove(path)
                self.settings["recent"] = [p for p in self.settings["recent"] if p != path]
                self.settings["global_accounts"] = [p for p in self.settings["global_accounts"] if p != path]
                self.settings.save()
                self.refresh_recent()
                if self.global_window:
                    self.global_window.refresh()
            common.confirm(self.get_active_window(), _("Effacer le compte « {name} » ?").format(name=os.path.basename(path)),
                           _("Le fichier est placé dans la corbeille."), doit, yes=_("Effacer"))
        common.open_file(self.get_active_window(), _("Effacer un compte"), chosen, [common.RBK_FILTER()],
                         self.settings.default_folder())

    def on_clear_recent(self):
        self.settings["recent"] = []
        self.settings.save()
        self.refresh_recent()

    def on_reset_prefs(self):
        def doit():
            self.settings.reset()
            self.apply_css()
            for w in self.windows.values():
                w.refresh()
        common.confirm(self.get_active_window(), _("Réinitialiser les préférences ?"),
                       _("Les fichiers comptes ne sont pas modifiés."), doit)

    def on_quit(self):
        for w in list(self.get_windows()):
            w.close()
        self.quit()

    def on_prefs(self):
        from .prefs import PreferencesDialog
        PreferencesDialog(self, self.get_active_window()).present()

    def preferences_changed(self, language_changed=False):
        self.settings.save()
        self.apply_css()
        for w in self.windows.values():
            w.refresh()
        if self.global_window:
            self.global_window.refresh()
        if language_changed:
            common.alert(self.get_active_window(), _("La langue sera appliquée au prochain démarrage de RealBank."))

    def on_global(self):
        from .global_window import GlobalWindow
        if self.global_window:
            self.global_window.close()
            return
        self.global_window = GlobalWindow(self)
        self.global_window.present()

    def on_manual(self):
        name = "manuel-utilisateur.md" if language() == "fr" else "user-manual.md"
        for folder in (DOCS, os.path.join(sys.prefix, "share", "doc", "realbank")):
            p = os.path.join(folder, name)
            if os.path.exists(p):
                common.open_uri(p, self.get_active_window())
                return
        common.alert(self.get_active_window(), _("Manuel introuvable"), name)

    def on_about(self):
        d = Gtk.AboutDialog(transient_for=self.get_active_window(), modal=True)
        d.set_program_name(APP_NAME)
        d.set_version(__version__)
        d.set_logo_icon_name(APP_ID)
        d.set_comments(_("Gestion de comptes bancaires personnels, compatible avec les fichiers RealBank (.rbk)."))
        d.set_license_type(Gtk.License.GPL_3_0)
        d.set_authors(["Nathanaël"])
        d.add_credit_section(_("Remerciements"), [
            _("Pierre-Jean Goulier, auteur de RealBank pour Mac OS X"),
            _("MacBanque (github.com/jyleseigneur/MacBanque), pour la documentation du format des fichiers")])
        d.present()


def main(argv=None):
    app = Application()
    return app.run(argv if argv is not None else sys.argv)
