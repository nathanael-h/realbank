"""Account creation and [Paramètres du compte]: owner, bank, RIB / IBAN, initial balance."""

import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import logic  # noqa: E402
from ..i18n import _  # noqa: E402
from ..rbk import RBKFile, Owner, Bank  # noqa: E402
from . import common  # noqa: E402

OWNER = lambda: [("title", _("Civilité")), ("name", _("Nom")), ("first", _("Prénom")), ("address", _("Adresse")),  # noqa: E731
                 ("zipcode", _("Code postal")), ("city", _("Ville")), ("perso1", _("Note 1")), ("perso2", _("Note 2"))]
BANK = lambda: [("name", _("Banque")), ("contact", _("Conseiller")), ("phone", _("Téléphone")),  # noqa: E731
                ("address1", _("Adresse")), ("address2", _("Adresse (suite)")), ("zipcode", _("Code postal")),
                ("city", _("Ville")), ("webaddress", _("Site web")), ("domiciliation", _("Domiciliation"))]
RIB = lambda: [("code", _("Code banque")), ("teller", _("Code guichet")), ("account", _("N° de compte")),  # noqa: E731
               ("key", _("Clé RIB")), ("iban1", _("IBAN")), ("iban2", _("IBAN (suite)")), ("bic", _("BIC"))]


class AccountForm(Gtk.Box):
    def __init__(self, owner, bank):
        super().__init__(spacing=12)
        self.entries = {}
        for title, fields, obj, prefix in ((_("Titulaire"), OWNER(), owner, "o."), (_("Banque"), BANK(), bank, "b.")):
            g = common.grid()
            for attr, lab in fields:
                e = common.entry(getattr(obj, attr, ""), 24)
                self.entries[prefix + attr] = e
                common.grid_row(g, lab, e)
            if prefix == "b.":
                common.grid_row(g, "", common.label(_("Relevé d'identité bancaire"), bold=True))
                for attr, lab in RIB():
                    e = common.entry(getattr(obj, attr, ""), 24)
                    self.entries[prefix + attr] = e
                    common.grid_row(g, lab, e)
                self.rib_status = common.label("", css="dim-label")
                common.grid_row(g, "", common.hbox(common.button(_("Vérifier / calculer la clé"), self.check_rib),
                                                   self.rib_status))
            self.append(common.frame(title, g))

    def check_rib(self):
        e = self.entries
        key = logic.rib_key(e["b.code"].get_text(), e["b.teller"].get_text(), e["b.account"].get_text())
        msgs = []
        if key:
            if not e["b.key"].get_text().strip():
                e["b.key"].set_text(key)
            msgs.append(_("Clé RIB correcte") if e["b.key"].get_text().strip() == key else _("Clé RIB attendue : {key}").format(key=key))
        iban = (e["b.iban1"].get_text() + e["b.iban2"].get_text()).replace(" ", "")
        if iban:
            msgs.append(_("IBAN valide") if logic.iban_valid(iban) else _("IBAN invalide"))
        elif key:
            bban = (e["b.code"].get_text() + e["b.teller"].get_text() + e["b.account"].get_text() + key).replace(" ", "")
            digits = logic.iban_check_digits("FR", bban)
            if digits:
                e["b.iban1"].set_text("FR" + digits + bban)
                msgs.append(_("IBAN calculé"))
        self.rib_status.set_text(" · ".join(msgs))

    def values(self):
        o, b = Owner(), Bank()
        for k, e in self.entries.items():
            setattr(o if k.startswith("o.") else b, k[2:], e.get_text().strip())
        return o, b


class ParametersDialog(common.Dialog):
    def __init__(self, win):
        super().__init__(win, _("Paramètres du compte"), -1, -1)
        self.win = win
        f = win.account.file
        self.form = AccountForm(f.load_owner(), f.load_bank())
        self.content.append(self.form)
        self.add_button(_("Annuler"))
        self.add_button(_("Enregistrer"), self.save, suggested=True).set_sensitive(not win.account.readonly)

    def save(self):
        self.win.account.save_parameters(*self.form.values())


class CreateAccountDialog(common.Dialog):
    def __init__(self, app, parent):
        super().__init__(parent, _("Créer un compte"), -1, -1)
        self.app = app
        g = common.grid()
        self.name = common.entry(_("Mon compte"), 30)
        self.initial = common.money_entry(0)
        common.grid_row(g, _("Nom du compte"), self.name)
        common.grid_row(g, _("Solde initial"), self.initial)
        self.content.append(g)
        self.form = AccountForm(Owner(), Bank())
        self.content.append(self.form)
        self.add_button(_("Annuler"))
        self.add_button(_("Créer…"), self.create, suggested=True)

    def create(self):
        name = self.name.get_text().strip() or _("Mon compte")
        initial = common.entry_amount(self.initial)
        owner, bank = self.form.values()

        def chosen(path):
            if not path.lower().endswith(".rbk"):
                path += ".rbk"
            if os.path.exists(path):
                os.remove(path)  # the file dialog already asked to confirm the replacement
            RBKFile.create(path, owner, bank, initial).close()
            self.close()
            self.app.open_account(path)
        common.save_file(self, _("Enregistrer le nouveau compte"), name + ".rbk", chosen,
                         self.app.settings.default_folder(), [common.RBK_FILTER()])
        return True
