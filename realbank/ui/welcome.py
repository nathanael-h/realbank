"""Start window shown when no account is open."""

import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import APP_ID  # noqa: E402
from ..i18n import _  # noqa: E402
from . import common  # noqa: E402


class WelcomeWindow(Gtk.ApplicationWindow):
    is_welcome = True

    def __init__(self, app):
        super().__init__(application=app, title="RealBank", show_menubar=True)
        self.set_default_size(460, 420)
        box = common.vbox(spacing=10)
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(24)
        box.append(Gtk.Image(icon_name=APP_ID, pixel_size=96))
        box.append(common.label(_("Bienvenue dans RealBank"), bold=True, xalign=0.5))
        box.append(common.label(_("Ouvrez vos comptes RealBank (.rbk) ou créez-en un nouveau."), xalign=0.5, wrap=True))
        box.append(common.button(_("Ouvrir un compte…"), app.on_open, icon="document-open-symbolic", suggested=True))
        box.append(common.button(_("Créer un compte…"), app.on_new, icon="document-new-symbolic"))
        box.append(common.button(_("Mes comptes (fenêtre globale)"), app.on_global, icon="view-list-symbolic"))
        recent = [p for p in app.settings["recent"] if os.path.exists(p)][:6]
        if recent:
            box.append(common.label(_("Comptes récents"), bold=True))
            for p in recent:
                b = common.button(os.path.basename(p), lambda p=p: app.open_account(p), icon="x-office-document-symbolic")
                b.set_tooltip_text(p)
                box.append(b)
        self.set_child(common.scrolled(box, 380))
