"""An open account: operations plus the cross-file behaviour of RealBank (internal transfers and
their mirror operation in the other account, scheduled operations, utilities)."""

import datetime as dt
import os

from . import hfs, logic
from .i18n import _
from .rbk import (RBKFile, RBKError, Operation, SubOperation, Balances, PaymentMode, POINTED, DEBIT, CREDIT,
                  TOOL_CHECKBOOK, r2, signed)

# Callback set by the UI: called with the path of another account file that was modified.
linked_file_changed = None


class Account:
    def __init__(self, path, readonly=False):
        self.file = RBKFile(path, readonly)
        self.reload()

    @property
    def path(self):
        return self.file.path

    @property
    def name(self):
        return os.path.splitext(os.path.basename(self.path))[0]

    @property
    def readonly(self):
        return self.file.readonly

    def reload(self):
        f = self.file
        self.initial, _cached = f.load_balances()
        self.operations = f.load_operations()
        self.splits = f.load_splits()
        self.posts = f.load_posts()
        self.groups = f.load_groups()
        self.modes = f.load_modes()
        self.checkbooks = f.load_checkbooks()
        self.cards = f.load_cards()
        self.predefined = f.load_predefined()
        self.scheduled = f.load_scheduled()

    def close(self):
        self.file.close()

    # -- derived values ----------------------------------------------------------------------

    @property
    def balances(self):
        return logic.balances(self.initial, self.operations)

    def running(self):
        return logic.running_balances(self.initial, self.operations)

    def op(self, op_id):
        return next((o for o in self.operations if o.id == op_id), None)

    def splits_of(self, op_id):
        return [s for s in self.splits if s.parent_id == op_id]

    def post_names(self):
        return [p.name for p in self.posts]

    def mode_names(self):
        return [m.name for m in self.modes]

    def labels(self):
        return sorted({o.label for o in self.operations if o.label}, key=logic.fold)

    def mode(self, name):
        return next((m for m in self.modes if m.name == name), None)

    def checkbook_for_mode(self, name):
        m = self.mode(name)
        if m and m.type == TOOL_CHECKBOOK and 0 <= m.tool_index < len(self.checkbooks):
            return m.tool_index, self.checkbooks[m.tool_index]
        return None, None

    # -- writing -----------------------------------------------------------------------------

    def _check_writable(self):
        if self.readonly:
            raise RBKError(_("Ce compte est ouvert en lecture seule."))

    def _commit(self):
        """After any change: refresh RealBank's cached balances (TableBalance row 2) and reload."""
        self.file.save_balances(logic.balances(self.initial, self.file.load_operations()))
        self.reload()

    def add(self, op, splits=(), transfer_to=None):
        """Adds an operation. transfer_to: path of another .rbk receiving the mirror operation.
        Returns (id, warning)."""
        self._check_writable()
        warning = None
        with self.file.transaction():
            if transfer_to:
                op.link_id = 1
                op.link_path = hfs.to_hfs(transfer_to)
                try:
                    self._insert_mirror(op, transfer_to)
                except Exception as e:  # the operation itself is still recorded
                    warning = _("L'opération miroir n'a pas pu être créée : {err}").format(err=e)
            op.has_splits = bool(splits)
            op_id = self.file.insert_operation(op)
            if splits:
                self.file.replace_splits(op_id, logic.rebalance_splits(list(splits), signed(op.kind, op.amount), op.post))
            self._commit()
        return op_id, warning

    def update(self, op, splits=None, mirror_pointing=False):
        """Saves an edited operation; a linked transfer also updates its mirror. Returns a warning or None."""
        self._check_writable()
        # the caller may have edited the very object held in self.operations: read the stored row
        original = next((o for o in self.file.load_operations() if o.id == op.id), None)
        warning = None
        with self.file.transaction():
            if splits is not None:
                op.has_splits = bool(splits)
                self.file.replace_splits(op.id, logic.rebalance_splits(list(splits), signed(op.kind, op.amount), op.post)
                                         if splits else [])
            self.file.update_operation(op)
            self._commit()
        if original and original.is_transfer and self._mirror_differs(original, op, mirror_pointing):
            try:
                self._update_mirror(original, op, mirror_pointing)
            except Exception as e:
                warning = _("Le compte lié n'a pas été modifié : {err}").format(err=e)
        return warning

    def set_status(self, op_ids, status, mirror_pointing=False):
        warnings = []
        for i in op_ids:
            op = self.op(i)
            if op and op.status != status:
                op.status = status
                w = self.update(op, mirror_pointing=mirror_pointing)
                if w:
                    warnings.append(w)
        return warnings

    def delete(self, op_ids):
        """Deletes operations; transfers are deleted in both accounts. Returns warnings."""
        self._check_writable()
        warnings = []
        doomed = [self.op(i) for i in op_ids if self.op(i)]
        with self.file.transaction():
            for op in doomed:
                self.file.delete_operation(op.id)
            self._commit()
        for op in doomed:
            if op.is_transfer:
                try:
                    self._delete_mirror(op)
                except Exception as e:
                    warnings.append(_("L'opération liée n'a pas été effacée : {err}").format(err=e))
        return warnings

    def duplicate(self, op_id, today=None):
        """Copy dated today, label + " Copie" (RealBank's [Dupliquer]); not linked to another account."""
        src = self.op(op_id)
        new = Operation(**{**src.__dict__, "id": 0, "date": today or dt.date.today(),
                           "label": src.label + " " + _("Copie"), "link_id": 0, "link_path": ""})
        subs = [SubOperation(label=s.label, post=s.post, amount=s.amount) for s in self.splits_of(op_id)]
        return self.add(new, subs)[0]

    def use_check_number(self, mode_name):
        """Returns the next cheque number for this mode and advances the checkbook."""
        index, book = self.checkbook_for_mode(mode_name)
        if book is None:
            return "", False
        number, nxt = logic.next_check_number(book)
        if number:
            book.next_serial = nxt
            self.file.save_checkbooks(self.checkbooks)
        return number, nxt == 0 and bool(number)

    # -- internal transfers ------------------------------------------------------------------
    # RealBank writes linkid=1 and linkpath=HFS path of the other account on both sides; the mirror
    # has the opposite kind and amount. It is found again by back-link, label and opposite amount.

    def _other(self, op):
        path = hfs.resolve(op.link_path, self.path)
        if not path:
            raise RBKError(_("le compte lié « {name} » est introuvable").format(name=hfs.file_name(op.link_path)))
        return RBKFile(path)

    def _insert_mirror(self, op, target):
        other = RBKFile(target)
        try:
            mirror = Operation(**{**op.__dict__, "id": 0, "kind": CREDIT if op.kind == DEBIT else DEBIT,
                                  "amount": -signed(op.kind, op.amount), "link_id": 1,
                                  "link_path": hfs.to_hfs(self.path), "has_splits": False, "link_file": ""})
            with other.transaction():
                other.insert_operation(mirror)
                other.refresh_cached_balances()
        finally:
            other.close()
        if linked_file_changed:
            linked_file_changed(os.path.abspath(target))

    def _find_mirror(self, op, other):
        back = hfs.to_hfs(self.path)
        cands = [o for o in other.load_operations()
                 if o.link_id and o.label == op.label and abs(o.amount + op.amount) < 0.005]
        return (next((o for o in cands if o.link_path == back), None)
                or next((o for o in cands if hfs.file_name(o.link_path) == os.path.basename(self.path)), None))

    @staticmethod
    def _mirror_differs(a, b, mirror_pointing):
        return (a.date != b.date or a.label != b.label or a.post != b.post or a.reference != b.reference
                or abs(a.amount - signed(b.kind, b.amount)) > 0.001 or (mirror_pointing and a.status != b.status))

    def _update_mirror(self, original, op, mirror_pointing):
        other = self._other(original)
        try:
            mirror = self._find_mirror(original, other)
            if not mirror:
                raise RBKError(_("l'opération liée est introuvable dans « {name} »").format(
                    name=hfs.file_name(original.link_path)))
            mirror.date, mirror.label, mirror.post, mirror.reference = op.date, op.label, op.post, op.reference
            mirror.kind = CREDIT if op.kind == DEBIT else DEBIT
            mirror.amount = -signed(op.kind, op.amount)
            if mirror_pointing:
                mirror.status = op.status
            with other.transaction():
                other.update_operation(mirror)
                other.refresh_cached_balances()
            path = other.path
        finally:
            other.close()
        if linked_file_changed:
            linked_file_changed(path)

    def _delete_mirror(self, op):
        other = self._other(op)
        try:
            mirror = self._find_mirror(op, other)
            if mirror:
                with other.transaction():
                    other.delete_operation(mirror.id)
                    other.refresh_cached_balances()
            path = other.path
        finally:
            other.close()
        if linked_file_changed:
            linked_file_changed(path)

    # -- scheduled operations ----------------------------------------------------------------

    def due_scheduled(self, today=None):
        return logic.due_operations(self.scheduled, today)

    def apply_scheduled(self, created, updated, accepted=None):
        """Writes the generated operations (those whose index is in `accepted`, all by default)
        and the advanced schedules. Transfers go to the scheduled target account."""
        warnings = []
        for i, (sched, op) in enumerate(created):
            if accepted is not None and i not in accepted:
                continue
            target = hfs.resolve(sched.target_account, self.path) if sched.target_account else None
            if sched.target_account and not target:
                warnings.append(_("le compte lié « {name} » est introuvable").format(name=hfs.file_name(sched.target_account)))
            _id, w = self.add(op, transfer_to=target)
            if w:
                warnings.append(w)
        self.save_scheduled(updated)
        return warnings

    # -- configuration -----------------------------------------------------------------------

    def save_config(self, posts=None, groups=None, modes=None, checkbooks=None, cards=None, predefined=None, scheduled=None):
        self._check_writable()
        f = self.file
        with f.transaction():
            for value, saver in ((posts, f.save_posts), (groups, f.save_groups), (modes, f.save_modes),
                                 (checkbooks, f.save_checkbooks), (cards, f.save_cards),
                                 (predefined, f.save_predefined), (scheduled, f.save_scheduled)):
                if value is not None:
                    saver(value)
        self.reload()

    def save_scheduled(self, scheduled):
        self.save_config(scheduled=scheduled)

    def save_parameters(self, owner, bank):
        self._check_writable()
        with self.file.transaction():
            self.file.save_owner(owner)
            self.file.save_bank(bank)

    # -- utilities ---------------------------------------------------------------------------

    def grouped_change(self, op_ids, label=None, replace=None, date=None, post=None, mode=None, status=None,
                       reference=None, note=None):
        """[Changement groupé]: operations linked to another account are left untouched."""
        self._check_writable()
        with self.file.transaction():
            for i in op_ids:
                op = self.op(i)
                if not op or op.link_id:
                    continue
                if label:
                    op.label = op.label.replace(replace, label) if replace is not None else label
                if date:
                    op.date = date
                if post is not None:
                    op.post = post
                if mode is not None:
                    op.mode = mode
                if status is not None:
                    op.status = status
                if reference is not None:
                    op.reference = reference
                if note is not None:
                    op.note = note
                self.file.update_operation(op)
            self._commit()

    def rename_post(self, old, new):
        self._check_writable()
        e = self.file.execute
        with self.file.transaction():
            e("UPDATE TablePost SET name=? WHERE name=?", (new, old))
            e("UPDATE TableAccount SET post=? WHERE post=?", (new, old))
            e("UPDATE TableSub SET post=? WHERE post=?", (new, old))
            e("UPDATE TableInput SET post=? WHERE post=?", (new, old))
            e("UPDATE TableAuto SET post=? WHERE post=?", (new, old))
            for g in self.groups:
                if old in g.posts:
                    g.posts = [new if p == old else p for p in g.posts]
            self.file.save_groups(self.groups)
        self.reload()

    def rename_mode(self, old, new):
        self._check_writable()
        e = self.file.execute
        with self.file.transaction():
            e("UPDATE TableMode SET name=? WHERE name=?", (new, old))
            e("UPDATE TableAccount SET mode=? WHERE mode=?", (new, old))
            e("UPDATE TableInput SET mode=? WHERE mode=?", (new, old))
            e("UPDATE TableAuto SET mode=? WHERE mode=?", (new, old))
        self.reload()

    def correct_pointed_balance(self, target, today=None):
        """Creates a pointed "Fictif" operation bringing the Banque balance to `target`."""
        diff = r2(target - self.balances.bank)
        if diff == 0:
            return None
        if not self.mode("Fictif"):
            self.save_config(modes=self.modes + [PaymentMode(name="Fictif")])
        op = Operation(date=today or dt.date.today(), label=_("Correction du solde pointé"), mode="Fictif",
                       kind=CREDIT if diff > 0 else DEBIT, amount=abs(diff), status=POINTED)
        return self.add(op)[0]

    def set_initial_balances(self, initial):
        self._check_writable()
        self.initial = initial
        with self.file.transaction():
            self.file.save_balances(logic.balances(initial, self.operations), initial=initial)
        self.reload()

    def convert_currency(self, rate):
        """Multiplies every amount (operations, splits, balances, predefined, scheduled, budgets)."""
        self._check_writable()
        e = self.file.execute
        with self.file.transaction():
            for table, col in (("TableAccount", "amount"), ("TableSub", "amount"), ("TableInput", "amount"),
                               ("TableAuto", "amount"), ("TablePost", "budget"), ("TableGroup", "budget"),
                               ("TableCard", "amount")):
                e(f"UPDATE {table} SET {col} = round({col} * ?, 2)", (rate,))
            for col in ("bank", "engaged", "planned"):
                e(f"UPDATE TableBalance SET {col} = round({col} * ?, 2)", (rate,))
        self.reload()

    def purge(self, before, archive_path=None):
        """Deletes pointed operations dated before `before` (inclusive), keeping the balances right:
        the initial balance absorbs them. With archive_path, they are first saved to a new account
        file (read-only archive, like RealBank). Returns the number of operations removed."""
        self._check_writable()
        doomed = [o for o in self.operations if o.status == POINTED and o.date <= before]
        if not doomed:
            return 0
        if archive_path:
            arch = RBKFile.create(archive_path, self.file.load_owner(), self.file.load_bank(), self.initial.bank)
            with arch.transaction():
                for o in doomed:
                    subs = self.splits_of(o.id)
                    new = Operation(**{**o.__dict__, "id": 0})
                    nid = arch.insert_operation(new)
                    if subs:
                        arch.replace_splits(nid, subs)
                arch.save_posts(self.posts)
                arch.save_groups(self.groups)
                arch.save_modes(self.modes)
                arch.refresh_cached_balances()
            arch.close()
        shift = r2(sum(o.amount for o in doomed))
        new_initial = Balances(r2(self.initial.bank + shift), r2(self.initial.engaged + shift), r2(self.initial.planned + shift))
        with self.file.transaction():
            for o in doomed:
                self.file.delete_operation(o.id)
            self.initial = new_initial
            self.file.save_balances(logic.balances(new_initial, self.file.load_operations()), initial=new_initial)
        self.reload()
        return len(doomed)

    def import_lines(self, lines, status=POINTED, post="", mode=""):
        """Adds statement lines as operations."""
        self._check_writable()
        with self.file.transaction():
            for l in lines:
                self.file.insert_operation(Operation(date=l.date, label=l.label, reference=l.reference, post=post,
                                                     mode=mode, kind=CREDIT if l.amount > 0 else DEBIT,
                                                     amount=abs(l.amount), status=status))
            self._commit()
