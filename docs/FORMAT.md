# The RealBank `.rbk` file format

These notes describe what RealBank reads and writes. They come from three sources:

- files written by RealBank 1.8.3, kept in `tests/fixtures`;
- the RealBank 2.3.2 binary (Xojo, Mach-O i386), studied with Ghidra (through the rea MCP server) and with `llvm-objdump`;
- MacBanque (GPLv3, github.com/jyleseigneur/MacBanque), whose documentation of the 1.8 format was the starting point.

## Container

A `.rbk` file is a plain SQLite 3 database. RealBank creates it with `page_size = 1024`.

Rows have no explicit key: everything is addressed by SQLite's implicit `rowid`. Split lines reference their parent operation by its `rowid` (`TableSub.linkid`).

**Never run `VACUUM` on an account.** It can renumber the rowids and detach the split lines from their operations.

## Tables

These are the `CREATE TABLE` statements of RealBank 2.3.2, stored verbatim in the binary:

| Table | Columns |
|---|---|
| `TableOwner10` | title, name, first, address, zipcode, city, perso1, perso2 |
| `TableBank` | name, contact, phone, address1, address2, zipcode, city, webaddress, code, teller, account, key, domiciliation, iban1, iban2, bic |
| `TableBalance` | bank, engaged, planned |
| `TableAccount` | creationdate, label, post, mode, reference, operation, amount, status, checked, flagsub, linkid, linkpath, linkfile, note |
| `TableSub` | linkid, label, post, amount |
| `TableMode` | name, type, idlink |
| `TableCheck` | name, startserial, nb, nextserial |
| `TableCard` | name, serial, limitdate, day, amount |
| `TablePost` | name, budget, red, green, blue, type |
| `TableGroup` | name, budget, red, green, blue, type, content |
| `TableInput` | name, label, post, mode, operation, amount, status, linkfile |
| `TableAuto` | name, label, post, mode, operation, amount, status, startdate, enddate, nbperiod, period, nextdate, valid, linkfile, flagunlimit, gap |
| `TablePwd` | valid, content |

### Differences between versions

- **The holder table carries the format revision in its name.** RealBank Mac 2.3.2 creates `TableOwner10`, reads `TableOwner4`, `5`, `8` and `9`, and runs `DROP TABLE TableOwner9` when it migrates a file. Files from RealBank Mac 1.8.3 use `TableOwner8`. RealBank uses whichever table has the highest number and never renames it, so an old file keeps its layout.
- **`TableInput.linkfile` exists only from RealBank Mac 2.x.** It holds the predefined internal transfers. RealBank writes this column only if it exists.
- **RealBank 2.x keeps a backup when it migrates an old file.** The copy is named `X (ancienne version).rbk`.

## Values

- **Dates** are text `YYYY-MM-DD 00:00:00`. Some files contain a real time, for example `2026-09-30 08:41:13`. Some columns are NULL. Only the date part is used.
- **Amounts** are REAL with 2 decimals. Every amount is signed: debits are negative, credits positive. `operation` gives the direction (0 = debit, 1 = credit) and always agrees with the sign. The same applies to `TableInput.amount`, `TableAuto.amount`, and post and group budgets (an expense budget is negative).
- **`status`**: 0 = cleared (Pointé), 1 = committed (Engagé), 2 = planned (Prévu).
- **`TableBalance`**:
  - row 1 holds the opening balances;
  - row 2 holds the current balances that RealBank displays.

  RealBank recomputes row 2 after every change, so RealBank Mac shows correct figures if it opens the file again.
- **Balance rules**, each starting from the opening bank balance:
  - Banque = cleared operations only;
  - Engagé = cleared + committed;
  - Prévu = all operations.
- **Running balance** (Solde Prog.): planned balance in date order. Ties are broken by rowid.
- **Text columns** can be NULL. They are read as empty strings.

## Split operations

- `TableAccount.flagsub = 1` marks a split operation.
- Its lines are the `TableSub` rows whose `linkid` is its rowid.
- The first line, labelled `Par défaut`, takes the rest: the operation amount minus the other lines. The lines always add up to the operation amount.

## Payment modes

- `TableMode.type`: 0 = other, 1 = chequebook, 2 = card.
- `idlink` is the 0-based index of the chequebook (`TableCheck`) or card (`TableCard`) in rowid order.
- The modes `Virement`, `Remise` and `Fictif` are reserved: RealBank uses them for transfers, cheque deposits and balance corrections.

## Groups

`TableGroup.content` lists the group's posts, separated by `;`.

## Internal transfers

An internal transfer is a pair of operations, one in each account:

- both operations have `linkid = 1`;
- `linkpath` holds the HFS path of the other account (`Macintosh HD:Users:me:Documents:Comptes:Livret.rbk`);
- the second operation is the mirror of the first: opposite direction, opposite amount, same label and date.

To find the mirror again, RealBank Mac and RealBank look in the other file for an operation that meets three conditions:

- `linkid = 1`;
- the same label;
- the opposite amount;
- a `linkpath` pointing back to the first file.

**Paths on Linux.** HFS paths do not exist on Linux, so RealBank resolves them by file name. It looks first next to the current account, then in its parent folder. When it creates a transfer, RealBank writes an HFS-like path built from the Linux path. RealBank Mac also only needs the file name to work.

**Attachments.** `linkfile` holds the HFS path of the attached file. It is resolved the same way, and also in the attachments folder set in the preferences.

## Scheduled operations (`TableAuto`)

- `period`: 0 = day, 1 = week, 2 = month, 3 = quarter, 4 = year.
- `nbperiod`: "every n periods".
- `nextdate` is the next due date. It is NULL when the schedule is suspended.
- `valid` marks the schedule as active.
- `flagunlimit`: there is no end date.
- `gap`: the number of days before the due date at which the operation is generated.

When an account opens, every due occurrence is generated, including missed ones, and `nextdate` advances past them. RealBank asks for confirmation first.

## Label tags

Labels in predefined and scheduled operations can contain tags, which are replaced when the operation is created:

| Tag | Replaced by |
|---|---|
| `<M>` | month name |
| `<m>` | month number |
| `<A>` | year |
| `<a>` | 2-digit year |
| `<T>` | quarter in words (`1er trimestre`) |
| `<t>` | `T1`…`T4` |
| `<s>` | ISO week number |
| `<j>` | day of the month |
| `<?>` | a value asked when the operation is created |

`M`, `m`, `A` and `a` accept an offset: `<M-1>`, `<A+1>`.

## Password (`TablePwd`)

`valid = 1` means the account is protected. **The data itself is never encrypted**: anyone can read a protected file with `sqlite3`. The password only stops RealBank from opening the file.

The binary shows how the password is checked:

- Two helper methods, `BlowFishCrypt` and `BlowFishDecrypt`, use the Einhugur `BlowfishCBC` class.
- The key is the constant `T8s0pCPHaEgu`, embedded in the binary.
- The plaintext is the password followed by 7 random characters between `!` and `Z`, encrypted with `Encrypt` and then `FinishEncrypt`.
- The IV, the padding and the outer encoding of `content` were not recovered, and there is no test vector.

**What RealBank does.** It does not check RealBank Mac passwords. When it opens a protected account, it offers three choices:

- open read-only;
- open and keep the protection;
- remove the protection: it sets `valid = 0` and clears `content`, after making a backup.

## Files not supported

These are RealBank Mac's own binary formats. They are not documented and RealBank does not read them:

- `.gbs`: saved account groups;
- `.chq`: cheque deposit slips.

RealBank keeps its own equivalent in `~/.config/realbank/settings.json`: the accounts of the global window and the saved searches.
