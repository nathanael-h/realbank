"""Utilities menu and the scheduled-operations confirmation."""

import collections
import datetime as dt
import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import logic, rbk  # noqa: E402
from ..i18n import _, status_label  # noqa: E402
from ..rbk import Balances, POINTED, r2  # noqa: E402
from . import common  # noqa: E402
from .common import Row, text_column, check_column  # noqa: E402


class GroupedChangeDialog(common.Dialog):
    def __init__(self, win):
        super().__init__(win, _("Changement groupé"), 520, -1)
        self.win = win
        acc = win.account
        self.ops = win.selected()
        self.content.append(common.label(_("{n} opérations sélectionnées. Les virements internes ne sont pas modifiés.").format(
            n=len(self.ops)), wrap=True))
        g = common.grid()
        self.on = {}

        def row(key, title, widget):
            cb = Gtk.CheckButton(label=title)
            self.on[key] = cb
            g.attach(cb, 0, g._row, 1, 1)
            g.attach(widget, 1, g._row, 1, 1)
            g._row += 1
        self.replace = common.entry(width=16, placeholder=_("texte à remplacer (vide = tout)"))
        self.label = common.entry(width=16, placeholder=_("nouveau texte"))
        row("label", _("Libellé"), common.hbox(self.replace, self.label))
        self.date = common.DateEntry()
        row("date", _("Date"), self.date)
        self.post = common.dropdown(acc.post_names(), allow_empty=True)
        row("post", _("Poste"), self.post)
        self.mode = common.dropdown(acc.mode_names(), allow_empty=True)
        row("mode", _("Mode"), self.mode)
        self.ref = common.entry(width=16)
        row("reference", _("Référence"), self.ref)
        self.status = common.dropdown([status_label(i) for i in range(3)])
        row("status", _("Statut"), self.status)
        self.note = common.entry(width=30)
        row("note", _("Note"), self.note)
        self.content.append(g)
        self.add_button(_("Annuler"))
        self.add_button(_("Appliquer"), self.apply, suggested=True)

    def apply(self):
        on = lambda k: self.on[k].get_active()  # noqa: E731
        self.win.account.grouped_change(
            [o.id for o in self.ops],
            label=self.label.get_text() if on("label") else None,
            replace=(self.replace.get_text() or None) if on("label") else None,
            date=self.date.get_date() if on("date") else None,
            post=common.dd_value(self.post) if on("post") else None,
            mode=common.dd_value(self.mode) if on("mode") else None,
            status=self.status.get_selected() if on("status") else None,
            reference=self.ref.get_text() if on("reference") else None,
            note=self.note.get_text() if on("note") else None)
        self.win.refresh()


class ScheduledDueDialog(common.Dialog):
    """At opening: the scheduled operations due (catching up missed ones), to confirm."""

    def __init__(self, win, created, updated):
        super().__init__(win, _("Opérations programmées"), 760, 420)
        self.win, self.created, self.updated = win, created, updated
        self.items = [[True, s, op] for s, op in created]
        money = win.settings.money
        self.content.append(common.label(_("Ces opérations programmées sont arrivées à échéance. Décochez celles à ne pas "
                                           "enregistrer (elles ne seront plus proposées)."), wrap=True))
        needs = [it for it in self.items if logic.needs_answer(it[1].label)]
        self.answers = {}
        for it in needs:
            e = common.entry(width=20)
            self.answers[id(it)] = e
            self.content.append(common.hbox(common.label(_("Valeur de <?> pour « {name} » du {d}").format(
                name=it[1].name, d=common.fmt_date(it[2].date))), e))
        cols = [check_column("", lambda it: it[0], lambda it, v: it.__setitem__(0, v)),
                text_column(_("Date"), lambda it: common.fmt_date(it[2].date), width=100),
                text_column(_("Libellé"), lambda it: it[2].label, expand=True),
                text_column(_("Poste"), lambda it: it[2].post, width=120),
                text_column(_("Montant"), lambda it: money(it[2].amount), xalign=1.0, width=110),
                text_column(_("Virement vers"), lambda it: os.path.basename(rbk_name(it[1].target_account)), width=140)]
        view, _sel = common.column_view(common.store(self.items), cols)
        self.content.append(common.scrolled(view, 240))
        self.add_button(_("Plus tard"))
        self.add_button(_("Enregistrer"), self.save, suggested=True)

    def save(self):
        accepted = set()
        for i, it in enumerate(self.items):
            if it[0]:
                accepted.add(i)
            if id(it) in self.answers:
                it[2].label = logic.expand(it[1].label, it[2].date, self.answers[id(it)].get_text())
        self.win.warn(self.win.account.apply_scheduled(self.created, self.updated, accepted))
        self.win.refresh()


def rbk_name(hfs_path):
    from .. import hfs
    return hfs.file_name(hfs_path) if hfs_path else ""


def _ask(win, title, fields, on_ok, width=420, text=None):
    """Small form dialog: fields = [(label, widget)]."""
    d = common.Dialog(win, title, width, -1)
    if text:
        d.content.append(common.label(text, wrap=True))
    g = common.grid()
    for lab, w in fields:
        common.grid_row(g, lab, w)
    d.content.append(g)
    d.add_button(_("Annuler"))
    d.add_button(_("OK"), on_ok, suggested=True)
    d.present()
    return d


def rename_post(win):
    acc = win.account
    old = common.dropdown(acc.post_names())
    new = common.entry(width=24)

    def ok():
        o, n = common.dd_value(old), new.get_text().strip()
        if not n or n in acc.post_names():
            common.alert(win, _("Ce nom est vide ou déjà utilisé."))
            return True
        acc.rename_post(o, n)
        win.refresh()
    _ask(win, _("Renommer un poste"), [(_("Poste"), old), (_("Nouveau nom"), new)], ok,
         text=_("Le poste est renommé dans toutes les opérations, ventilations, groupes et opérations prédéfinies ou programmées."))


def rename_mode(win):
    acc = win.account
    old = common.dropdown([m.name for m in acc.modes if not m.reserved])
    new = common.entry(width=24)

    def ok():
        o, n = common.dd_value(old), new.get_text().strip()
        if not n or n in acc.mode_names():
            common.alert(win, _("Ce nom est vide ou déjà utilisé."))
            return True
        acc.rename_mode(o, n)
        win.refresh()
    _ask(win, _("Renommer un mode de paiement"), [(_("Mode"), old), (_("Nouveau nom"), new)], ok)


def duplicates(win):
    ids = logic.duplicates(win.account.operations)
    if not ids:
        return common.alert(win, _("Aucun doublon trouvé."))
    win.apply_filter(ids, _("Doublons"))
    win.selection.select_all()
    common.confirm(win, _("{n} doublon(s) trouvé(s)").format(n=len(ids)),
                   _("Les doublons (même date, libellé et montant qu'une autre opération) sont affichés et sélectionnés. "
                     "Les effacer ?"), lambda: (win.warn(win.account.delete(ids)), win.on_show_all()), yes=_("Effacer"))


def correct_balance(win):
    target = common.money_entry(win.account.balances.bank)

    def ok():
        win.account.correct_pointed_balance(common.entry_amount(target))
        win.refresh()
    _ask(win, _("Correction du solde pointé"), [(_("Solde réel de la banque"), target)], ok,
         text=_("Une opération pointée de mode « Fictif » est créée pour que le solde Banque soit égal au solde réel."))


def initial_balances(win):
    # RealBank computes the three balances from the initial bank balance only.
    e = common.money_entry(win.account.initial.bank)

    def ok():
        v = r2(common.entry_amount(e))
        win.account.set_initial_balances(Balances(v, v, v))
        win.refresh()
    _ask(win, _("Correction des soldes initiaux"), [(_("Solde initial"), e)], ok,
         text=_("Solde du compte avant la première opération."))


def convert(win):
    rate = common.entry("", 12, placeholder="6,55957")
    sym = common.entry(win.settings["currency"], 4)

    def ok():
        r = common.entry_amount(rate, 0)
        if r <= 0:
            common.alert(win, _("Taux invalide."))
            return True
        rbk.backup(win.account.path, win.settings["backup_dir"] or None)
        win.account.convert_currency(r)
        win.settings["currency"] = sym.get_text().strip()
        win.app.preferences_changed()
    _ask(win, _("Conversion de devise"), [(_("Multiplier tous les montants par"), rate), (_("Nouveau symbole"), sym)], ok,
         text=_("Tous les montants du compte sont convertis. Une copie de sécurité est faite avant."))


def forecasts(win):
    money = win.settings.money
    items = logic.forecasts(win.account.scheduled)
    bal = win.account.balances.planned
    rows = []
    for d, label, amount, _s in items:
        bal = r2(bal + amount)
        rows.append((d, label, amount, bal))
    d = common.Dialog(win, _("Prévisions"), 640, 420)
    d.content.append(common.label(_("Opérations programmées à venir ce mois-ci et le mois prochain, et solde prévu après chacune."),
                                  wrap=True))
    cols = [text_column(_("Date"), lambda r: common.fmt_date(r[0]), width=100),
            text_column(_("Libellé"), lambda r: r[1], expand=True),
            text_column(_("Montant"), lambda r: money(r[2]), xalign=1.0, width=110),
            text_column(_("Solde prévu"), lambda r: money(r[3]), xalign=1.0, width=120)]
    view, _sel = common.column_view(common.store(rows), cols)
    d.content.append(common.scrolled(view, 280))
    d.add_button(_("Fermer"), suggested=True)
    d.present()


def check_cards(win):
    acc = win.account
    money = win.settings.money
    lines = []
    for i, card in enumerate(acc.cards):
        modes = [m.name for m in acc.modes if m.type == rbk.TOOL_CARD and m.tool_index == i]
        for prev in (True, False):
            start, end = logic.card_period(card.due_day or 1, previous=prev)
            ops = [o for o in acc.operations if o.mode in modes and start <= o.date <= end]
            spent = r2(-sum(o.amount for o in ops))
            pending = r2(-sum(o.amount for o in ops if o.status != POINTED))
            over = card.monthly_limit and spent > card.monthly_limit
            lines.append(_("{card} — du {a} au {b} : {n} opérations, {s} dépensés, dont {p} non pointés{warn}").format(
                card=card.name, a=common.fmt_date(start), b=common.fmt_date(end), n=len(ops), s=money(spent),
                p=money(pending), warn=("  ⚠ " + _("plafond dépassé")) if over else ""))
        if card.expiry and card.expiry < dt.date.today() + dt.timedelta(days=60):
            lines.append(_("{card} expire le {d}.").format(card=card.name, d=common.fmt_date(card.expiry)))
    common.alert(win, _("Vérification des cartes"), "\n".join(lines) or _("Aucune carte n'est configurée."))


def label_history(win):
    counts = collections.Counter(o.label for o in win.account.operations if o.label)
    d = common.Dialog(win, _("Historique des libellés"), 480, 460)
    d.content.append(common.label(_("Libellés proposés pendant la saisie (désactivable dans les préférences)."), wrap=True))
    cols = [text_column(_("Libellé"), lambda r: r[0], expand=True),
            text_column(_("Utilisations"), lambda r: str(r[1]), xalign=1.0, width=100)]
    view, _sel = common.column_view(common.store(sorted(counts.items(), key=lambda kv: logic.fold(kv[0]))), cols)
    d.content.append(common.scrolled(view, 320))
    d.add_button(_("Fermer"), suggested=True)
    d.present()


def purge(win):
    acc = win.account
    before = common.DateEntry(dt.date(dt.date.today().year - 1, 12, 31))
    archive = Gtk.CheckButton(label=_("Archiver les opérations purgées dans un nouveau compte"), active=True)

    def ok():
        d = before.get_date()
        if not d:
            common.alert(win, _("Date invalide."))
            return True
        n = sum(1 for o in acc.operations if o.status == POINTED and o.date <= d)
        if not n:
            common.alert(win, _("Aucune opération pointée à cette date."))
            return True

        def run(path=None):
            rbk.backup(acc.path, win.settings["backup_dir"] or None)
            count = acc.purge(d, path)
            win.refresh()
            common.alert(win, _("{n} opérations purgées.").format(n=count),
                         _("Les soldes sont inchangés : le solde initial a été ajusté. Une copie de sécurité a été faite."))
        if archive.get_active():
            name = _("{name} archive {year}.rbk").format(name=acc.name, year=d.year)
            common.save_file(win, _("Archive des opérations purgées"), name, run, os.path.dirname(acc.path))
        else:
            common.confirm(win, _("Purger {n} opérations ?").format(n=n), _("Elles seront définitivement effacées."), run,
                           yes=_("Purger"))
    _ask(win, _("Purge des écritures"), [(_("Purger les opérations pointées jusqu'au"), before), ("", archive)], ok,
         text=_("Allège le compte en retirant les vieilles opérations pointées."))


def check_file(win):
    acc = win.account
    problems = []
    ok = acc.file.db.execute("PRAGMA integrity_check").fetchone()[0]
    if ok != "ok":
        problems.append(_("Base SQLite endommagée : {msg}").format(msg=ok))
    ids = {o.id for o in acc.operations}
    orphans = [s for s in acc.splits if s.parent_id not in ids]
    if orphans:
        problems.append(_("{n} lignes de ventilation orphelines.").format(n=len(orphans)))
    for o in acc.operations:
        if o.has_splits:
            total = r2(sum(s.amount for s in acc.splits_of(o.id)))
            if abs(total - o.amount) > 0.005:
                problems.append(_("Ventilation incorrecte : {d} {label} ({t} ≠ {a}).").format(
                    d=common.fmt_date(o.date), label=o.label, t=total, a=o.amount))
    posts, modes = set(acc.post_names()), set(acc.mode_names())
    unknown_posts = sorted({o.post for o in acc.operations if o.post and o.post not in posts})
    unknown_modes = sorted({o.mode for o in acc.operations if o.mode and o.mode not in modes})
    if unknown_posts:
        problems.append(_("Postes utilisés mais non configurés : {l}").format(l=", ".join(unknown_posts)))
    if unknown_modes:
        problems.append(_("Modes utilisés mais non configurés : {l}").format(l=", ".join(unknown_modes)))
    cached = acc.file.load_balances()[1]
    if cached != acc.balances:
        problems.append(_("Les soldes enregistrés pour RealBank étaient périmés ; ils ont été recalculés."))
        if not acc.readonly:
            acc.file.refresh_cached_balances()
    common.alert(win, _("Vérification du fichier"), "\n".join(problems) or _("Aucun problème détecté."))


def password(win):
    acc = win.account
    if not acc.file.password_enabled():
        return common.alert(win, _("Ce compte n'est pas protégé par un mot de passe."),
                            _("RealBank ne crée pas de mot de passe : celui de RealBank Mac ne chiffrait pas les données. "
                              "Pour protéger vos comptes, chiffrez votre dossier personnel ou le dossier des comptes."))

    def doit():
        rbk.backup(acc.path, win.settings["backup_dir"] or None)
        acc.file.remove_password()
        common.alert(win, _("Protection retirée."))
    common.confirm(win, _("Retirer la protection par mot de passe ?"),
                   _("RealBank ne demandera plus de mot de passe pour ce compte. Une copie de sécurité est faite avant."),
                   doit, yes=_("Retirer"))
