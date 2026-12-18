"""Preferences (RealBank's tabs: Démarrage, Affichage, Impression, Graphique, Autres)."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..i18n import _  # noqa: E402
from ..statements import ENCODINGS  # noqa: E402
from . import common  # noqa: E402


class PreferencesDialog(common.Dialog):
    def __init__(self, app, parent):
        super().__init__(parent, _("Préférences"), 620, 520)
        self.app = app
        self.s = app.settings
        self.getters = {}
        nb = Gtk.Notebook(vexpand=True)

        def page(title, rows):
            g = common.grid()
            for m in ("top", "bottom", "start", "end"):
                getattr(g, f"set_margin_{m}")(12)
            for r in rows:
                kind, key, lab = r[0], r[1], r[2]
                w = self.widget(kind, key, r[3] if len(r) > 3 else None, lab)
                if kind == "check":
                    g.attach(w, 0, g._row, 2, 1)
                    g._row += 1
                else:
                    common.grid_row(g, lab, w)
            nb.append_page(common.scrolled(g, 380), Gtk.Label(label=title))

        langs = [("auto", _("Langue du système")), ("fr", "Français"), ("en", "English")]
        page(_("Démarrage"), [
            ("choice", "language", _("Langue de l'interface"), langs),
            ("check", "auto_open_enabled", _("Ouvrir ce compte au démarrage :")),
            ("file", "auto_open_path", _("Compte")),
            ("check", "global_window_at_start", _("Ouvrir la fenêtre globale au démarrage")),
            ("check", "backup_on_open", _("Faire une copie de sécurité à chaque ouverture d'un compte")),
            ("folder", "backup_dir", _("Dossier des copies de sécurité")),
            ("folder", "accounts_dir", _("Dossier des comptes")),
        ])
        page(_("Affichage"), [
            ("font", "font", _("Police du tableau")),
            ("check", "grid_lines", _("Afficher la grille")),
            ("check", "alternate_rows", _("Lignes alternées")),
            ("color", "alternate_color", _("Couleur des lignes alternées")),
            ("check", "future_rows", _("Colorer les opérations futures")),
            ("color", "future_color", _("Couleur des opérations futures")),
            ("check", "newest_at_bottom", _("Opérations les plus récentes en bas")),
            ("choice", "color_mode", _("Couleurs du texte"), [("BEP", _("Banque / Engagé / Prévu")), ("RD", _("Recettes / Dépenses"))]),
            ("color", "color_bank", _("Couleur Banque (pointé)")),
            ("color", "color_engaged", _("Couleur Engagé")),
            ("color", "color_planned", _("Couleur Prévu")),
            ("color", "color_income", _("Couleur Recettes")),
            ("color", "color_expense", _("Couleur Dépenses")),
            ("text", "currency", _("Symbole monétaire")),
            ("check", "currency_after", _("Symbole après le montant")),
            ("check", "thousands", _("Séparateur des milliers")),
        ])
        page(_("Impression"), [
            ("font", "print_font", _("Police d'impression")),
            ("check", "print_headers", _("Imprimer les en-têtes de colonnes")),
            ("check", "print_hlines", _("Lignes horizontales")),
            ("check", "print_vlines", _("Lignes verticales")),
            ("check", "print_numbering", _("Numéroter les pages")),
            ("check", "print_timestamp", _("Imprimer la date et l'heure")),
        ])
        page(_("Autres"), [
            ("check", "label_history", _("Proposer les libellés déjà saisis (historique)")),
            ("check", "mirror_pointing", _("Répercussion du pointage : pointer aussi l'opération liée d'un virement interne")),
            ("folder", "attachments_dir", _("Dossier des pièces jointes")),
            ("folder", "downloads_dir", _("Dossier des relevés téléchargés")),
            ("text", "csv_separator", _("Séparateur CSV")),
            ("text", "csv_delimiter", _("Délimiteur de texte CSV")),
            ("choice", "csv_encoding", _("Encodage CSV"), [(k, k) for k in ENCODINGS]),
        ])
        self.content.append(nb)
        self.add_button(_("Annuler"))
        self.add_button(_("Enregistrer"), self.save, suggested=True)

    def widget(self, kind, key, options, label=None):
        v = self.s[key]
        if kind == "check":
            w = Gtk.CheckButton(label=label, active=bool(v))
            self.getters[key] = w.get_active
            return w
        if kind == "text":
            w = common.entry(v, 8)
            self.getters[key] = w.get_text
            return w
        if kind == "choice":
            keys = [k for k, _l in options]
            dd = common.dropdown([l for _k, l in options])
            dd.set_selected(keys.index(v) if v in keys else 0)
            self.getters[key] = lambda: keys[dd.get_selected()]
            return dd
        if kind == "color":
            b = common.color_button(v)
            self.getters[key] = lambda: common.rgb_hex(common.color_of(b))
            return b
        if kind == "font":
            b = Gtk.FontDialogButton(dialog=Gtk.FontDialog())
            if v:
                from gi.repository import Pango
                b.set_font_desc(Pango.FontDescription.from_string(v))
            self.getters[key] = lambda: b.get_font_desc().to_string() if b.get_font_desc() else ""
            return b
        if kind in ("file", "folder"):
            e = common.entry(v, 28)

            def pick():
                if kind == "file":
                    common.open_file(self, "", e.set_text, [common.RBK_FILTER()])
                else:
                    common.choose_folder(self, "", e.set_text)
            self.getters[key] = lambda: e.get_text().strip()
            return common.hbox(e, common.button("…", pick))
        raise ValueError(kind)

    def save(self):
        old_lang = self.s["language"]
        for key, get in self.getters.items():
            self.s[key] = get()
        self.app.preferences_changed(language_changed=self.s["language"] != old_lang)
