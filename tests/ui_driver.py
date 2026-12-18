"""Driven by test_ui.py: opens the app on a copy of the fixtures and exercises every window."""

import os
import sys
import traceback

import realbank.ui  # noqa: F401  (selects GTK 4)
from gi.repository import GLib, Gtk

from realbank.ui.app import Application

folder = sys.argv[1]
app = Application()
errors = []
sys.excepthook = lambda *exc: errors.append("".join(traceback.format_exception(*exc)))
pdfs = []
_print_run = Gtk.PrintOperation.run


def print_to_pdf(op, _action, parent):
    """The print dialog waits for a click: print to a PDF file instead, to check the real drawing code."""
    pdfs.append(os.path.join(folder, "print%d.pdf" % len(pdfs)))
    op.set_export_filename(pdfs[-1])
    return _print_run(op, Gtk.PrintOperationAction.EXPORT, parent)


Gtk.PrintOperation.run = print_to_pdf


def step(gen):
    try:
        next(gen)
        GLib.timeout_add(60, step, gen)
    except StopIteration:
        pass
    except Exception:  # noqa: BLE001
        errors.append(traceback.format_exc())
        app.quit()
    return False


def scenario():
    acc_path = os.path.join(folder, "Compte Exemple.rbk")
    assert app.open_account(acc_path)
    yield
    win = app.windows[acc_path]
    win.view.get_model().select_item(0, True)
    yield
    # every menu and toolbar action, through the real action path (the menus are what users click)
    skip = {"quit", "manual", "close", "bank-site", "open-attachment",  # quit, or launch an external program
            "saved-search"}  # only offered for searches that exist
    for group in (app, win):
        prefix = "app." if group is app else "win."
        for name in sorted(group.list_actions()):
            if name in skip:
                continue
            target = group.lookup_action(name).get_parameter_type()
            param = None if target is None else (GLib.Variant.new_string("posts") if target.dup_string() == "s"
                                                 else GLib.Variant.new_int32(0) if target.dup_string() == "i"
                                                 else GLib.Variant.new_string(acc_path))
            if prefix == "app.":
                app.activate_action(name, param)
            else:
                win.activate_action(prefix + name, param)
            yield
            for w in list(Gtk.Window.list_toplevels()):
                if w is not win and w not in app.windows.values():
                    w.close()
    win.view.get_model().select_item(0, True)
    win.activate_action("win.print-selection", None)
    yield
    # create an account from the menu: the dialog, then the file it writes and opens
    from realbank.ui import common, params
    new_path = os.path.join(folder, "Nouveau compte.rbk")
    common.save_file = lambda parent, title, name, on_done, *a, **k: on_done(new_path[:-4])
    app.activate_action("new", None)
    yield
    dlg = next(w for w in Gtk.Window.list_toplevels() if isinstance(w, params.CreateAccountDialog))
    dlg.initial.set_text("100,50")
    dlg.create()
    yield
    assert new_path in app.windows, "created account not opened"
    assert app.windows[new_path].account.balances.bank == 100.5, "initial balance not saved"
    app.windows[new_path].close()
    yield
    from realbank.ui import (editor, config, params, search, balance, importer, deposit, utilities, prefs, printing,
                              global_window)
    dialogs = [editor.OperationEditor(win, None), editor.OperationEditor(win, win.selected()[0]),
               config.ConfigDialog(win, "scheduled"), params.ParametersDialog(win), params.CreateAccountDialog(app, win),
               search.SearchDialog(win), balance.BalanceSetupDialog(win, [win.account]), importer.ImportDialog(win),
               importer.AutoPointDialog(win), deposit.DepositDialog(win), prefs.PreferencesDialog(app, win),
               printing.PrintSetupDialog(win, None)]
    for d in dialogs:
        d.present()
        yield

    def checks(w):
        if isinstance(w, Gtk.CheckButton):
            yield w
        c = w.get_first_child()
        while c:
            yield from checks(c)
            c = c.get_next_sibling()
    pref = next(d for d in dialogs if isinstance(d, prefs.PreferencesDialog))
    assert all(c.get_label() for c in checks(pref)), "preference checkbox without text"
    # editor round trip: add an operation with a split
    ed = editor.OperationEditor(win, None)
    ed.label.set_text("Test UI")
    ed.amount.set_text("12,50")
    ed.add_split()
    ed.split_rows[1][1].set_text("ligne")
    ed.split_rows[1][3].set_text("2,50")
    ed.save()
    assert any(o.label == "Test UI" for o in win.account.operations), "operation not saved"
    # config: save without change keeps everything
    n_posts = len(win.account.posts)
    config.ConfigDialog(win, "posts").save()
    assert len(win.account.posts) == n_posts
    # search
    s = search.SearchDialog(win)
    s.checks["label"].set_active(True)
    s.label.set_text("courses")
    s.run()
    assert win.filter_ids, "search found nothing"
    win.on_show_all()
    # balance window and its charts
    bs = balance.BalanceSetupDialog(win, [win.account])
    bs.start.set_date(__import__("datetime").date(2008, 1, 1))
    bs.show()
    yield
    for w in Gtk.Window.list_toplevels():
        if isinstance(w, balance.BalanceWindow):
            nb = w.get_child()
            for i in range(nb.get_n_pages()):
                nb.set_current_page(i)
                yield
    # utilities
    for name in ("forecasts", "check_cards", "label_history", "check_file", "rename_post", "rename_mode",
                 "correct_balance", "initial_balances", "convert", "purge"):
        getattr(utilities, name)(win)
        yield
    created, updated = win.account.due_scheduled()
    utilities.ScheduledDueDialog(win, created, updated).present()
    win.selection.select_all()
    utilities.GroupedChangeDialog(win).present()
    yield
    app.on_global()
    yield
    app.global_window.refresh()
    win.on_add_to_global()
    yield
    win.close()
    yield
    for w in list(Gtk.Window.list_toplevels()):
        w.close()
    yield
    done.append(True)
    app.quit()


done = []


def activate(_a):
    app.hold()
    GLib.timeout_add(100, step, scenario())


app.connect("activate", activate)
app.do_activate = lambda: None
app.run([])
if len(pdfs) < 2 or not all(os.path.getsize(f) > 1000 for f in pdfs):
    errors.append("printing produced no PDF: %r" % pdfs)
if not done:
    errors.append("scenario did not finish")
if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)
print("UI OK")
