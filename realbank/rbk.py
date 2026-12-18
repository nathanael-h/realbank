"""Reading and writing RealBank account files (.rbk).

A .rbk file is a SQLite 3 database. The tables below were confirmed in the RealBank 2.3.2 binary
(the CREATE TABLE statements are stored verbatim in it) and in files written by RealBank 1.8.3:

- the holder table is named after the format revision: TableOwner4/5/8/9/10 (RealBank 2.3.2
  creates TableOwner10 and reads the older ones);
- RealBank 2.x added a `linkfile` column to TableInput (predefined internal transfers).

Everything else is identical between 1.8 and 2.3. Rows are addressed by SQLite's implicit rowid,
which TableSub.linkid references: the database is therefore never VACUUMed (that could renumber
rowids and break split operations).
"""

import datetime as _dt
import os
import shutil
import sqlite3
from dataclasses import dataclass, field

# Operation status (TableAccount.status)
POINTED, ENGAGED, PLANNED = 0, 1, 2
# Operation kind (TableAccount.operation)
DEBIT, CREDIT = 0, 1
# Payment tool type (TableMode.type)
TOOL_OTHER, TOOL_CHECKBOOK, TOOL_CARD = 0, 1, 2
# Post type (TablePost.type)
POST_EXPENSE, POST_INCOME = 0, 1
# Period units (TableAuto.period), order of RealBank's menu
DAY, WEEK, MONTH, QUARTER, YEAR = 0, 1, 2, 3, 4

RESERVED_MODES = ("Virement", "Remise", "Fictif")
DEFAULT_SPLIT_LABEL = "Par défaut"

SCHEMA_V10 = [
    "CREATE TABLE TableOwner10 (title varchar , name varchar , first varchar , address varchar , zipcode varchar , city varchar , perso1 varchar , perso2 varchar)",
    "CREATE TABLE TableBank (name varchar , contact varchar , phone varchar , address1 varchar , address2 varchar , zipcode varchar , city varchar , webaddress varchar , code varchar , teller varchar , account varchar , key varchar , domiciliation varchar , iban1 varchar , iban2 varchar , bic varchar)",
    "CREATE TABLE TableBalance (bank currency , engaged currency , planned currency)",
    "CREATE TABLE TableAccount (creationdate date , label varchar , post varchar , mode varchar , reference varchar , operation integer , amount currency , status integer , checked boolean , flagsub boolean , linkid integer , linkpath varchar , linkfile varchar , note varchar)",
    "CREATE TABLE TableSub (linkid integer , label varchar , post varchar , amount currency)",
    "CREATE TABLE TableMode (name varchar , type integer , idlink integer)",
    "CREATE TABLE TableCheck (name varchar , startserial integer , nb integer , nextserial integer)",
    "CREATE TABLE TableCard (name varchar , serial varchar , limitdate date , day integer , amount currency)",
    "CREATE TABLE TablePost (name varchar , budget currency , red integer , green integer , blue integer , type integer)",
    "CREATE TABLE TableGroup (name varchar , budget currency , red integer , green integer , blue integer , type integer , content varchar)",
    "CREATE TABLE TableInput (name varchar , label varchar , post varchar , mode varchar , operation integer , amount currency , status integer , linkfile varchar)",
    "CREATE TABLE TableAuto (name varchar , label varchar , post varchar , mode varchar , operation integer , amount currency , status integer , startdate date , enddate date , nbperiod integer , period integer , nextdate date , valid boolean , linkfile varchar , flagunlimit boolean , gap integer)",
    "CREATE TABLE TablePwd (valid boolean , content varchar)",
]

DEFAULT_MODES = [("Chèque", TOOL_CHECKBOOK, 0), ("Carte", TOOL_CARD, 0), ("Prélèvement", TOOL_OTHER, -1),
                 ("Virement", TOOL_OTHER, -1), ("Remise", TOOL_OTHER, -1), ("Dépot", TOOL_OTHER, -1),
                 ("Fictif", TOOL_OTHER, -1)]


class RBKError(Exception):
    pass


def r2(value):
    """Rounds to cents (amounts are stored as SQLite REAL)."""
    return round((value or 0) + 0.0, 2)


def signed(kind, amount):
    """RealBank stores debits negative and credits positive, whatever the user typed."""
    return -abs(amount) if kind == DEBIT else abs(amount)


def encode_date(d):
    return d.strftime("%Y-%m-%d 00:00:00") if d else ""


def decode_date(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        return _dt.date.fromisoformat(s[:10])
    except ValueError:
        return None


def _s(v):
    return "" if v is None else str(v)


def _i(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


@dataclass
class Operation:
    id: int = 0                      # rowid, 0 until inserted
    date: _dt.date = field(default_factory=_dt.date.today)
    label: str = ""
    post: str = ""
    mode: str = ""
    reference: str = ""
    kind: int = DEBIT
    amount: float = 0.0              # signed
    status: int = ENGAGED
    has_splits: bool = False         # flagsub
    link_id: int = 0                 # 1 = internal transfer
    link_path: str = ""              # HFS path of the other account of a transfer
    link_file: str = ""              # HFS path of the attached file
    note: str = ""

    @property
    def is_transfer(self):
        return self.link_id != 0 and bool(self.link_path)

    @property
    def expense(self):
        return -self.amount if self.amount < 0 else 0.0

    @property
    def income(self):
        return self.amount if self.amount > 0 else 0.0


@dataclass
class SubOperation:
    id: int = 0
    parent_id: int = 0
    label: str = ""
    post: str = ""
    amount: float = 0.0


@dataclass
class Post:
    id: int = 0
    name: str = "Sans titre"
    budget: float = 0.0              # monthly, signed
    color: tuple = (153, 153, 153)
    type: int = POST_EXPENSE


@dataclass
class PostGroup:
    id: int = 0
    name: str = "Sans titre"
    budget: float = 0.0
    color: tuple = (153, 153, 153)
    type: int = POST_EXPENSE
    posts: list = field(default_factory=list)   # stored as "a;b;c"


@dataclass
class PaymentMode:
    id: int = 0
    name: str = "Sans titre"
    type: int = TOOL_OTHER
    tool_index: int = -1             # 0-based index into checkbooks or cards

    @property
    def reserved(self):
        return self.name in RESERVED_MODES


@dataclass
class Checkbook:
    id: int = 0
    name: str = "Sans titre"
    start_serial: int = 0
    count: int = 40
    next_serial: int = 0


@dataclass
class Card:
    id: int = 0
    name: str = "Sans titre"
    serial: str = ""
    expiry: _dt.date = None
    due_day: int = 0
    monthly_limit: float = 0.0


@dataclass
class Predefined:
    id: int = 0
    name: str = "Sans titre"
    label: str = ""
    post: str = ""
    mode: str = ""
    kind: int = DEBIT
    amount: float = 0.0
    status: int = ENGAGED
    target_account: str = ""         # linkfile (RealBank 2.x)


@dataclass
class Scheduled:
    id: int = 0
    name: str = "Sans titre"
    label: str = ""
    post: str = ""
    mode: str = ""
    kind: int = DEBIT
    amount: float = 0.0
    status: int = ENGAGED
    start: _dt.date = field(default_factory=_dt.date.today)
    end: _dt.date = field(default_factory=_dt.date.today)
    every: int = 1                   # nbperiod
    unit: int = MONTH                # period
    next_date: _dt.date = None       # None = suspended
    active: bool = False             # valid
    target_account: str = ""         # linkfile: internal transfer destination
    unlimited: bool = False          # flagunlimit
    days_before: int = 0             # gap


@dataclass
class Owner:
    title: str = ""
    name: str = ""
    first: str = ""
    address: str = ""
    zipcode: str = ""
    city: str = ""
    perso1: str = ""
    perso2: str = ""


@dataclass
class Bank:
    name: str = ""
    contact: str = ""
    phone: str = ""
    address1: str = ""
    address2: str = ""
    zipcode: str = ""
    city: str = ""
    webaddress: str = ""
    code: str = ""
    teller: str = ""
    account: str = ""
    key: str = ""
    domiciliation: str = ""
    iban1: str = ""
    iban2: str = ""
    bic: str = ""


@dataclass
class Balances:
    bank: float = 0.0
    engaged: float = 0.0
    planned: float = 0.0


OWNER_FIELDS = ["title", "name", "first", "address", "zipcode", "city", "perso1", "perso2"]
BANK_FIELDS = ["name", "contact", "phone", "address1", "address2", "zipcode", "city", "webaddress", "code",
               "teller", "account", "key", "domiciliation", "iban1", "iban2", "bic"]


class RBKFile:
    """One open account file. Every change is written immediately, like RealBank."""

    def __init__(self, path, readonly=False):
        self.path = os.path.abspath(path)
        if not os.path.exists(self.path):
            raise RBKError(f"{path}: file not found")
        uri = "file:" + self.path.replace("?", "%3f").replace("#", "%23") + ("?mode=ro" if readonly else "")
        try:
            self.db = sqlite3.connect(uri, uri=True, isolation_level=None)
            tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.DatabaseError as e:
            raise RBKError(str(e)) from e
        if "TableAccount" not in tables or "TableBalance" not in tables:
            self.db.close()
            raise RBKError("not a RealBank account")
        self.readonly = readonly
        owners = sorted((t for t in tables if t.startswith("TableOwner") and t[10:].isdigit()),
                        key=lambda t: int(t[10:]))
        self.owner_table = owners[-1] if owners else "TableOwner10"
        self.tables = tables
        self.input_has_link = "linkfile" in self.columns("TableInput") if "TableInput" in tables else False

    # -- helpers ---------------------------------------------------------------------------

    def columns(self, table):
        return [r[1] for r in self.db.execute(f'PRAGMA table_info("{table}")')]

    def rows(self, sql, args=()):
        cur = self.db.execute(sql, args)
        names = [d[0].lower() for d in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

    def execute(self, sql, args=()):
        return self.db.execute(sql, args)

    def transaction(self):
        return _Transaction(self.db)

    def close(self):
        self.db.close()

    def __del__(self):
        db = getattr(self, "db", None)
        if db is not None:
            db.close()

    @classmethod
    def create(cls, path, owner=None, bank=None, initial=0.0):
        """New empty account with RealBank 2.3.2's layout (1 KB pages, rollback journal)."""
        if os.path.exists(path):
            os.remove(path)
        db = sqlite3.connect(path, isolation_level=None)
        db.execute("PRAGMA page_size = 1024")
        db.execute("BEGIN")
        for sql in SCHEMA_V10:
            db.execute(sql)
        for _ in range(2):
            db.execute("INSERT INTO TableBalance (bank, engaged, planned) VALUES (?, ?, ?)", (initial,) * 3)
        db.executemany("INSERT INTO TableMode (name, type, idlink) VALUES (?, ?, ?)", DEFAULT_MODES)
        db.execute("INSERT INTO TableCheck (name, startserial, nb, nextserial) VALUES ('Mon chéquier', 0, 40, 0)")
        db.execute("INSERT INTO TableCard (name, serial, limitdate, day, amount) VALUES ('Ma carte', '', '', 0, 0)")
        db.execute("INSERT INTO TablePwd (valid, content) VALUES (0, '')")
        db.execute("COMMIT")
        db.close()
        f = cls(path)
        f.save_owner(owner or Owner())
        f.save_bank(bank or Bank())
        return f

    def copy_to(self, dest):
        """Consistent copy of the open file (backup, "Enregistrer une copie")."""
        dst = sqlite3.connect(dest)
        with dst:
            self.db.backup(dst)
        dst.close()

    # -- balances ----------------------------------------------------------------------------

    def load_balances(self):
        """Row 1: initial balances. Row 2: balances RealBank last computed (cache)."""
        rows = self.rows("SELECT rowid, bank, engaged, planned FROM TableBalance ORDER BY rowid")
        mk = lambda r: Balances(_f(r["bank"]), _f(r["engaged"]), _f(r["planned"])) if r else Balances()
        initial = mk(rows[0] if rows else None)
        return initial, (mk(rows[1]) if len(rows) > 1 else initial)

    def save_balances(self, current, initial=None):
        ids = [r[0] for r in self.db.execute("SELECT rowid FROM TableBalance ORDER BY rowid")]
        vals = lambda b: (r2(b.bank), r2(b.engaged), r2(b.planned))
        if initial is not None:
            if ids:
                self.execute("UPDATE TableBalance SET bank=?, engaged=?, planned=? WHERE rowid=?", vals(initial) + (ids[0],))
            else:
                self.execute("INSERT INTO TableBalance (bank, engaged, planned) VALUES (?, ?, ?)", vals(initial))
                ids = [self.db.execute("SELECT last_insert_rowid()").fetchone()[0]]
        if len(ids) > 1:
            self.execute("UPDATE TableBalance SET bank=?, engaged=?, planned=? WHERE rowid=?", vals(current) + (ids[1],))
        else:
            self.execute("INSERT INTO TableBalance (bank, engaged, planned) VALUES (?, ?, ?)", vals(current))

    def refresh_cached_balances(self):
        from . import logic
        initial, _ = self.load_balances()
        self.save_balances(logic.balances(initial, self.load_operations()))

    # -- operations --------------------------------------------------------------------------

    def load_operations(self):
        ops = []
        for r in self.rows("SELECT rowid, * FROM TableAccount ORDER BY creationdate, rowid"):
            ops.append(Operation(
                id=_i(r["rowid"]), date=decode_date(r.get("creationdate")) or _dt.date(1904, 1, 1),
                label=_s(r.get("label")), post=_s(r.get("post")), mode=_s(r.get("mode")),
                reference=_s(r.get("reference")), kind=_i(r.get("operation")), amount=_f(r.get("amount")),
                status=_i(r.get("status"), ENGAGED), has_splits=bool(_i(r.get("flagsub"))),
                link_id=_i(r.get("linkid")), link_path=_s(r.get("linkpath")), link_file=_s(r.get("linkfile")),
                note=_s(r.get("note"))))
        return ops

    def _op_values(self, op):
        return (encode_date(op.date), op.label, op.post, op.mode, op.reference, op.kind, r2(signed(op.kind, op.amount)),
                op.status, int(op.status == POINTED), int(op.has_splits), op.link_id, op.link_path, op.link_file, op.note)

    def insert_operation(self, op):
        cur = self.execute(
            "INSERT INTO TableAccount (creationdate, label, post, mode, reference, operation, amount, status, checked, "
            "flagsub, linkid, linkpath, linkfile, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            self._op_values(op))
        op.id = cur.lastrowid
        return op.id

    def update_operation(self, op):
        self.execute(
            "UPDATE TableAccount SET creationdate=?, label=?, post=?, mode=?, reference=?, operation=?, amount=?, "
            "status=?, checked=?, flagsub=?, linkid=?, linkpath=?, linkfile=?, note=? WHERE rowid=?",
            self._op_values(op) + (op.id,))

    def delete_operation(self, op_id):
        self.execute("DELETE FROM TableSub WHERE linkid=?", (op_id,))
        self.execute("DELETE FROM TableAccount WHERE rowid=?", (op_id,))

    # -- splits ------------------------------------------------------------------------------

    def load_splits(self):
        return [SubOperation(_i(r["rowid"]), _i(r.get("linkid")), _s(r.get("label")), _s(r.get("post")), _f(r.get("amount")))
                for r in self.rows("SELECT rowid, * FROM TableSub ORDER BY linkid, rowid")]

    def replace_splits(self, parent_id, subs):
        self.execute("DELETE FROM TableSub WHERE linkid=?", (parent_id,))
        for s in subs:
            self.execute("INSERT INTO TableSub (linkid, label, post, amount) VALUES (?, ?, ?, ?)",
                         (parent_id, s.label, s.post, r2(s.amount)))

    # -- configuration tables ----------------------------------------------------------------

    def load_posts(self):
        return [Post(_i(r["rowid"]), _s(r.get("name")), _f(r.get("budget")),
                     (_i(r.get("red"), 153), _i(r.get("green"), 153), _i(r.get("blue"), 153)), _i(r.get("type")))
                for r in self.rows("SELECT rowid, * FROM TablePost ORDER BY rowid")]

    def save_posts(self, posts):
        self.execute("DELETE FROM TablePost")
        for p in posts:
            self.execute("INSERT INTO TablePost (name, budget, red, green, blue, type) VALUES (?, ?, ?, ?, ?, ?)",
                         (p.name, r2(p.budget), *p.color, p.type))

    def load_groups(self):
        return [PostGroup(_i(r["rowid"]), _s(r.get("name")), _f(r.get("budget")),
                          (_i(r.get("red"), 153), _i(r.get("green"), 153), _i(r.get("blue"), 153)), _i(r.get("type")),
                          [p for p in _s(r.get("content")).split(";") if p])
                for r in self.rows("SELECT rowid, * FROM TableGroup ORDER BY rowid")]

    def save_groups(self, groups):
        self.execute("DELETE FROM TableGroup")
        for g in groups:
            self.execute("INSERT INTO TableGroup (name, budget, red, green, blue, type, content) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (g.name, r2(g.budget), *g.color, g.type, ";".join(g.posts)))

    def load_modes(self):
        return [PaymentMode(_i(r["rowid"]), _s(r.get("name")), _i(r.get("type")), _i(r.get("idlink"), -1))
                for r in self.rows("SELECT rowid, * FROM TableMode ORDER BY rowid")]

    def save_modes(self, modes):
        self.execute("DELETE FROM TableMode")
        for m in modes:
            self.execute("INSERT INTO TableMode (name, type, idlink) VALUES (?, ?, ?)", (m.name, m.type, m.tool_index))

    def load_checkbooks(self):
        return [Checkbook(_i(r["rowid"]), _s(r.get("name")), _i(r.get("startserial")), _i(r.get("nb")), _i(r.get("nextserial")))
                for r in self.rows("SELECT rowid, * FROM TableCheck ORDER BY rowid")]

    def save_checkbooks(self, books):
        self.execute("DELETE FROM TableCheck")
        for c in books:
            self.execute("INSERT INTO TableCheck (name, startserial, nb, nextserial) VALUES (?, ?, ?, ?)",
                         (c.name, c.start_serial, c.count, c.next_serial))

    def load_cards(self):
        return [Card(_i(r["rowid"]), _s(r.get("name")), _s(r.get("serial")), decode_date(r.get("limitdate")),
                     _i(r.get("day")), _f(r.get("amount")))
                for r in self.rows("SELECT rowid, * FROM TableCard ORDER BY rowid")]

    def save_cards(self, cards):
        self.execute("DELETE FROM TableCard")
        for c in cards:
            self.execute("INSERT INTO TableCard (name, serial, limitdate, day, amount) VALUES (?, ?, ?, ?, ?)",
                         (c.name, c.serial, encode_date(c.expiry), c.due_day, r2(c.monthly_limit)))

    def load_predefined(self):
        return [Predefined(_i(r["rowid"]), _s(r.get("name")), _s(r.get("label")), _s(r.get("post")), _s(r.get("mode")),
                           _i(r.get("operation")), _f(r.get("amount")), _i(r.get("status"), ENGAGED), _s(r.get("linkfile")))
                for r in self.rows("SELECT rowid, * FROM TableInput ORDER BY rowid")]

    def save_predefined(self, items):
        self.execute("DELETE FROM TableInput")
        for p in items:
            vals = [p.name, p.label, p.post, p.mode, p.kind, r2(signed(p.kind, p.amount)), p.status]
            if self.input_has_link:
                self.execute("INSERT INTO TableInput (name, label, post, mode, operation, amount, status, linkfile) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", vals + [p.target_account])
            else:
                self.execute("INSERT INTO TableInput (name, label, post, mode, operation, amount, status) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?)", vals)

    def load_scheduled(self):
        out = []
        for r in self.rows("SELECT rowid, * FROM TableAuto ORDER BY rowid"):
            start = decode_date(r.get("startdate")) or _dt.date.today()
            out.append(Scheduled(
                _i(r["rowid"]), _s(r.get("name")), _s(r.get("label")), _s(r.get("post")), _s(r.get("mode")),
                _i(r.get("operation")), _f(r.get("amount")), _i(r.get("status"), ENGAGED), start,
                decode_date(r.get("enddate")) or start, max(1, _i(r.get("nbperiod"), 1)), _i(r.get("period"), MONTH),
                decode_date(r.get("nextdate")), bool(_i(r.get("valid"))), _s(r.get("linkfile")),
                bool(_i(r.get("flagunlimit"))), _i(r.get("gap"))))
        return out

    def save_scheduled(self, items):
        self.execute("DELETE FROM TableAuto")
        for s in items:
            active = s.active and s.next_date is not None
            self.execute(
                "INSERT INTO TableAuto (name, label, post, mode, operation, amount, status, startdate, enddate, nbperiod, "
                "period, nextdate, valid, linkfile, flagunlimit, gap) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (s.name, s.label, s.post, s.mode, s.kind, r2(signed(s.kind, s.amount)), s.status, encode_date(s.start),
                 encode_date(s.end), s.every, s.unit, encode_date(s.next_date if active else None), int(active),
                 s.target_account, int(s.unlimited), s.days_before))

    def load_owner(self):
        if self.owner_table not in self.tables:
            return Owner()
        r = self.rows(f"SELECT * FROM {self.owner_table} LIMIT 1")
        return Owner(**{k: _s(r[0].get(k)) for k in OWNER_FIELDS}) if r else Owner()

    def save_owner(self, o):
        if self.owner_table not in self.tables:
            self.execute(SCHEMA_V10[0].replace("TableOwner10", self.owner_table))
            self.tables.add(self.owner_table)
        self.execute(f"DELETE FROM {self.owner_table}")
        self.execute(f"INSERT INTO {self.owner_table} ({', '.join(OWNER_FIELDS)}) VALUES ({', '.join('?' * 8)})",
                     [getattr(o, k) for k in OWNER_FIELDS])

    def load_bank(self):
        r = self.rows("SELECT * FROM TableBank LIMIT 1")
        return Bank(**{k: _s(r[0].get(k)) for k in BANK_FIELDS}) if r else Bank()

    def save_bank(self, b):
        self.execute("DELETE FROM TableBank")
        self.execute(f"INSERT INTO TableBank ({', '.join(BANK_FIELDS)}) VALUES ({', '.join('?' * 16)})",
                     [getattr(b, k) for k in BANK_FIELDS])

    # -- password ------------------------------------------------------------------------------
    # RealBank 2.3.2 stores in TablePwd.content the password followed by 7 random characters
    # ('!'..'Z'), encrypted with the Einhugur BlowfishCBC class and a key embedded in the program.
    # The account data itself is never encrypted: the password only guards RealBank's window.

    def password_enabled(self):
        if "TablePwd" not in self.tables:
            return False
        r = self.rows("SELECT valid FROM TablePwd LIMIT 1")
        return bool(r and _i(r[0].get("valid")))

    def remove_password(self):
        with self.transaction():
            self.execute("DELETE FROM TablePwd")
            self.execute("INSERT INTO TablePwd (valid, content) VALUES (0, '')")


class _Transaction:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.outer = not self.db.in_transaction   # nested blocks join the outer transaction
        if self.outer:
            self.db.execute("BEGIN")
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.outer:
            self.db.execute("ROLLBACK" if exc_type else "COMMIT")
        return False


def backup_path(path, folder=None, when=None):
    """"<name>_bkp_AAAA-MM-JJ.rbk", RealBank's backup naming."""
    when = when or _dt.date.today()
    base = os.path.splitext(os.path.basename(path))[0]
    return os.path.join(folder or os.path.dirname(path), f"{base}_bkp_{when.isoformat()}.rbk")


def backup(path, folder=None):
    dest = backup_path(path, folder)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(path, dest)
    return dest
