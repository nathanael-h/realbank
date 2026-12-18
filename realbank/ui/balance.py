"""[Balance des postes]: totals per post and month against the budget, charts (bars, pie, balance curve)."""

import copy
import datetime as dt
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from .. import logic  # noqa: E402
from ..i18n import _  # noqa: E402
from ..rbk import Balances  # noqa: E402
from . import common  # noqa: E402
from .common import Row, text_column  # noqa: E402


def merged(accounts):
    """Operations, splits, posts and groups of several accounts with unique ids."""
    ops, subs, posts, groups, seen_p, seen_g = [], [], [], [], set(), set()
    initial = Balances()
    for k, acc in enumerate(accounts):
        base = k << 32
        for o in acc.operations:
            o2 = copy.copy(o)
            o2.id += base
            ops.append(o2)
        for s in acc.splits:
            s2 = copy.copy(s)
            s2.parent_id += base
            subs.append(s2)
        posts += [p for p in acc.posts if p.name not in seen_p and not seen_p.add(p.name)]
        groups += [g for g in acc.groups if g.name not in seen_g and not seen_g.add(g.name)]
        initial = Balances(initial.bank + acc.initial.bank, initial.engaged + acc.initial.engaged,
                           initial.planned + acc.initial.planned)
    return ops, subs, posts, groups, initial


class BalanceSetupDialog(common.Dialog):
    def __init__(self, win, accounts):
        super().__init__(win, _("Balance des postes"), 520, 560)
        self.win, self.accounts = win, accounts
        self.ops, self.subs, self.posts, self.groups, self.initial = merged(accounts)
        today = dt.date.today()
        g = common.grid()
        self.start = common.DateEntry(today.replace(month=1, day=1))
        self.end = common.DateEntry(today)
        common.grid_row(g, _("Du"), self.start)
        common.grid_row(g, _("Au"), self.end)
        self.pointed = Gtk.CheckButton(label=_("Opérations pointées seulement"))
        common.grid_row(g, "", self.pointed)
        self.content.append(g)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.checks = {}
        for p in self.posts:
            cb = Gtk.CheckButton(label=p.name, active=True)
            self.checks[p.name] = cb
            box.append(cb)
        self.content.append(common.frame(_("Postes"), common.scrolled(box, 260)))
        self.content.append(common.hbox(
            common.button(_("Tout cocher"), lambda: [c.set_active(True) for c in self.checks.values()]),
            common.button(_("Dépenses"), lambda: self.select_type(0)),
            common.button(_("Recettes"), lambda: self.select_type(1)),
            common.button(_("Aucun"), lambda: [c.set_active(False) for c in self.checks.values()])))
        self.add_button(_("Annuler"))
        self.add_button(_("Afficher"), self.show, suggested=True)

    def select_type(self, t):
        for p in self.posts:
            self.checks[p.name].set_active(p.type == t)

    def show(self):
        start, end = self.start.get_date(), self.end.get_date()
        if not start or not end or start > end:
            common.alert(self, _("Période invalide."))
            return True
        selected = [n for n, c in self.checks.items() if c.get_active()]
        pb = logic.post_balance(self.ops, self.subs, self.posts, self.groups, selected, start, end,
                                self.pointed.get_active())
        curve = logic.balance_curve(self.initial, self.ops, start, end)
        title = ", ".join(a.name for a in self.accounts)
        BalanceWindow(self.win, title, pb, curve).present()
        return None


class BalanceWindow(Gtk.Window):
    def __init__(self, parent, title, pb, curve):
        super().__init__(title=_("Balance des postes — {name}").format(name=title), transient_for=parent)
        self.set_default_size(1000, 620)
        self.pb, self.curve = pb, curve
        self.money = parent.settings.money if hasattr(parent, "settings") else parent.app.settings.money
        n = len(pb.months)
        nb = Gtk.Notebook()

        # table
        rows = []
        for l in pb.lines:
            rows.append(Row(l, [Row(m) for m in l.members]))
        total = logic.BalanceLine(_("Total"), False, [pb.month_total(i) for i in range(n)], 0.0, (0, 0, 0))
        rows.append(Row(total))
        model = Gtk.TreeListModel.new(common.store(rows), False, True,
                                      lambda r: common.store(r.children) if r.children else None)
        fmt = lambda v: "" if v is None else self.money(v)  # noqa: E731
        cols = [text_column(_("Poste"), lambda l: l.name, lambda l: ["total-row"] if l.is_group or l is total else [],
                            tree=True, width=200)]
        for i, m in enumerate(pb.months):
            cols.append(text_column(logic.month_title(m), lambda l, i=i: fmt(l.values[i]), lambda l, i=i: (
                [] if l.within_budget(i) is None else ["in-budget" if l.within_budget(i) else "over-budget"]),
                xalign=1.0, width=100))
        cols += [text_column(_("Total"), lambda l: self.money(l.total), xalign=1.0, width=110),
                 text_column(_("Moyenne"), lambda l: self.money(l.average(n)), xalign=1.0, width=110),
                 text_column(_("Budget"), lambda l: self.money(l.budget) if l.budget else "", xalign=1.0, width=110),
                 text_column(_("Résultat"), lambda l: f"{l.result(n) * 100:.0f} %" if l.budget else "", xalign=1.0, width=80)]
        view, _sel = common.column_view(model, cols)
        nb.append_page(common.scrolled(view, 400), Gtk.Label(label=_("Tableau")))
        nb.append_page(self.chart(self.draw_bars), Gtk.Label(label=_("Histogramme")))
        nb.append_page(self.chart(self.draw_pie), Gtk.Label(label=_("Camembert")))
        nb.append_page(self.chart(self.draw_curve), Gtk.Label(label=_("Évolution du solde")))
        self.set_child(nb)

    @staticmethod
    def chart(func):
        area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        area.set_draw_func(lambda _a, cr, w, h: func(cr, w, h))
        return area

    def _text(self, cr, x, y, s, align=0.0, size=11):
        cr.set_font_size(size)
        ext = cr.text_extents(s)
        cr.move_to(x - ext.width * align, y)
        cr.show_text(s)

    def draw_bars(self, cr, w, h):
        lines = self.pb.lines
        if not lines:
            return
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        n = len(self.pb.months) or 1
        values = [abs(l.average(n)) for l in lines]
        budgets = [abs(l.budget) for l in lines]
        top = max(values + budgets + [1])
        left, bottom, right, ytop = 70, h - 90, w - 20, 30
        slot = (right - left) / len(lines)
        cr.set_source_rgb(0, 0, 0)
        self._text(cr, left, 18, _("Moyenne mensuelle par poste (trait : budget)"))
        for i, l in enumerate(lines):
            x = left + i * slot + slot * 0.15
            bh = (bottom - ytop) * values[i] / top
            cr.set_source_rgb(*[c / 255 for c in l.color])
            cr.rectangle(x, bottom - bh, slot * 0.7, bh)
            cr.fill()
            if budgets[i]:
                by = bottom - (bottom - ytop) * budgets[i] / top
                cr.set_source_rgb(0.88, 0.1, 0.14)
                cr.set_line_width(2)
                cr.move_to(x - 4, by)
                cr.line_to(x + slot * 0.7 + 4, by)
                cr.stroke()
            cr.set_source_rgb(0, 0, 0)
            self._text(cr, x + slot * 0.35, bottom - bh - 4, self.money(l.average(n)), 0.5, 9)
            cr.save()
            cr.move_to(x + slot * 0.35, bottom + 10)
            cr.rotate(math.pi / 4)
            cr.set_font_size(10)
            cr.show_text(l.name[:24])
            cr.restore()
        cr.set_source_rgb(0.3, 0.3, 0.3)
        cr.move_to(left, bottom)
        cr.line_to(right, bottom)
        cr.stroke()

    def draw_pie(self, cr, w, h):
        lines = [l for l in self.pb.lines if abs(l.total) > 0.005]
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        total = sum(abs(l.total) for l in lines)
        if not total:
            return
        r = min(w * 0.6, h) / 2 - 20
        cx, cy = r + 20, h / 2
        a = -math.pi / 2
        for i, l in enumerate(lines):
            part = abs(l.total) / total
            cr.set_source_rgb(*[c / 255 for c in l.color])
            cr.move_to(cx, cy)
            cr.arc(cx, cy, r, a, a + part * 2 * math.pi)
            cr.close_path()
            cr.fill_preserve()
            cr.set_source_rgb(1, 1, 1)
            cr.stroke()
            a += part * 2 * math.pi
            ly = 30 + i * 20
            cr.set_source_rgb(*[c / 255 for c in l.color])
            cr.rectangle(cx + r + 30, ly - 11, 14, 14)
            cr.fill()
            cr.set_source_rgb(0, 0, 0)
            self._text(cr, cx + r + 50, ly, f"{l.name} — {self.money(l.total)} ({part * 100:.1f} %)")

    def draw_curve(self, cr, w, h):
        pts = self.curve
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        if len(pts) < 2:
            cr.set_source_rgb(0, 0, 0)
            self._text(cr, 20, 30, _("Pas assez d'opérations pointées sur la période."))
            return
        left, right, top, bottom = 90, w - 20, 30, h - 40
        d0, d1 = pts[0][0].toordinal(), max(pts[-1][0].toordinal(), pts[0][0].toordinal() + 1)
        vals = [v for _d, v in pts]
        lo, hi = min(vals + [0]), max(vals + [0])
        hi = hi if hi > lo else lo + 1
        X = lambda d: left + (right - left) * (d.toordinal() - d0) / (d1 - d0)  # noqa: E731
        Y = lambda v: bottom - (bottom - top) * (v - lo) / (hi - lo)  # noqa: E731
        cr.set_source_rgb(0.6, 0.6, 0.6)
        cr.move_to(left, Y(0))
        cr.line_to(right, Y(0))
        cr.stroke()
        cr.set_source_rgb(0, 0, 0)
        for v in (lo, hi):
            self._text(cr, left - 6, Y(v) + 4, self.money(v), 1.0, 9)
        self._text(cr, left, bottom + 20, common.fmt_date(pts[0][0]), 0.0, 9)
        self._text(cr, right, bottom + 20, common.fmt_date(pts[-1][0]), 1.0, 9)
        self._text(cr, left, 18, _("Solde pointé (banque)"))
        cr.set_source_rgb(0.1, 0.37, 0.71)
        cr.set_line_width(2)
        prev = None
        for d, v in pts:
            x, y = X(d), Y(v)
            if prev is None:
                cr.move_to(x, y)
            else:
                cr.line_to(x, prev)
                cr.line_to(x, y)
            prev = y
        cr.stroke()
