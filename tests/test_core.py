"""Core tests on real RealBank files (tests/fixtures, written by RealBank 1.8.3).
Expected values are the ones RealBank itself displays for "Compte Exemple.rbk"."""

import datetime as dt
import os
import shutil
import sqlite3
import tempfile
import unittest

from linbanque import hfs, logic, statements
from linbanque.account import Account
from linbanque.i18n import set_language
from linbanque.rbk import (RBKFile, Operation, SubOperation, Owner, Bank, Balances, Scheduled, Post, PostGroup,
                           POINTED, ENGAGED, PLANNED, DEBIT, CREDIT, MONTH, QUARTER)

HERE = os.path.dirname(__file__)
FIX = os.path.join(HERE, "fixtures")


class Base(unittest.TestCase):
    def setUp(self):
        set_language("fr")
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def copy(self, *names):
        paths = []
        for n in names:
            dst = os.path.join(self.tmp, os.path.basename(n))
            shutil.copy(os.path.join(FIX, n), dst)
            paths.append(dst)
        return paths if len(paths) > 1 else paths[0]


class ReadTests(Base):
    def test_sample_account_balances_match_realbank(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        b = acc.balances
        self.assertEqual((b.bank, b.engaged, b.planned), (5950.37, 5227.57, 5227.57))
        self.assertEqual(len(acc.operations), 30)
        last = logic.chronological(acc.operations)[-1]
        self.assertEqual(acc.running()[last.id], 5227.57)
        self.assertEqual(acc.file.owner_table, "TableOwner8")
        self.assertEqual(acc.file.load_owner().name, "DUPONT")
        self.assertEqual(acc.file.load_bank().bic, "FRTYO458POIL")
        self.assertEqual(len(acc.posts), 18)
        self.assertEqual(acc.groups[0].posts, ["Alimentation", "Entretien", "Habillement", "Maison"])
        self.assertEqual(acc.scheduled[0].unit, MONTH)

    def test_splits_add_up(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        for op in acc.operations:
            if op.has_splits:
                self.assertAlmostEqual(sum(s.amount for s in acc.splits_of(op.id)), op.amount, places=2)

    def test_null_columns_and_time_in_dates(self):
        # RealBank 1.8.3 wrote this transfer with a time and NULL reference/note.
        a, b = self.copy("Virement/Compte A.rbk", "Virement/Compte B.rbk")
        acc = Account(b)
        t = [o for o in acc.operations if o.is_transfer][0]
        self.assertEqual(t.date, dt.date(2026, 9, 30))
        self.assertEqual((t.reference, t.note), ("", ""))
        self.assertEqual(hfs.file_name(t.link_path), "Compte A.rbk")

    def test_not_an_account(self):
        bad = os.path.join(self.tmp, "x.rbk")
        sqlite3.connect(bad).execute("CREATE TABLE t (a)").connection.close()
        from linbanque.rbk import RBKError
        with self.assertRaises(RBKError):
            RBKFile(bad)


class WriteTests(Base):
    def test_create_new_account_v2_layout(self):
        p = os.path.join(self.tmp, "Nouveau.rbk")
        f = RBKFile.create(p, Owner(name="MARTIN"), Bank(name="BANQUE"), 1000)
        f.close()
        f = RBKFile(p)
        self.assertEqual(f.owner_table, "TableOwner10")
        self.assertTrue(f.input_has_link)
        self.assertEqual(f.load_owner().name, "MARTIN")
        self.assertEqual([m.name for m in f.load_modes()][:3], ["Chèque", "Carte", "Prélèvement"])
        self.assertEqual(f.db.execute("PRAGMA page_size").fetchone()[0], 1024)
        acc = Account(p)
        acc.add(Operation(date=dt.date(2024, 1, 2), label="Courses", post="Alimentation", kind=DEBIT, amount=42.5,
                          status=ENGAGED))
        acc.add(Operation(date=dt.date(2024, 1, 3), label="Salaire", kind=CREDIT, amount=-2000, status=POINTED))
        self.assertEqual(acc.balances, Balances(3000.0, 2957.5, 2957.5))
        # amounts are signed by kind, and the cache row 2 is maintained for RealBank
        rows = f.db.execute("SELECT amount FROM TableAccount ORDER BY rowid").fetchall()
        self.assertEqual(rows, [(-42.5,), (2000.0,)])
        self.assertEqual(f.load_balances()[1], Balances(3000.0, 2957.5, 2957.5))

    def test_old_format_files_keep_their_schema(self):
        p = self.copy("Compte Exemple.rbk")
        acc = Account(p)
        acc.save_config(predefined=acc.predefined)
        acc.file.save_owner(acc.file.load_owner())
        tables = {r[0] for r in acc.file.db.execute("SELECT name FROM sqlite_master")}
        self.assertIn("TableOwner8", tables)
        self.assertNotIn("TableOwner10", tables)
        self.assertNotIn("linkfile", acc.file.columns("TableInput"))

    def test_edit_split_and_delete(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        op_id, _w = acc.add(Operation(date=dt.date(2008, 6, 1), label="Hyper", post="Alimentation", amount=100),
                            [SubOperation(label="Outils", post="Maison", amount=-30)])
        subs = acc.splits_of(op_id)
        self.assertEqual([(s.label, s.amount) for s in subs], [("Par défaut", -70.0), ("Outils", -30.0)])
        op = acc.op(op_id)
        op.amount = 150
        acc.update(op, subs)
        self.assertEqual(acc.splits_of(op_id)[0].amount, -120.0)
        acc.delete([op_id])
        self.assertIsNone(acc.op(op_id))
        self.assertEqual(acc.splits_of(op_id), [])
        self.assertEqual(acc.balances.bank, 5950.37)

    def test_duplicate(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        src = acc.operations[0]
        new = acc.op(acc.duplicate(src.id, today=dt.date(2025, 1, 1)))
        self.assertEqual((new.label, new.date, new.amount), (src.label + " Copie", dt.date(2025, 1, 1), src.amount))


class TransferTests(Base):
    def test_transfer_mirror_lifecycle(self):
        a_path, b_path = self.copy("Virement/Compte A.rbk", "Virement/Compte B.rbk")
        a = Account(a_path)
        before_b = Account(b_path).balances
        op_id, warning = a.add(Operation(date=dt.date(2024, 5, 1), label="Épargne", post="Epargne", mode="Virement",
                                         kind=DEBIT, amount=100, status=ENGAGED), transfer_to=b_path)
        self.assertIsNone(warning)
        b = Account(b_path)
        mirror = [o for o in b.operations if o.label == "Épargne"][0]
        self.assertEqual((mirror.kind, mirror.amount, mirror.link_id), (CREDIT, 100.0, 1))
        self.assertEqual(hfs.file_name(mirror.link_path), "Compte A.rbk")
        self.assertEqual(b.balances.engaged, round(before_b.engaged + 100, 2))
        # editing the amount updates the mirror
        op = a.op(op_id)
        op.amount = 250
        self.assertIsNone(a.update(op))
        b.reload()
        self.assertEqual([o.amount for o in b.operations if o.label == "Épargne"], [250.0])
        # deleting removes both
        self.assertEqual(a.delete([op_id]), [])
        b.reload()
        self.assertEqual([o for o in b.operations if o.label == "Épargne"], [])

    def test_realbank_written_transfer_is_found_by_name(self):
        # Files moved from the Mac: the HFS path no longer exists, the name next to the file is used.
        a_path, b_path = self.copy("Virement/Compte A.rbk", "Virement/Compte B.rbk")
        a = Account(a_path)
        t = [o for o in a.operations if o.is_transfer][0]
        t.label = "Virement modifié"
        self.assertIsNone(a.update(t))
        b = Account(b_path)
        self.assertIn("Virement modifié", [o.label for o in b.operations])


class LogicTests(Base):
    def test_tags(self):
        d = dt.date(2008, 11, 5)
        self.assertEqual(logic.expand("Loyer (<M> <a>)", d), "Loyer (Novembre 08)")
        self.assertEqual(logic.expand("<M-1> <A+1> <m+2> <t> <j> <?>", d, "x"), "Octobre 2009 01 T4 05 x")
        self.assertEqual(logic.expand("<T>", dt.date(2008, 2, 1)), "1er trimestre")
        self.assertEqual(logic.expand("a <z> b", d), "a <z> b")
        set_language("en")
        self.assertEqual(logic.expand("<M>", d), "November")

    def test_scheduled_catch_up_and_end(self):
        s = Scheduled(label="Loyer (<M>)", amount=600, kind=DEBIT, start=dt.date(2024, 1, 5), end=dt.date(2024, 4, 5),
                      unit=MONTH, next_date=dt.date(2024, 1, 5), active=True)
        created, updated = logic.due_operations([s], today=dt.date(2024, 3, 10))
        self.assertEqual([o.label for _s, o in created], ["Loyer (Janvier)", "Loyer (Février)", "Loyer (Mars)"])
        self.assertEqual(updated[0].next_date, dt.date(2024, 4, 5))
        created, updated = logic.due_operations(updated, today=dt.date(2024, 12, 1))
        self.assertEqual(len(created), 1)
        self.assertFalse(updated[0].active)
        q = Scheduled(amount=10, start=dt.date(2024, 1, 31), end=dt.date(2025, 1, 1), unit=QUARTER,
                      next_date=dt.date(2024, 1, 31), active=True, days_before=5)
        created, updated = logic.due_operations([q], today=dt.date(2024, 4, 25))
        self.assertEqual([o.date for _s, o in created], [dt.date(2024, 1, 31), dt.date(2024, 4, 30)])

    def test_scheduled_written_back(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        s = acc.scheduled[0]
        s.active, s.next_date = True, dt.date(2008, 6, 5)
        acc.save_scheduled([s])
        created, updated = acc.due_scheduled(today=dt.date(2008, 8, 6))
        acc.apply_scheduled(created, updated)
        self.assertEqual(acc.scheduled[0].next_date, dt.date(2008, 9, 5))
        self.assertIn("Loyer (Août)", [o.label for o in acc.operations])

    def test_search(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        c = logic.Criteria(mode="Carte", status=ENGAGED)
        found = logic.search(acc.operations, acc.splits, c)
        self.assertTrue(found)
        self.assertTrue(all(acc.op(i).mode == "Carte" and acc.op(i).status == ENGAGED for i in found))
        c = logic.Criteria(label="courses", label_match="[…")
        self.assertTrue(all(acc.op(i).label.lower().startswith("courses") for i in logic.search(acc.operations, acc.splits, c)))
        c2 = logic.Criteria.from_dict(logic.Criteria(date=(dt.date(2008, 1, 1), dt.date(2008, 2, 1))).to_dict())
        self.assertEqual(c2.date, (dt.date(2008, 1, 1), dt.date(2008, 2, 1)))

    def test_post_balance_groups(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        pb = logic.post_balance(acc.operations, acc.splits, acc.posts, acc.groups, ["Alimentation", "Maison", "Loisirs"],
                                dt.date(2008, 1, 1), dt.date(2008, 6, 30))
        self.assertEqual([l.name for l in pb.lines], ["Domestique", "Loisirs"])
        dom = pb.lines[0]
        self.assertEqual([m.name for m in dom.members], ["Alimentation", "Maison"])
        self.assertEqual(dom.budget, round(sum(m.budget for m in dom.members), 2))
        self.assertAlmostEqual(dom.total, sum(m.total for m in dom.members), places=2)

    def test_duplicates_rib_iban(self):
        ops = [Operation(id=1, date=dt.date(2024, 1, 1), label="A", amount=-1),
               Operation(id=2, date=dt.date(2024, 1, 1), label="A", amount=-1)]
        self.assertEqual(logic.duplicates(ops), [2])
        self.assertEqual(logic.rib_key("30002", "00550", "0000157841Z"), "25")
        self.assertTrue(logic.iban_valid("FR76 3000 6000 0112 3456 7890 189"))
        self.assertEqual(logic.iban_check_digits("FR", "30006000011234567890189"), "76")
        self.assertEqual(logic.card_period(20, dt.date(2024, 9, 15)), (dt.date(2024, 8, 21), dt.date(2024, 9, 20)))
        self.assertEqual(logic.card_period(20, dt.date(2024, 9, 25)), (dt.date(2024, 9, 21), dt.date(2024, 10, 20)))


class UtilityTests(Base):
    def test_rename_purge_convert(self):
        p = self.copy("Compte Exemple.rbk")
        acc = Account(p)
        acc.rename_post("Alimentation", "Nourriture")
        self.assertNotIn("Alimentation", acc.post_names())
        self.assertIn("Nourriture", acc.groups[0].posts)
        self.assertNotIn("Alimentation", [s.post for s in acc.splits])
        before = acc.balances
        arch = os.path.join(self.tmp, "archive.rbk")
        n = acc.purge(dt.date(2008, 3, 31), arch)
        self.assertGreater(n, 0)
        self.assertEqual(acc.balances, before)
        self.assertEqual(len(Account(arch).operations), n)
        acc.convert_currency(2)
        self.assertEqual(acc.balances.bank, round(before.bank * 2, 2))

    def test_correct_pointed_balance(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        acc.correct_pointed_balance(6000)
        self.assertEqual(acc.balances.bank, 6000)
        self.assertEqual(acc.operations[-1].mode, "Fictif")

    def test_readonly(self):
        from linbanque.rbk import RBKError
        acc = Account(self.copy("Compte Exemple.rbk"), readonly=True)
        with self.assertRaises(RBKError):
            acc.add(Operation(label="x", amount=1))


class StatementTests(Base):
    def test_ofx_qif_csv_and_matching(self):
        ofx = b"""OFXHEADER:100\n<OFX><BANKACCTFROM><BANKID>30002<BRANCHID>00550<ACCTID>000015784<STMTTRN>
<TRNTYPE>DEBIT<DTPOSTED>20080410<TRNAMT>-110.02<FITID>1<NAME>MAIF &amp; co</STMTTRN></OFX>"""
        lines = statements.parse(ofx, "ofx")
        self.assertEqual((lines[0].date, lines[0].amount, lines[0].label), (dt.date(2008, 4, 10), -110.02, "MAIF & co"))
        self.assertEqual(statements.ofx_account(ofx.decode()), ("30002", "00550", "000015784"))
        qif = "!Type:Bank\nD10/04/08\nT-110,02\nPMAIF\n^\n".encode()
        self.assertEqual(statements.parse(qif, "qif")[0].amount, -110.02)
        csv = "date;libellé;débit;crédit\n10/04/2008;MAIF;110,02;\n11/04/2008;Paye;;1 200,50\n".encode("cp1252")
        lines = statements.parse(csv, "csv", skip_first=True)
        self.assertEqual([l.amount for l in lines], [-110.02, 1200.5])
        ops = [Operation(id=1, date=dt.date(2008, 4, 12), amount=-110.02, status=ENGAGED),
               Operation(id=2, date=dt.date(2008, 4, 10), amount=-110.02, status=POINTED)]
        self.assertEqual(statements.match(lines, ops), {0: 1})

    def test_export(self):
        acc = Account(self.copy("Compte Exemple.rbk"))
        out = statements.export_csv(acc.operations)
        self.assertTrue(out.startswith('"Date";"Libellé"'))
        self.assertIn('"13/02/2008";"Courses supermarché";"Alimentation";"Carte";"";-56,98;"Pointé"', out)


if __name__ == "__main__":
    unittest.main()
