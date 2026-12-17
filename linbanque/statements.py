"""Bank statements (OFX, QIF, CSV): import, automatic pointing, CSV export."""

import datetime as dt
import re
from dataclasses import dataclass, field

from .i18n import _, status_label
from .logic import chronological
from .rbk import POINTED, r2

ENCODINGS = {"UTF-8": "utf-8", "MacRoman": "mac_roman", "ISOLatin1": "latin-1", "WindowsANSI": "cp1252"}


@dataclass
class Line:
    date: dt.date
    amount: float          # signed
    label: str
    reference: str = ""
    selected: bool = True
    uid: int = field(default=0)


def decode(data, encoding=None):
    if encoding:
        try:
            return data.decode(ENCODINGS.get(encoding, encoding))
        except (UnicodeDecodeError, LookupError):
            pass
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def detect(text, ext):
    ext = ext.lower().lstrip(".")
    if ext in ("ofx", "qfx") or "<OFX>" in text.upper() or "<STMTTRN>" in text.upper():
        return "ofx"
    if ext == "qif" or text.lstrip().startswith("!Type") or text.lstrip().startswith("!Account"):
        return "qif"
    if ext == "exl":
        return "exl"
    return "csv"


def parse(data, ext="", separator=";", delimiter='"', encoding=None, skip_first=False):
    text = decode(data, encoding)
    kind = detect(text, ext)
    if kind == "ofx":
        lines = parse_ofx(text)
    elif kind == "qif":
        lines = parse_qif(text)
    else:
        lines = parse_csv(text, "\t" if kind == "exl" else separator, delimiter, skip_first)
    for i, l in enumerate(lines):
        l.uid = i
    return lines


def ofx_account(text):
    """Bank code, branch and account number declared by an OFX file (BANKACCTFROM)."""
    def tag(name):
        m = re.search(rf"<{name}>\s*([^<\r\n]+)", text, re.I)
        return m.group(1).strip() if m else ""
    return tag("BANKID"), tag("BRANCHID"), tag("ACCTID")


def parse_ofx(text):
    out = []
    for block in re.split(r"<STMTTRN>", text, flags=re.I)[1:]:
        body = re.split(r"</STMTTRN>", block, flags=re.I)[0]

        def tag(name):
            m = re.search(rf"<{name}>\s*([^<\r\n]*)", body, re.I)
            v = m.group(1).strip() if m else ""
            return v or None
        d = compact_date(tag("DTPOSTED") or "")
        amount = parse_amount(tag("TRNAMT") or "")
        if d is None or amount is None:
            continue
        label = " ".join(x for x in (tag("NAME"), tag("MEMO")) if x)
        out.append(Line(d, amount, entities(label), tag("CHECKNUM") or tag("FITID") or ""))
    return out


def entities(s):
    for a, b in (("&lt;", "<"), ("&gt;", ">"), ("&apos;", "'"), ("&quot;", '"'), ("&amp;", "&")):
        s = s.replace(a, b)
    return s


def compact_date(s):
    try:
        return dt.datetime.strptime(s[:8], "%Y%m%d").date()
    except ValueError:
        return None


def parse_qif(text):
    out = []
    date = amount = None
    payee = memo = number = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        code, value = line[0], line[1:]
        if code == "D":
            date = parse_date(value)
        elif code in "TU":
            amount = parse_amount(value)
        elif code == "P":
            payee = value
        elif code == "M":
            memo = value
        elif code == "N":
            number = value
        elif code == "^":
            if date and amount is not None:
                out.append(Line(date, amount, payee or memo, number))
            date = amount = None
            payee = memo = number = ""
    return out


def split_csv(line, separator, delimiter='"'):
    fields, cur, quoted = [], [], False
    for ch in line:
        if delimiter and ch == delimiter:
            quoted = not quoted
        elif ch == separator and not quoted:
            fields.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    fields.append("".join(cur).strip())
    return fields


def parse_csv(text, separator=";", delimiter='"', skip_first=False):
    """date ; libellé ; montant   or   date ; libellé ; débit ; crédit."""
    out = []
    lines = [l for l in text.splitlines() if l.strip()]
    for raw in lines[1:] if skip_first else lines:
        f = split_csv(raw, separator, delimiter)
        if len(f) < 3:
            continue
        d = parse_date(f[0])
        if d is None:
            continue
        if len(f) >= 4 and (f[2] == "" or f[3] == ""):
            amount = (parse_amount(f[3]) or 0) - abs(parse_amount(f[2]) or 0)
        else:
            amount = next((a for a in map(parse_amount, f[2:]) if a is not None), None)
        if amount is not None:
            out.append(Line(d, amount, f[1]))
    return out


def parse_amount(s):
    t = (s or "").replace("€", "").replace(" ", "").replace("\u00a0", "").replace("\u202f", "").strip()
    if not t:
        return None
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def parse_date(s):
    v = (s or "").strip().replace("'", "/").replace(" ", "")
    parts = re.split(r"[/.\-]", v)
    if len(parts) == 3 and len(parts[0]) <= 2 and len(parts[2]) == 2:
        try:
            y = int(parts[2])
            return dt.date(2000 + y if y < 50 else 1900 + y, int(parts[1]), int(parts[0]))
        except ValueError:
            return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%Y%m%d", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    return None


def match(lines, operations, tolerance_days=10):
    """Pairs statement lines with unpointed operations of the same amount, the closest date first.
    Returns {line.uid: operation.id}."""
    available = [o for o in operations if o.status != POINTED]
    result = {}
    for line in sorted(lines, key=lambda l: l.date):
        cands = [o for o in available
                 if abs(o.amount - line.amount) < 0.005 and abs((o.date - line.date).days) <= tolerance_days]
        if cands:
            best = min(cands, key=lambda o: abs((o.date - line.date).days))
            result[line.uid] = best.id
            available.remove(best)
    return result


def export_csv(operations, separator=";", delimiter='"'):
    """Date;Libellé;Poste;Mode;Référence;Montant;Statut — RealBank's export."""
    q = delimiter or ""
    quote = lambda s: q + str(s).replace(q, "") + q if q else str(s).replace(separator, " ")
    head = [_("Date"), _("Libellé"), _("Poste"), _("Mode"), _("Référence"), _("Montant"), _("Statut")]
    rows = [separator.join(quote(h) for h in head)]
    for op in chronological(operations):
        rows.append(separator.join([quote(op.date.strftime("%d/%m/%Y")), quote(op.label), quote(op.post),
                                    quote(op.mode), quote(op.reference), f"{r2(op.amount):.2f}".replace(".", ","),
                                    quote(status_label(op.status))]))
    return "\n".join(rows) + "\n"
