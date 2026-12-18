"""Small GTK 4 helpers shared by the windows."""

import datetime as dt
import os

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, GObject, Gtk, Pango  # noqa: E402

from ..i18n import _  # noqa: E402
from ..statements import parse_amount, parse_date  # noqa: E402


class Row(GObject.Object):
    """List item wrapping any Python object (ColumnView / DropDown models)."""

    def __init__(self, data, children=None):
        super().__init__()
        self.data = data
        self.children = children or []


def store(items):
    s = Gio.ListStore(item_type=Row)
    for it in items:
        s.append(it if isinstance(it, Row) else Row(it))
    return s


def _item(list_item):
    """Underlying Row of a list item, unwrapping a TreeListRow."""
    obj = list_item.get_item()
    if isinstance(obj, Gtk.TreeListRow):
        obj = obj.get_item()
    return obj


def text_column(title, text, css=None, expand=False, xalign=0.0, width=None, tree=False, tooltip=None):
    """ColumnView column of labels. text(data) -> str; css(data) -> list of CSS classes."""
    f = Gtk.SignalListItemFactory()

    def setup(_f, li):
        lab = Gtk.Label(xalign=xalign, ellipsize=Pango.EllipsizeMode.END)
        lab.set_margin_start(4)
        lab.set_margin_end(4)
        if tree:
            exp = Gtk.TreeExpander()
            exp.set_child(lab)
            li.set_child(exp)
        else:
            li.set_child(lab)

    def bind(_f, li):
        row = _item(li)
        w = li.get_child()
        if tree:
            w.set_list_row(li.get_item())
            lab = w.get_child()
        else:
            lab = w
        lab.set_text(text(row.data) or "")
        for c in getattr(lab, "_css", []):
            lab.remove_css_class(c)
        lab._css = css(row.data) if css else []
        for c in lab._css:
            lab.add_css_class(c)
        if tooltip:
            lab.set_tooltip_text(tooltip(row.data) or None)

    f.connect("setup", setup)
    f.connect("bind", bind)
    col = Gtk.ColumnViewColumn(title=title, factory=f)
    col.set_expand(expand)
    col.set_resizable(True)
    if width:
        col.set_fixed_width(width)
    return col


def check_column(title, active, toggled, sensitive=None):
    f = Gtk.SignalListItemFactory()

    def setup(_f, li):
        cb = Gtk.CheckButton(halign=Gtk.Align.CENTER)
        cb._handler = cb.connect("toggled", lambda b: b._row is not None and toggled(b._row.data, b.get_active()))
        cb._row = None
        li.set_child(cb)

    def bind(_f, li):
        cb = li.get_child()
        row = _item(li)
        cb._row = None
        cb.set_active(bool(active(row.data)))
        cb.set_sensitive(sensitive(row.data) if sensitive else True)
        cb.set_visible(active(row.data) is not None)
        cb._row = row

    def unbind(_f, li):
        li.get_child()._row = None

    f.connect("setup", setup)
    f.connect("bind", bind)
    f.connect("unbind", unbind)
    col = Gtk.ColumnViewColumn(title=title, factory=f)
    col.set_fixed_width(40)
    return col


def column_view(model, columns, multiple=False):
    sel = (Gtk.MultiSelection if multiple else Gtk.SingleSelection)(model=model)
    if not multiple:
        sel.set_autoselect(False)
        sel.set_can_unselect(True)
    cv = Gtk.ColumnView(model=sel)
    cv.set_show_row_separators(True)
    cv.set_show_column_separators(True)
    for c in columns:
        cv.append_column(c)
    return cv, sel


def selected_rows(sel):
    """Data of the selected rows of a Single/MultiSelection."""
    out = []
    model = sel.get_model()
    bits = sel.get_selection()
    ok, it, pos = Gtk.BitsetIter.init_first(bits)
    while ok:
        obj = model.get_item(pos)
        if isinstance(obj, Gtk.TreeListRow):
            obj = obj.get_item()
        out.append(obj.data)
        ok, pos = it.next()
    return out


def scrolled(child, min_height=150, min_width=-1):
    sw = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
    sw.set_min_content_height(min_height)
    if min_width > 0:
        sw.set_min_content_width(min_width)
    sw.set_child(child)
    return sw


# -- inputs ----------------------------------------------------------------------------------------

def fmt_date(d):
    return d.strftime("%d/%m/%Y") if d else ""


class DateEntry(Gtk.Box):
    """Date field (dd/mm/yyyy) with a calendar popover; optional enabling check box."""

    def __init__(self, date=None, optional=False):
        super().__init__(spacing=2)
        self.check = None
        if optional:
            self.check = Gtk.CheckButton()
            self.check.connect("toggled", lambda b: self._sync())
            self.append(self.check)
        self.entry = Gtk.Entry(width_chars=11, max_width_chars=11)
        self.entry.set_placeholder_text(_("jj/mm/aaaa"))
        self.append(self.entry)
        self.cal = Gtk.Calendar()
        self.cal.connect("day-selected", self._picked)
        pop = Gtk.Popover(child=self.cal)
        self.button = Gtk.MenuButton(icon_name="x-office-calendar-symbolic", popover=pop)
        self.button.set_tooltip_text(_("Calendrier"))
        self.append(self.button)
        self.set_date(date if date is not None else (None if optional else dt.date.today()))
        if optional:
            self.check.set_active(date is not None)
            self._sync()

    def _sync(self):
        on = self.check.get_active()
        self.entry.set_sensitive(on)
        self.button.set_sensitive(on)

    def _picked(self, cal):
        d = cal.get_date()
        self.entry.set_text(fmt_date(dt.date(d.get_year(), d.get_month(), d.get_day_of_month())))
        self.button.popdown()

    def set_date(self, d):
        self.entry.set_text(fmt_date(d))
        if d:
            self.cal.select_day(GLib.DateTime.new_local(d.year, d.month, d.day, 0, 0, 0))

    def get_date(self):
        if self.check is not None and not self.check.get_active():
            return None
        return parse_date(self.entry.get_text())

    def set_active(self, on):
        if self.check is not None:
            self.check.set_active(on)


def money_entry(value=None, width=12):
    e = Gtk.Entry(width_chars=width, xalign=1.0)
    if value is not None:
        e.set_text(f"{value:.2f}".replace(".", ","))
    return e


def entry_amount(entry, default=0.0):
    v = parse_amount(entry.get_text())
    return default if v is None else v


def entry(text="", width=-1, placeholder=None):
    e = Gtk.Entry(text=text or "")
    if width > 0:
        e.set_width_chars(width)
    if placeholder:
        e.set_placeholder_text(placeholder)
    return e


def dropdown(strings, selected=None, allow_empty=False):
    items = ([""] if allow_empty else []) + list(strings)
    dd = Gtk.DropDown.new_from_strings(items)
    dd._items = items
    if selected in items:
        dd.set_selected(items.index(selected))
    elif allow_empty:
        dd.set_selected(0)
    return dd


def dd_value(dd):
    i = dd.get_selected()
    return dd._items[i] if 0 <= i < len(dd._items) else ""


def dd_set(dd, value):
    if value in dd._items:
        dd.set_selected(dd._items.index(value))


def label(text, bold=False, xalign=0.0, wrap=False, css=None):
    l = Gtk.Label(xalign=xalign, wrap=wrap)
    if bold:
        l.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
    else:
        l.set_text(text)
    if css:
        l.add_css_class(css)
    return l


def grid():
    g = Gtk.Grid(column_spacing=8, row_spacing=6)
    g._row = 0
    return g


def grid_row(g, title, *widgets):
    g.attach(label(title, xalign=1.0), 0, g._row, 1, 1)
    for i, w in enumerate(widgets):
        g.attach(w, 1 + i, g._row, 1, 1)
    g._row += 1


def frame(title, child):
    f = Gtk.Frame(label=title)
    child.set_margin_top(6)
    child.set_margin_bottom(6)
    child.set_margin_start(8)
    child.set_margin_end(8)
    f.set_child(child)
    return f


def button(text, callback, icon=None, suggested=False, destructive=False, tooltip=None):
    b = Gtk.Button(label=text) if not icon else Gtk.Button()
    if icon:
        box = Gtk.Box(spacing=4)
        box.append(Gtk.Image(icon_name=icon))
        if text:
            box.append(Gtk.Label(label=text))
        b.set_child(box)
    if suggested:
        b.add_css_class("suggested-action")
    if destructive:
        b.add_css_class("destructive-action")
    if tooltip:
        b.set_tooltip_text(tooltip)
    b.connect("clicked", lambda *_a: callback())
    return b


def hbox(*children, spacing=6, homogeneous=False):
    b = Gtk.Box(spacing=spacing, homogeneous=homogeneous)
    for c in children:
        b.append(c)
    return b


def vbox(*children, spacing=6):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)
    for c in children:
        b.append(c)
    return b


# -- windows and dialogs -----------------------------------------------------------------------------

class Dialog(Gtk.Window):
    """Modal window with a content area and a button row (Gtk.Dialog is deprecated in GTK 4)."""

    def __init__(self, parent, title, width=-1, height=-1, modal=True):
        super().__init__(title=title, transient_for=parent, modal=modal, destroy_with_parent=True)
        self.set_default_size(width, height)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("top", "bottom", "start", "end"):
            getattr(outer, f"set_margin_{m}")(12)
        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, vexpand=True)
        self.buttons = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        outer.append(self.content)
        outer.append(self.buttons)
        self.set_child(outer)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)

    def _key(self, _c, keyval, _code, _state):
        if keyval == 0xff1b:  # Escape
            self.close()
            return True
        return False

    def add_button(self, text, callback=None, suggested=False, destructive=False, close=True):
        def clicked():
            keep_open = callback() if callback else None
            if close and keep_open is not True:
                self.close()
        b = button(text, clicked, suggested=suggested, destructive=destructive)
        self.buttons.append(b)
        if suggested:
            self.set_default_widget(b)
        return b


def alert(parent, message, detail=None):
    d = Gtk.AlertDialog(message=message, detail=detail or "", buttons=[_("OK")])
    d.show(parent)


def confirm(parent, message, detail, on_yes, yes=None, no=None, destructive=False):
    d = Gtk.AlertDialog(message=message, detail=detail or "", buttons=[no or _("Annuler"), yes or _("OK")])
    d.set_cancel_button(0)
    d.set_default_button(1)

    def done(dlg, res):
        try:
            if dlg.choose_finish(res) == 1:
                on_yes()
        except GLib.Error:
            pass
    d.choose(parent, None, done)


def choose(parent, message, detail, choices, on_choice):
    """Alert with several buttons; on_choice(index). Index 0 is the cancel button."""
    d = Gtk.AlertDialog(message=message, detail=detail or "", buttons=choices)
    d.set_cancel_button(0)

    def done(dlg, res):
        try:
            on_choice(dlg.choose_finish(res))
        except GLib.Error:
            pass
    d.choose(parent, None, done)


def file_filter(name, patterns):
    f = Gtk.FileFilter(name=name)
    for p in patterns:
        f.add_pattern(p)
        f.add_pattern(p.upper())
    return f


RBK_FILTER = lambda: file_filter(_("Comptes RealBank (*.rbk)"), ["*.rbk"])  # noqa: E731
ALL_FILTER = lambda: file_filter(_("Tous les fichiers"), ["*"])  # noqa: E731


def open_file(parent, title, on_done, filters=None, folder=None):
    d = Gtk.FileDialog(title=title)
    if filters:
        fl = Gio.ListStore(item_type=Gtk.FileFilter)
        for f in filters:
            fl.append(f)
        d.set_filters(fl)
    if folder and os.path.isdir(folder):
        d.set_initial_folder(Gio.File.new_for_path(folder))

    def done(dlg, res):
        try:
            f = dlg.open_finish(res)
        except GLib.Error:
            return
        if f:
            on_done(f.get_path())
    d.open(parent, None, done)


def save_file(parent, title, name, on_done, folder=None, filters=None):
    d = Gtk.FileDialog(title=title, initial_name=name)
    if filters:
        fl = Gio.ListStore(item_type=Gtk.FileFilter)
        for f in filters:
            fl.append(f)
        d.set_filters(fl)
    if folder and os.path.isdir(folder):
        d.set_initial_folder(Gio.File.new_for_path(folder))

    def done(dlg, res):
        try:
            f = dlg.save_finish(res)
        except GLib.Error:
            return
        if f:
            on_done(f.get_path())
    d.save(parent, None, done)


def choose_folder(parent, title, on_done, folder=None):
    d = Gtk.FileDialog(title=title)
    if folder and os.path.isdir(folder):
        d.set_initial_folder(Gio.File.new_for_path(folder))

    def done(dlg, res):
        try:
            f = dlg.select_folder_finish(res)
        except GLib.Error:
            return
        if f:
            on_done(f.get_path())
    d.select_folder(parent, None, done)


def open_uri(uri_or_path, parent=None):
    uri = uri_or_path if "://" in uri_or_path or uri_or_path.startswith("mailto:") else \
        Gio.File.new_for_path(uri_or_path).get_uri()
    Gtk.UriLauncher(uri=uri).launch(parent, None, None)


def rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in rgb)


def hex_rgb(s):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4)) if len(s) == 6 else (153, 153, 153)


def color_button(rgb_or_hex, on_change=None):
    b = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
    from gi.repository import Gdk
    c = Gdk.RGBA()
    c.parse(rgb_or_hex if isinstance(rgb_or_hex, str) else rgb_hex(rgb_or_hex))
    b.set_rgba(c)
    if on_change:
        b.connect("notify::rgba", lambda w, _p: on_change(w))
    return b


def color_of(btn):
    c = btn.get_rgba()
    return (round(c.red * 255), round(c.green * 255), round(c.blue * 255))
