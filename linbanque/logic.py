"""Pure computations reproducing RealBank's behaviour (no UI, no I/O)."""

import calendar
import datetime as dt
import unicodedata
from dataclasses import dataclass, field

from .i18n import _, month_names
from .rbk import (Balances, Operation, SubOperation, POINTED, ENGAGED, PLANNED, DEBIT, CREDIT,
                  DAY, WEEK, MONTH, QUARTER, YEAR, DEFAULT_SPLIT_LABEL, r2, signed)


# -- balances ------------------------------------------------------------------------------------

def balances(initial, operations):
    """Banque = pointed; Engagé = pointed + engaged; Prévu = everything. Like RealBank, all three
    start from the initial *bank* balance (the stored initial Engagé/Prévu have no effect)."""
    bank = engaged = planned = initial.bank
    for op in operations:
        if op.status == POINTED:
            bank += op.amount
        if op.status in (POINTED, ENGAGED):
            engaged += op.amount
        planned += op.amount
    return Balances(r2(bank), r2(engaged), r2(planned))


def selection_totals(operations):
    return balances(Balances(), operations)


def chronological(operations):
    return sorted(operations, key=lambda o: (o.date, o.id))


def running_balances(initial, operations):
    """"Solde Prog.": balance after each operation, all statuses, from the initial bank balance."""
    total, out = initial.bank, {}
    for op in chronological(operations):
        total += op.amount
        out[op.id] = r2(total)
    return out


# -- label mini-language: <M> <m> <A> <a> <T> <t> <s> <j> <?>, with offsets <M-1> <A+1> ------------

def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def needs_answer(label):
    return "<?>" in label


def expand(label, date, answer=""):
    out, rest = [], label
    while "<" in rest:
        i = rest.index("<")
        j = rest.find(">", i)
        if j < 0:
            break
        out.append(rest[:i])
        tag = rest[i + 1:j]
        rendered = _render(tag, date, answer)
        out.append(rendered if rendered is not None else "<" + tag + ">")
        rest = rest[j + 1:]
    out.append(rest)
    return "".join(out)


def _render(tag, date, answer):
    if tag == "?":
        return answer
    if not tag:
        return None
    code, tail = tag[0], tag[1:]
    offset = 0
    if tail:
        try:
            offset = int(tail.replace("+", ""))
        except ValueError:
            return None
    if code in "Mm":
        d = add_months(date, offset)
        return month_names()[d.month - 1] if code == "M" else f"{d.month:02d}"
    if code in "AaÀ":
        y = date.year + offset
        return f"{y % 100:02d}" if code == "a" else str(y)
    q = (date.month - 1) // 3 + 1
    if code == "T":
        return _("1er trimestre") if q == 1 else _("{n}e trimestre").format(n=q)
    if code == "t":
        return f"T{q}"
    if code == "s":
        return f"{date.isocalendar()[1]:02d}"
    if code == "j":
        return f"{date.day:02d}"
    return None


# -- scheduled operations ------------------------------------------------------------------------

def advance(date, every, unit):
    every = max(1, every)
    if unit == DAY:
        return date + dt.timedelta(days=every)
    if unit == WEEK:
        return date + dt.timedelta(weeks=every)
    if unit == QUARTER:
        return add_months(date, 3 * every)
    if unit == YEAR:
        return add_months(date, 12 * every)
    return add_months(date, every)


def due_operations(schedules, today=None):
    """Operations due today (catching up missed occurrences, like RealBank at opening) and the
    schedules advanced past them. Returns ([(schedule, Operation)], [updated schedules])."""
    import copy
    today = today or dt.date.today()
    created, updated = [], []
    for s in schedules:
        s = copy.copy(s)
        nxt = s.next_date
        if s.active and nxt:
            for _guard in range(2000):
                if not s.unlimited and nxt > s.end:
                    s.active, s.next_date = False, None
                    break
                if nxt - dt.timedelta(days=s.days_before) > today:
                    s.next_date = nxt
                    break
                created.append((s, Operation(date=nxt, label=expand(s.label, nxt), post=s.post, mode=s.mode,
                                             kind=s.kind, amount=signed(s.kind, s.amount), status=s.status)))
                nxt = advance(nxt, s.every, s.unit)
                s.next_date = nxt
        updated.append(s)
    return created, updated


def forecasts(schedules, today=None, months=2):
    """"Prévisions": occurrences of the active schedules left in the current (and next) month."""
    today = today or dt.date.today()
    end = add_months(today.replace(day=1), months) - dt.timedelta(days=1)
    out = []
    for s in schedules:
        nxt = s.next_date
        if not (s.active and nxt):
            continue
        for _guard in range(400):
            if nxt > end or (not s.unlimited and nxt > s.end):
                break
            if nxt >= today.replace(day=1):
                out.append((nxt, expand(s.label, nxt), signed(s.kind, s.amount), s))
            nxt = advance(nxt, s.every, s.unit)
    return sorted(out, key=lambda t: t[0])


# -- search ("Chercher…") ------------------------------------------------------------------------

TEXT_MATCHES = ["=", "≠", "[…", "…]", "[…]", "[x]"]
COMPARISONS = ["=", "≠", "<", ">", "<->"]


def fold(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).casefold()


def text_match(op, value, pattern):
    v, p = fold(value), fold(pattern)
    return {"=": v == p, "≠": v != p, "[…": v.startswith(p), "…]": v.endswith(p),
            "[…]": p in v, "[x]": p not in v}[op]


def compare(op, value, a, b=None):
    if op == "=":
        return value == a
    if op == "≠":
        return value != a
    if op == "<":
        return value < a
    if op == ">":
        return value > a
    b = a if b is None else b
    return min(a, b) <= value <= max(a, b)


@dataclass
class Criteria:
    """A search; None fields are not used. Serialised as a dict for saved searches."""
    match_all: bool = True
    label: str = None
    label_match: str = "[…]"
    post: str = None
    mode: str = None
    reference: str = None
    reference_match: str = "[…]"
    status: int = None
    kind: int = None
    amount: tuple = None
    amount_cmp: str = "="
    date: tuple = None
    date_cmp: str = "<->"
    include_splits: bool = False
    note: str = None
    note_match: str = "[…]"
    has_attachment: bool = False

    def is_empty(self):
        return all(getattr(self, k) in (None, False) for k in
                   ("label", "post", "mode", "reference", "status", "kind", "amount", "date", "note", "has_attachment"))

    def to_dict(self):
        d = dict(self.__dict__)
        if self.date:
            d["date"] = [x.isoformat() for x in self.date]
        return d

    @classmethod
    def from_dict(cls, d):
        c = cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
        if c.date:
            c.date = tuple(dt.date.fromisoformat(x) for x in c.date)
        if c.amount:
            c.amount = tuple(c.amount)
        return c


def search(operations, splits, c):
    if c.is_empty():
        return {o.id for o in operations}
    by_parent = {}
    for s in splits:
        by_parent.setdefault(s.parent_id, []).append(s)
    out = set()
    for op in operations:
        subs = by_parent.get(op.id, []) if c.include_splits else []
        tests = []
        if c.label is not None:
            tests.append(any(text_match(c.label_match, l, c.label) for l in [op.label] + [s.label for s in subs]))
        if c.post is not None:
            tests.append(c.post in [op.post] + [s.post for s in subs])
        if c.mode is not None:
            tests.append(op.mode == c.mode)
        if c.reference is not None:
            tests.append(text_match(c.reference_match, op.reference, c.reference))
        if c.status is not None:
            tests.append(op.status == c.status)
        if c.kind is not None:
            tests.append(op.kind == c.kind)
        if c.amount is not None:
            a = c.amount[0]
            b = c.amount[1] if len(c.amount) > 1 else a
            tests.append(compare(c.amount_cmp, r2(abs(op.amount)), r2(abs(a)), r2(abs(b))))
        if c.date is not None:
            tests.append(compare(c.date_cmp, op.date, c.date[0], c.date[1] if len(c.date) > 1 else c.date[0]))
        if c.note is not None:
            tests.append(text_match(c.note_match, op.note, c.note))
        if c.has_attachment:
            tests.append(bool(op.link_file))
        if (all(tests) if c.match_all else any(tests)):
            out.add(op.id)
    return out


# -- "Balance des postes" ------------------------------------------------------------------------

@dataclass
class BalanceLine:
    name: str
    is_group: bool
    values: list            # per month, None = no operation
    budget: float           # monthly budget (0 = none)
    color: tuple
    members: list = field(default_factory=list)

    @property
    def total(self):
        return r2(sum(v for v in self.values if v is not None))

    def average(self, months):
        return r2(self.total / months) if months else 0.0

    def result(self, months):
        """Moyenne / budget (0.27 = 27 %). 0 without budget."""
        return self.average(months) / self.budget if self.budget else 0.0

    def within_budget(self, i):
        v = self.values[i]
        if not self.budget or v is None:
            return None
        return v >= self.budget


@dataclass
class PostBalance:
    months: list            # first day of each month
    lines: list             # posts and groups, sorted by name

    def month_total(self, i):
        return r2(sum(l.values[i] or 0 for l in self.lines))

    @property
    def grand_total(self):
        return r2(sum(l.total for l in self.lines))

    @property
    def grand_average(self):
        return r2(self.grand_total / len(self.months)) if self.months else 0.0

    def post_lines(self):
        return [m for l in self.lines for m in (l.members if l.is_group else [l])]


def month_list(start, end):
    months, cur = [], start.replace(day=1)
    while cur <= end.replace(day=1) and len(months) < 240:
        months.append(cur)
        cur = add_months(cur, 1)
    return months


def post_balance(operations, splits, posts, groups, selected, start, end, pointed_only=False):
    """Totals per post and per month. Posts of a selected group are summed on the group's line;
    split operations count per sub-operation post (RealBank 1.8.3 behaviour)."""
    months = month_list(start, end)
    index = {m: i for i, m in enumerate(months)}
    wanted = set(selected)
    cells = {p: [None] * len(months) for p in selected}
    by_parent = {}
    for s in splits:
        by_parent.setdefault(s.parent_id, []).append(s)
    for op in operations:
        if not (start <= op.date <= end) or (pointed_only and op.status != POINTED):
            continue
        i = index.get(op.date.replace(day=1))
        if i is None:
            continue
        parts = [(s.post, s.amount) for s in by_parent.get(op.id, [])] if op.has_splits else [(op.post, op.amount)]
        for post, amount in parts:
            if post in wanted:
                cells[post][i] = r2((cells[post][i] or 0) + amount)
    by_name = {p.name: p for p in posts}

    def line(name):
        p = by_name.get(name)
        return BalanceLine(name, False, cells.get(name, [None] * len(months)), p.budget if p else 0.0,
                           p.color if p else (153, 153, 153))

    lines, grouped = [], set()
    for g in groups:
        members = [p for p in g.posts if p in wanted]
        if not members:
            continue
        grouped.update(members)
        mlines = sorted((line(p) for p in members), key=lambda l: fold(l.name))
        values = []
        for i in range(len(months)):
            vs = [m.values[i] for m in mlines if m.values[i] is not None]
            values.append(r2(sum(vs)) if vs else None)
        lines.append(BalanceLine(g.name, True, values, r2(sum(m.budget for m in mlines)), g.color, mlines))
    lines += [line(p) for p in selected if p not in grouped]
    lines.sort(key=lambda l: fold(l.name))
    return PostBalance(months, lines)


def month_title(d):
    return f"{month_names()[d.month - 1]} {d.year % 100:02d}"


def balance_curve(initial, operations, start, end):
    """Pointed balance at the end of each day with operations, between start and end."""
    total = initial.bank
    points = []
    for op in chronological([o for o in operations if o.status == POINTED]):
        total += op.amount
        if start <= op.date <= end:
            if points and points[-1][0] == op.date:
                points[-1] = (op.date, r2(total))
            else:
                points.append((op.date, r2(total)))
    return points


# -- duplicates, splits, cards -------------------------------------------------------------------

def duplicates(operations):
    """Operations sharing date, label and amount with an earlier one (the first is kept)."""
    seen, dupes = set(), []
    for op in chronological(operations):
        key = (op.date, op.label, r2(op.amount))
        if key in seen:
            dupes.append(op.id)
        else:
            seen.add(key)
    return dupes


def rebalance_splits(subs, total, default_post):
    """Recomputes the "Par défaut" line so the sub-operations add up to the parent amount."""
    others = [s for s in subs if s.label != DEFAULT_SPLIT_LABEL]
    rest = r2(total - sum(s.amount for s in others))
    existing = next((s for s in subs if s.label == DEFAULT_SPLIT_LABEL), None)
    if rest != 0 or existing:
        line = existing or SubOperation(label=DEFAULT_SPLIT_LABEL, post=default_post)
        line.amount = rest
        line.post = line.post or default_post
        others.insert(0, line)
    return others


def card_period(due_day, today=None, previous=False):
    """Card period ending on the due day: from the day after the previous due day."""
    today = today or dt.date.today()
    day = min(max(due_day or 1, 1), 28)
    end = today.replace(day=day)
    if today > end:
        end = add_months(end, 1)
    if previous:
        end = add_months(end, -1)
    start = add_months(end, -1) + dt.timedelta(days=1)
    return start, end


def next_check_number(checkbook):
    """Reference for a new cheque and the checkbook's next serial (0 once the book is used up)."""
    if not checkbook or not checkbook.next_serial:
        return "", checkbook.next_serial if checkbook else 0
    number = checkbook.next_serial
    last = checkbook.start_serial + checkbook.count - 1
    return str(number), (0 if number >= last else number + 1)


# -- IBAN / RIB ------------------------------------------------------------------------------------

def _letters_to_digits(s):
    return "".join(str(int(c, 36)) for c in s.upper() if c.isalnum())


def rib_key(bank, teller, account):
    """French RIB key: 97 - ((89*bank + 15*teller + 3*account) mod 97), letters mapped to digits."""
    table = {**{c: d for c, d in zip("ABCDEFGHI", "123456789")}, **{c: d for c, d in zip("JKLMNOPQR", "123456789")},
             **{c: d for c, d in zip("STUVWXYZ", "23456789")}}
    conv = lambda s: int("".join(table.get(c, c) for c in s.upper() if c.isalnum()) or 0)
    return f"{97 - (89 * conv(bank) + 15 * conv(teller) + 3 * conv(account)) % 97:02d}"


def iban_check_digits(country, bban):
    n = int(_letters_to_digits(bban + country + "00"))
    return f"{98 - n % 97:02d}"


def iban_valid(iban):
    s = "".join(iban.split()).upper()
    return len(s) > 4 and int(_letters_to_digits(s[4:] + s[:4])) % 97 == 1
