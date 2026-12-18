"""RealBank stores file references (internal transfers, attachments) as classic Mac HFS paths:
"Macintosh HD:Users:jean:Documents:Compte B.rbk". On Linux the original volume does not exist,
so references are resolved by file name next to the account, the way accounts are usually moved."""

import os

BOOT_VOLUME = "Macintosh HD"


def to_hfs(path):
    """POSIX path -> HFS path, as RealBank would have written it on a Mac."""
    parts = [p.replace(":", "/") for p in os.path.abspath(path).split(os.sep) if p]
    return ":".join([BOOT_VOLUME] + parts)


def file_name(ref):
    """Last component of an HFS or POSIX reference."""
    if not ref:
        return ""
    if ref.startswith("/"):
        return os.path.basename(ref.rstrip("/"))
    return ref.rstrip(":").split(":")[-1].replace("/", ":")


def from_hfs(ref):
    """HFS path -> POSIX path (without checking it exists)."""
    if not ref:
        return None
    if ref.startswith("/"):
        return ref
    parts = [p.replace("/", ":") for p in ref.split(":")]
    if len(parts) < 2:
        return None
    return "/" + "/".join(parts[1:])


def resolve(ref, near):
    """Finds a referenced file: its own path if it exists, else the same name next to `near`
    (the account file) or in its parent folders' usual layout."""
    if not ref:
        return None
    direct = from_hfs(ref)
    if direct and os.path.exists(direct):
        return direct
    name = file_name(ref)
    if not name:
        return None
    base = os.path.dirname(os.path.abspath(near))
    for folder in (base, os.path.dirname(base)):
        candidate = os.path.join(folder, name)
        if os.path.exists(candidate):
            return candidate
    return None
