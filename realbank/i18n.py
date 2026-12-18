"""French / English interface. Source strings are French (RealBank's language); `_()` returns the
English translation when the interface language is English. tests/test_i18n.py checks that every
string passed to `_()` in the code has an English entry in en.py."""

import locale
import os

_lang = None


def detect():
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var)
        if v:
            return "fr" if v.lower().startswith("fr") else "en"
    try:
        code = locale.getlocale()[0] or ""
    except ValueError:
        code = ""
    return "fr" if code.lower().startswith("fr") else "en"


def set_language(lang):
    """lang: "fr", "en" or "auto"."""
    global _lang
    _lang = detect() if lang in (None, "", "auto") else lang


def language():
    if _lang is None:
        set_language("auto")
    return _lang


def _(text):
    if language() == "fr":
        return text
    from .en import EN
    return EN.get(text, text)


def month_names():
    return [_(m) for m in ("Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août",
                           "Septembre", "Octobre", "Novembre", "Décembre")]


def status_label(status):
    return [_("Pointé"), _("Engagé"), _("Prévu")][status] if 0 <= status <= 2 else "?"


def kind_label(kind):
    return _("Crédit") if kind == 1 else _("Débit")


def unit_label(unit):
    return [_("Jours"), _("Semaines"), _("Mois"), _("Trimestres"), _("Années")][unit] if 0 <= unit <= 4 else "?"


def tool_label(tool):
    return [_("Autre"), _("Chèque"), _("Carte")][tool] if 0 <= tool <= 2 else "?"
