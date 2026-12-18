"""Printing (Gtk.PrintOperation): account statement, selection, RIB, cheque deposit slip."""

import datetime as dt

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Pango, PangoCairo  # noqa: E402

from .. import logic  # noqa: E402
from ..i18n import _, status_label  # noqa: E402
from . import common  # noqa: E402


class TablePrint:
    """Prints a title, header lines and a table, paginated, with the print preferences."""

    def __init__(self, settings, title, header, columns, rows, footer=""):
        self.s, self.title, self.header, self.columns, self.rows, self.footer = settings, title, header, columns, rows, footer

    def run(self, parent):
        op = Gtk.PrintOperation()
        op.set_job_name(self.title)
        op.set_embed_page_setup(True)
        op.connect("begin-print", self.begin)
        op.connect("draw-page", self.draw)
        try:
            op.run(Gtk.PrintOperationAction.PRINT_DIALOG, parent)
        except Exception as e:  # noqa: BLE001
            common.alert(parent, _("Impression impossible"), str(e))

    def layout(self, ctx, text, bold=False, size=None):
        lay = ctx.create_pango_layout()
        fd = Pango.FontDescription.from_string(self.s["print_font"] or "Sans 9")
        if size:
            fd.set_size(size * Pango.SCALE)
        if bold:
            fd.set_weight(Pango.Weight.BOLD)
        lay.set_font_description(fd)
        lay.set_text(text, -1)
        return lay

    def begin(self, op, ctx):
        h = ctx.get_height()
        self.line_h = self.layout(ctx, "Ag").get_pixel_size()[1] + 4
        head = self.line_h * (3 + len(self.header))
        self.per_page = max(1, int((h - head - self.line_h * 2) // self.line_h))
        op.set_n_pages(max(1, -(-len(self.rows) // self.per_page)))

    def draw(self, op, ctx, page):
        cr = ctx.get_cairo_context()
        w = ctx.get_width()
        y = 0

        def text(x, y, s, bold=False, width=None, align=0, size=None):
            lay = self.layout(ctx, s, bold, size)
            if width:
                lay.set_width(int(width * Pango.SCALE))
                lay.set_ellipsize(Pango.EllipsizeMode.END)
                lay.set_alignment(Pango.Alignment.RIGHT if align else Pango.Alignment.LEFT)
            cr.move_to(x, y)
            PangoCairo.show_layout(cr, lay)

        text(0, y, self.title, True, size=13)
        y += self.line_h * 1.6
        for h in self.header:
            text(0, y, h)
            y += self.line_h
        total_w = sum(c[1] for c in self.columns)
        xs, x = [], 0
        for c in self.columns:
            xs.append(x)
            x += w * c[1] / total_w
        if self.s["print_headers"]:
            for (name, weight, align), x0 in zip(self.columns, xs):
                text(x0 + 2, y, name, True, w * weight / total_w - 4, align)
            y += self.line_h
            cr.set_line_width(0.8)
            cr.move_to(0, y - 2)
            cr.line_to(w, y - 2)
            cr.stroke()
        top = y
        cr.set_line_width(0.3)
        for row in self.rows[page * self.per_page:(page + 1) * self.per_page]:
            for (name, weight, align), x0, v in zip(self.columns, xs, row):
                text(x0 + 2, y, str(v), False, w * weight / total_w - 4, align)
            y += self.line_h
            if self.s["print_hlines"]:
                cr.move_to(0, y - 2)
                cr.line_to(w, y - 2)
                cr.stroke()
        if self.s["print_vlines"]:
            for x0 in xs[1:]:
                cr.move_to(x0, top - self.line_h)
                cr.line_to(x0, y - 2)
                cr.stroke()
        foot = []
        if page == op.get_property("n-pages") - 1 and self.footer:
            text(0, y + 4, self.footer, True)
        if self.s["print_timestamp"]:
            foot.append(dt.datetime.now().strftime("%d/%m/%Y %H:%M"))
        if self.s["print_numbering"]:
            foot.append(_("Page {n}/{total}").format(n=page + 1, total=op.get_property("n-pages")))
        text(0, ctx.get_height() - self.line_h, "   ".join(foot))


def operation_rows(win, ops):
    money = win.settings.money
    running = win.account.running()
    return [[common.fmt_date(o.date), o.label, o.post, o.mode, o.reference,
             money(-o.amount) if o.amount < 0 else "", money(o.amount) if o.amount > 0 else "",
             "✓" if o.status == 0 else status_label(o.status)[:1], money(running.get(o.id, 0))]
            for o in logic.chronological(ops)]


def print_operations(win, ops, subtitle, selection=False):
    acc = win.account
    owner = acc.file.load_owner()
    b = acc.balances
    money = win.settings.money
    cols = [(_("Date"), 9, 0), (_("Libellé"), 26, 0), (_("Poste"), 12, 0), (_("Mode"), 9, 0), (_("Référence"), 9, 0),
            (_("Dépense"), 10, 1), (_("Recette"), 10, 1), (_("Pt"), 3, 0), (_("Solde Prog."), 11, 1)]
    header = [f"{owner.title} {owner.first} {owner.name}".strip(), subtitle,
              _("Soldes : banque {b} — engagé {e} — prévu {p}").format(b=money(b.bank), e=money(b.engaged), p=money(b.planned))]
    footer = ""
    if selection:
        t = logic.selection_totals(ops)
        footer = _("Cumuls de la sélection : banque {b} — engagé {e} — prévu {p}").format(
            b=money(t.bank), e=money(t.engaged), p=money(t.planned))
    TablePrint(win.settings, acc.name, [h for h in header if h], cols, operation_rows(win, ops), footer).run(win)


class PrintSetupDialog(common.Dialog):
    def __init__(self, win, _unused):
        super().__init__(win, _("Imprimer"), -1, -1)
        self.win = win
        self.all = Gtk.CheckButton(label=_("Tout le compte"), active=True)
        self.period = Gtk.CheckButton(label=_("La période"), group=self.all)
        today = dt.date.today()
        self.start = common.DateEntry(today.replace(day=1))
        self.end = common.DateEntry(today)
        self.content.append(self.all)
        self.content.append(common.hbox(self.period, common.label(_("du")), self.start, common.label(_("au")), self.end))
        self.add_button(_("Annuler"))
        self.add_button(_("Imprimer…"), self.run, suggested=True)

    def run(self):
        ops = self.win.account.operations
        subtitle = _("Toutes les opérations")
        if self.period.get_active():
            a, b = self.start.get_date(), self.end.get_date()
            if not a or not b:
                common.alert(self, _("Période invalide."))
                return True
            ops = [o for o in ops if a <= o.date <= b]
            subtitle = _("Du {a} au {b}").format(a=common.fmt_date(a), b=common.fmt_date(b))
        print_operations(self.win, ops, subtitle)


def print_rib(win):
    f = win.account.file
    o, b = f.load_owner(), f.load_bank()
    iban = (b.iban1 + b.iban2).replace(" ", "")
    iban = " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))
    header = [f"{o.title} {o.first} {o.name}".strip(), o.address, f"{o.zipcode} {o.city}".strip(), "",
              _("Domiciliation : {d}").format(d=b.domiciliation or b.name), ""]
    cols = [(_("Code banque"), 1, 0), (_("Code guichet"), 1, 0), (_("N° de compte"), 2, 0), (_("Clé RIB"), 1, 0)]
    rows = [[b.code, b.teller, b.account, b.key]]
    footer = f"IBAN  {iban}\nBIC  {b.bic}"  # full width: too long for a table column
    TablePrint(win.settings, _("Relevé d'identité bancaire"), [h for h in header if h is not None], cols, rows,
               footer).run(win)
