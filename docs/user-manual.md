# RealBank — User manual

RealBank manages your personal bank accounts on Linux. It is the successor of **RealBank Mac** (Mac OS X): it opens and edits your `.rbk` files directly, with no conversion. You keep working as before: the same account window, the three balances Bank / Committed / Planned, categories, budgets and scheduled transactions.

*Version française : [manuel-utilisateur.md](manuel-utilisateur.md).*

The interface follows RealBank's vocabulary. In the files and in the French interface:

| English | French |
|---|---|
| Category | Poste |
| Cleared | Pointé |
| Committed | Engagé |
| Planned | Prévu |
| Split | Ventilation |
| Category report | Balance des postes |

---

## Contents

1. [Installing and starting](#1-installing-and-starting)
2. [Bringing over your RealBank accounts](#2-bringing-over-your-realbank-accounts)
3. [Basic ideas](#3-basic-ideas)
4. [The account window](#4-the-account-window)
5. [Entering and editing transactions](#5-entering-and-editing-transactions)
6. [Clearing transactions](#6-clearing-transactions)
7. [Configuring the account](#7-configuring-the-account)
8. [Account settings and bank details](#8-account-settings-and-bank-details)
9. [Searching](#9-searching)
10. [Category report and charts](#10-category-report-and-charts)
11. [Import, export, print](#11-import-export-print)
12. [Cheque deposit](#12-cheque-deposit)
13. [Utilities](#13-utilities)
14. [The global window "My accounts"](#14-the-global-window-my-accounts)
15. [Preferences](#15-preferences)
16. [Keyboard shortcuts](#16-keyboard-shortcuts)
17. [Backups and security](#17-backups-and-security)
18. [Differences from RealBank](#18-differences-from-realbank)
19. [Frequently asked questions](#19-frequently-asked-questions)

---

## 1. Installing and starting

**Install from a store or a package** (the simplest way):

- Linux, Snap Store: `sudo snap install realbank`, or search for "RealBank" in Ubuntu's software centre ([snapcraft.io/realbank](https://snapcraft.io/realbank));
- Linux, Flatpak: download `realbank-<version>-x86_64.flatpak` from the [latest release](https://github.com/nathanael-h/realbank/releases/latest), then `flatpak install --user realbank-*.flatpak`;
- Windows: download `RealBank-<version>-windows.zip` from the [latest release](https://github.com/nathanael-h/realbank/releases/latest), unzip it and run `RealBank\RealBank.exe`. Preferences are kept in `%APPDATA%\realbank`.

With the Snap, to open accounts on a USB stick or external drive: `sudo snap connect realbank:removable-media`.

**From source.** RealBank needs Python 3.10 or later, GTK 4 and PyGObject. Most distributions provide them:

| Distribution | Command |
|---|---|
| Arch, Manjaro | `sudo pacman -S python-gobject gtk4` |
| Debian, Ubuntu | `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0` |
| Fedora | `sudo dnf install python3-gobject gtk4` |

**Try it without installing.** From the RealBank folder:

```sh
python3 -m realbank
python3 -m realbank "~/Documents/Accounts/Current account.rbk"   # opens an account directly
```

**Install for your user** (no administrator rights needed):

```sh
./install.sh
```

The script installs three things:

- the `realbank` command in `~/.local/bin`;
- the **RealBank** entry in the applications menu;
- the `.rbk` file association, so that double-clicking an account opens it in RealBank.

To uninstall: `./install.sh --remove`. Your accounts and preferences are kept.

**Language.** The interface is in English or French, following the system language. To change it, go to **Preferences › Startup › Interface language**, then restart RealBank.

## 2. Bringing over your RealBank accounts

1. On the Mac, copy your `.rbk` files. They are often in `Documents/Comptes RealBank`. Copy your attachments too, if you had any.
2. On Linux, put them in one folder, for example `~/Documents/Comptes RealBank Mac`. RealBank suggests that folder by default if it exists.
3. Open each account with **File › Open an account…** (Ctrl+O).

**Keep accounts linked by internal transfers in the same folder.** RealBank Mac stored the location of the other account as a Mac path (`Macintosh HD:Users:…`). RealBank finds that account by its file name, next to the open account or in its parent folder.

**Your files stay compatible with RealBank Mac.** RealBank writes the same format and recomputes the balances that RealBank Mac displays. You can therefore open an account on a Mac again.

**Password-protected accounts.** RealBank gives you three choices; see [§ 17](#17-backups-and-security).

## 3. Basic ideas

**The three balances.** Every transaction has a status:

| Status | Meaning | Default colour |
|---|---|---|
| **Cleared** | The transaction is on the bank statement. | blue |
| **Committed** | You made it (cheque written, card payment), but the bank has not booked it yet. | green |
| **Planned** | It will happen later (next month's rent, an instalment). | red |

The three balances start from the account's **opening balance**:

- **Bank**: opening balance + cleared transactions. It should match your bank statement.
- **Committed**: opening balance + cleared and committed transactions. This is what you really have.
- **Planned**: opening balance + all transactions. This is your balance once the planned transactions are done.

**Categories.** A category is a kind of income or expense: Food, Rent, Salary… Each category can have:

- a monthly budget;
- a colour, used in the charts;
- a type, Expense or Income.

**Category groups.** A group adds up several categories in the report. For example, the group "Household" covers Food, Cleaning and Home.

**Payment modes.** Cheque, Card, Direct debit… A mode can be linked to a **chequebook**, to number cheques automatically, or to a **card**, to track deferred debits. Three modes are reserved, and keep their French names in the files:

- **Virement**: internal transfers;
- **Remise**: cheque deposits;
- **Fictif**: balance corrections.

**Split.** One transaction can be spread over several categories. Example: a supermarket trip split between Food, Home and Clothing.

**Internal transfer.** A transfer between two of your accounts, for example from the current account to the savings account. RealBank creates the transaction in both accounts and keeps them in step.

## 4. The account window

![Account window](images/account-window.png)

From top to bottom, the window contains:

- **The menu bar**: File, Edit, Account, Utilities, Contact, Window, Help.
- **The toolbar**, with the most common commands:

  | Button | Action |
  |---|---|
  | Add | new transaction |
  | Edit | edit the selected transaction |
  | Delete | delete the selected transactions |
  | Attach | attach a file |
  | Configure | categories, modes, predefined and scheduled transactions |
  | Search | search transactions |
  | Print | print the account |
  | Auto-clear | clear with a bank statement |
  | Report | category report |
  | Bank | account settings |
  | Preferences | RealBank preferences |
  | My accounts | global window |

- **Balances**: Bank, Committed and Planned for the whole account.
- **Selection totals**: the same balances, computed on the selected transactions only. Select the transactions of a statement, for example, to check its total.
- **The transaction table**. Its columns:

  | Column | Content |
  |---|---|
  | Date | transaction date |
  | (icons) | 📎 attachment, 🗒 note, ⇄ internal transfer |
  | Label | description of the transaction |
  | Category | category |
  | Mode | payment mode |
  | Reference | cheque number, deposit number… |
  | Expense, Income | amount, in one column or the other |
  | Clr | tick box: cleared transaction |
  | Running bal. | running balance after the transaction |

  A split transaction shows a small triangle. Click it to see its split lines. Hover over a row to read its note, attachment and linked account.

- **The bottom bar**:
  - **Attachment** and **Note** open the attachment or note of the selected transaction;
  - **Searches** is the menu of saved searches, with **Show all**;
  - the number of transactions shown;
  - **BEP / RD** chooses the text colours: by status (Bank / Committed / Planned) or by direction (Income / Expenses).

**Selection.** Click for one row, Ctrl+click to add rows, Shift+click for a range, Ctrl+A for all. A right-click opens a context menu. A double-click or Enter edits the transaction.

Future transactions are highlighted. By default the newest are at the bottom, as in RealBank; both settings can be changed in the preferences.

## 5. Entering and editing transactions

![Editing a split transaction](images/transaction.png)

**New transaction** (Ctrl+N or the **Add** button). The form contains:

| Field | Content |
|---|---|
| Predefined transaction | Fills in the whole form from a predefined transaction (see [§ 7](#7-configuring-the-account)). |
| Date | Typed as dd/mm/yyyy, or picked in the calendar. |
| Label | While you type, labels already used are suggested. Click a suggestion to use it. |
| Category, Mode | Lists taken from the account configuration. |
| Reference | If the mode is linked to a chequebook, the **Cheque no.** button takes the next number and advances the chequebook. RealBank warns you when you use the last cheque. |
| Amount | Always positive. Choose **Debit** or **Credit**. Both comma and point are accepted. |
| Status | Cleared, Committed or Planned. |
| Internal transfer | Choose the other account. The mirror transaction is created there: a credit if you enter a debit, and the other way round. |
| Attachment | Invoice, receipt, PDF… The file stays where it is; RealBank only remembers its location. |
| Note | Free text. |
| Split | Add lines (label, category, amount). The first line, **Par défaut**, automatically takes the rest: the transaction amount minus the other lines. |

To save:

- **OK** saves and closes the form.
- **OK and next** saves and clears the form for the next entry.

**Edit**: double-click, Enter, Ctrl+Shift+M or the **Edit** button. For an internal transfer, a change of date, label, category, reference or amount is carried over to the linked transaction in the other account.

**Duplicate** (Ctrl+D) creates a copy of the selected transaction, dated today, with "Copy" added to the label.

**Delete** (Delete or Ctrl+Shift+Delete) deletes the selected transactions, after confirmation. An internal transfer is also deleted in the other account.

**Every change is written to the file immediately**, as in RealBank. There is no "Save" command.

## 6. Clearing transactions

Clearing means ticking the transactions that appear on the bank statement. The **Bank** balance should then equal the statement balance.

- **By hand**: tick the **Clr** box. Or select transactions and press Ctrl+T (**Clear / unclear**).
- **Automatically**: the **Auto-clear** button or Ctrl+* (see [§ 11](#11-import-export-print)).

**Mirror clearing.** When this preference is ticked, clearing an internal transfer also clears the linked transaction in the other account.

**If the Bank balance does not match the statement**, here is how to find the error:

1. Select the statement's transactions and compare the **Selection totals** with the statement total.
2. Look for transactions cleared by mistake with **Search**: criterion Status = Cleared, over the statement period.
3. If the difference comes from an old error you cannot find, use **Utilities › Fix the cleared balance**.

## 7. Configuring the account

Menu **Account › Categories…**, **Category groups…**, **Payment modes…**, etc., or the **Configure** button. A window with tabs opens:

- on the left, the list of items, with the buttons **+** (add), **−** (remove), **↑** and **↓** (order);
- on the right, the properties of the selected item.

Click **Save** to apply all tabs at once.

| Tab | Properties |
|---|---|
| **Categories** | name, type (Expense / Income), monthly budget, colour |
| **Groups** | name, type, budget, colour, categories in the group (tick boxes) |
| **Payment modes** | name; tool (Other, Cheque, Card); number of the linked chequebook or card, counting from 0 |
| **Chequebooks** | name, first number, number of cheques, next number |
| **Cards** | name, number, expiry date, statement day (deferred-debit cards), monthly limit |
| **Predefined transactions** | templates for frequent transactions: label, category, mode, direction, amount, status, and target account for an internal transfer |
| **Scheduled transactions** | transactions repeated automatically (details below) |

**Scheduled transactions.** Examples: rent, salary, subscriptions. In addition to the fields of predefined transactions, you set:

- **Start** and **End**, or **No end**;
- **Every** n **Days / Weeks / Months / Quarters / Years**;
- **Generate … days early**: the transaction is created a few days before it is due;
- **Next due date**: untick it to suspend the schedule;
- **Active**.

When an account is opened, RealBank lists the transactions that are due, including those missed if you have not opened the account for a while:

- **Save** creates the ticked transactions. Those you untick will not be offered again.
- **Later** asks again at the next opening.

**Tags in labels.** Labels of predefined and scheduled transactions can contain tags, replaced when the transaction is created:

| Tag | Replaced by | Example for 05/11/2008 |
|---|---|---|
| `<M>` | month name | November |
| `<m>` | month number | 11 |
| `<A>` | year | 2008 |
| `<a>` | 2-digit year | 08 |
| `<T>` | quarter | Quarter 4 |
| `<t>` | short quarter | T4 |
| `<s>` | week number | 45 |
| `<j>` | day | 05 |
| `<?>` | value asked at creation | — |

Month and year tags accept an offset. For example, `Rent (<M-1>)` gives "Rent (October)" for a November transaction.

## 8. Account settings and bank details

Open **Account › Account settings…** (Ctrl+K) or the **Bank** button. There you enter:

- the **holder**: title, name, first name, address;
- the **bank**: name, adviser, phone, address, website, branch;
- the **bank details (RIB)**: bank code, branch code, account number, key, IBAN, BIC.

The **Check / compute the key** button:

- checks the French RIB key, and computes it if it is empty;
- checks the IBAN, or computes it from a French RIB.

Two commands use this information:

- **Account › Print bank details (RIB)…** prints the bank details.
- **Contact › Go to my bank's website** opens the website you entered.

## 9. Searching

Menu **Account › Search…** (Ctrl+F) or the **Search** button. Tick the criteria you want:

| Criterion | Options |
|---|---|
| Label, Reference, Note | equal to, not equal to, starts with, ends with, contains, does not contain. Case and accents are ignored. |
| Category | with **include splits** to search the split lines too |
| Mode, Status, Direction | exact value |
| Amount, Date | equal to, not equal to, less than, greater than, between |
| With an attachment | yes |

By default a transaction must meet **all** the ticked criteria. Tick **at least one criterion** to keep the transactions that meet any one of them.

The table then shows only the transactions found. The bottom bar gives the search name and the number of results, and the **Selection totals** apply to what is shown. **Show all** (Ctrl+Shift+F) goes back to the whole account.

**Save a search.** Give it a name, then click **Save search**. It appears in the **Searches** menu of the bottom bar and works for all your accounts.

## 10. Category report and charts

![Category report](images/category-report.png)

Menu **Account › Category report…** (Ctrl+B) or the **Report** button.

1. Choose the period (**From**, **To**).
2. If needed, tick **Cleared transactions only**.
3. Choose the categories. The buttons **Tick all**, **Expenses**, **Income** and **None** help with the selection.
4. Click **Show**.

The result window has four tabs.

**Table.** One row per category and one column per month, then the columns Total, Monthly average, Budget and Result (average / budget in %).

- Categories of the same group are added up on the group row. Expand it to see the detail.
- A **green** cell is within the month's budget, a **red** cell is over it.
- Split transactions are counted line by line, each in its own category.

**Bar chart.** The monthly average of each row, in the category colour. The red line marks the budget.

**Pie chart.** How the total is shared between categories.

**Balance over time.** The cleared balance over the period.

## 11. Import, export, print

**Import** (File › Import…, Ctrl+I) adds to your account the transactions of a statement downloaded from your bank's website. Accepted formats:

- **OFX** (or QFX);
- **QIF**;
- **CSV**, in the form `date; label; amount` or `date; label; debit; credit`. The separator, delimiter, encoding and header line are set in the window.

Lines that already exist in the account (same date and amount) are unticked. Choose the status, category and mode for the new transactions, then click **Import**.

**Automatic clearing** (the **Auto-clear** button, Ctrl+*):

1. Load the bank statement.
2. RealBank matches each statement line with an **uncleared** transaction of the same amount, within a few days. The tolerance can be set; it is 10 days by default.
3. Check the matches and untick the wrong ones.
4. Click **Clear**.

You can also add the unmatched lines as new cleared transactions.

**Export** (Ctrl+E) saves the transactions as CSV, with the columns Date, Label, Category, Mode, Reference, Amount and Status. If several transactions are selected, only the selection is exported. The file opens in LibreOffice Calc or any other spreadsheet.

**Print** (Ctrl+P) prints the whole account or a period. You can also save to PDF from the print dialog.

**Print selection** (Ctrl+Alt+P) prints the selected transactions, or the result of a search, with their totals.

Printing options are set in **Preferences › Printing**: font, headers, lines, page numbers, date and time.

**Save a copy…** creates a copy of the account, named `Name_bkp_YYYY-MM-DD.rbk` by default.

## 12. Cheque deposit

Menu **Account › Cheque deposit…** (Ctrl+R).

1. Enter the date, the slip number and the category.
2. For each cheque, enter the drawer, their bank and the amount. The total updates as you type.
3. Click **OK**.

RealBank creates a credit transaction with mode **Remise**, split cheque by cheque. It can also print the deposit slip.

## 13. Utilities

| Command | Purpose |
|---|---|
| **Bulk change…** (Ctrl+G) | Changes the selected transactions at once: label (text replacement), date, category, mode, reference, status, note. Internal transfers are left untouched. |
| **Rename a category…** | Renames the category everywhere: transactions, splits, groups, predefined and scheduled transactions. |
| **Rename a payment mode…** | The same for a payment mode. |
| **Remove duplicates…** | Shows the transactions that have the same date, label and amount as another one, and offers to delete them. |
| **Fix the cleared balance…** | Enter the actual bank balance. RealBank creates a cleared transaction with mode **Fictif** to cover the difference. |
| **Fix the opening balances…** | Changes the account balance before its first transaction. |
| **Currency conversion…** | Multiplies every amount by a rate, for example 6.55957 to go from French francs to euros, and changes the currency symbol. A backup copy is made first. |
| **Forecasts…** (Ctrl+Shift+V) | Lists the scheduled transactions of this month and next month, with the planned balance after each one. |
| **Card check…** | For each card, over the current and the previous period (based on the statement day): number of transactions, amount spent, uncleared part, limit exceeded, upcoming expiry. |
| **Label history…** (Ctrl+Shift+H) | The labels already used, with how many times each was used. |
| **Add to the global window** (Ctrl+Shift+A) | Adds the account to "My accounts". |
| **Purge transactions…** | Removes cleared transactions up to a date. The opening balance is adjusted, so the balances stay the same. The removed transactions can be archived in a new account, and a backup copy is made first. |
| **Check the file…** | Checks the database integrity, the splits, unknown categories and modes, and the balances stored for RealBank. |
| **Password…** | Removes the password protection of a RealBank account (see [§ 17](#17-backups-and-security)). |

## 14. The global window "My accounts"

Menu **Window › Open / close the global window** (Ctrl+Shift+W) or the **My accounts** button. It shows the Bank, Committed and Planned balances of each of your accounts, and their total.

- **Add…** and **Remove** manage the list of accounts.
- Double-click an account to open it.
- **Consolidated report…** builds the category report over all these accounts at once.

The balances update whenever an open account changes. To open this window at startup, tick the matching option in **Preferences › Startup**.

## 15. Preferences

Menu **Edit › Preferences…** (Ctrl+,).

**Startup**

- interface language;
- account to open at startup;
- open the global window at startup;
- backup copy each time an account is opened, and its folder;
- accounts folder.

**Display**

- table font;
- grid lines;
- alternate row colours and their colour;
- highlighted future transactions and their colour;
- display order: newest at the bottom or at the top;
- text colours: BEP (Bank / Committed / Planned) or RD (Income / Expenses), and the five matching colours;
- currency symbol, its position, thousands separator.

**Printing**

- font;
- column headers;
- horizontal and vertical lines;
- page numbers;
- date and time.

**Other**

- label history while typing;
- mirror clearing for internal transfers;
- attachments and downloaded statements folders;
- CSV separator, delimiter and encoding.

**File › Reset preferences…** restores the default settings. Your accounts, the global window list and the saved searches are kept.

Preferences are stored in `~/.config/realbank/settings.json`.

## 16. Keyboard shortcuts

| Shortcut | Command |
|---|---|
| Ctrl+Shift+N | Create an account |
| Ctrl+O | Open an account |
| Ctrl+W | Close the account |
| Ctrl+I / Ctrl+E | Import / Export |
| Ctrl+P | Print |
| Ctrl+Alt+P | Print selection |
| Ctrl+Q | Quit |
| Ctrl+A | Select all |
| Ctrl+, | Preferences |
| Ctrl+N | New transaction |
| Ctrl+D | Duplicate |
| Ctrl+Shift+M, Enter, double-click | Edit |
| Delete, Ctrl+Shift+Delete | Delete |
| Ctrl+T | Clear / unclear |
| Ctrl+R | Cheque deposit |
| Ctrl+J | Attach a file |
| Ctrl+Shift+J | Open the attachment |
| Ctrl+L | Read the note |
| Ctrl+F | Search |
| Ctrl+Shift+F | Show all |
| Ctrl+K | Account settings |
| Ctrl+Shift+R | Print bank details |
| Ctrl+B | Category report |
| Ctrl+* | Automatic clearing |
| Ctrl+G | Bulk change |
| Ctrl+Shift+V | Forecasts |
| Ctrl+Shift+H | Label history |
| Ctrl+Shift+A | Add to the global window |
| Ctrl+Shift+W | Global window |
| F1 | This manual |

## 17. Backups and security

**Make backups.** Every change is written to the file immediately. Three ways that work together:

- tick **Preferences › Startup › Backup copy each time an account is opened**;
- use **File › Save a copy…** before a big change;
- back up your accounts folder regularly to another drive.

The risky utilities make a copy themselves before changing the account: currency conversion, purge, password removal. The copy goes to the backup folder or, if none is set, next to the account, as `Name_bkp_YYYY-MM-DD.rbk`.

**RealBank Mac password.** RealBank Mac's password does not encrypt your data: it only stopped RealBank Mac from opening the file. RealBank cannot check it. When you open a protected account, it gives three choices:

- **Read-only**: view the account without any possible change;
- **Open**: the account can be edited and the protection stays in place for RealBank;
- **Remove protection**: the protection is removed, after a backup copy.

**To really protect your accounts**, encrypt your home folder (an option in most distribution installers) or the accounts folder, for example with a Cryptomator vault, gocryptfs or Vaults (GNOME). Do not leave your `.rbk` files on an unencrypted USB stick or cloud storage.

**One program at a time.** Do not open the same account in RealBank and another program at the same time. If your accounts are in a synchronised folder (Nextcloud, Syncthing…), close them on one computer before opening them on another.

## 18. Differences from RealBank

**What is the same:**

- the `.rbk` file format: opened and written directly, compatible both ways;
- the account window and the three balances;
- categories, groups and budgets;
- payment modes, chequebooks and cards;
- predefined and scheduled transactions, with their tags;
- splits;
- internal transfers and mirror clearing;
- attachments and notes;
- multi-criteria search and saved searches;
- the category report and charts;
- automatic clearing;
- import, export and printing;
- the utilities and the global window.

**What is different:**

- **Password**: not checked (see [§ 17](#17-backups-and-security)). RealBank does not create new passwords.
- **Account groups (`.gbs`) and deposit slips (`.chq`)**: these RealBank Mac-specific files are not read. The "My accounts" list and saved searches are kept in RealBank's preferences.
- **Mac paths**: linked accounts and attachments are found by file name. Keep them next to the account or in the attachments folder.
- **Edit menu**: cut, copy and paste work as everywhere on Linux, with Ctrl+X, Ctrl+C and Ctrl+V in text fields.
- **Shortcuts**: the Mac's Cmd key becomes Ctrl.

## 19. Frequently asked questions

**The amounts differ from RealBank's.**
Check that you compare the same balance (Bank, Committed or Planned) and that no search is active: if the bottom bar says "Selection", click **Show all**. Then run **Utilities › Check the file…**.

**"The linked account cannot be found" for a transfer.**
The other account is not in the same folder as this one, nor in the parent folder. Put the two files together. The file names must stay as they were in RealBank.

**The attachment cannot be found.**
Copy the file next to the account, or set its folder in **Preferences › Other › Attachments folder**.

**The imported statement gives no transactions.**
For a CSV file, check the separator (often `;`), the encoding (often Windows ANSI for French banks) and the **Skip the first line** option. The date must be in the first column and the label in the second.

**How do I undo a mistake?**
There is no Undo command. Correct the transaction, or go back to the latest backup copy.

**Can I still open my accounts with RealBank?**
Yes. The files stay in RealBank format and the stored balances are kept up to date.

---

RealBank is free software, released under the GNU GPL version 3 or later.

- It follows how RealBank, by Pierre-Jean Goulier (Realworks), works.
- The documentation of the file format owes a lot to the MacBanque project.
- Technical details of the format are in [FORMAT.md](FORMAT.md).
