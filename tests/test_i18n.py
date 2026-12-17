"""Every French string given to _() (and the toolbar labels) has an English translation."""

import ast
import glob
import os
import unittest

from linbanque.en import EN

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "linbanque")


def source_strings():
    found = set()
    for path in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True):
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "_" and node.args \
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                found.add(node.args[0].value)
    from linbanque.ui.account_window import TOOLBAR
    for item in TOOLBAR:
        if item:
            found.update((item[0], item[3]))
    return found


class I18nTest(unittest.TestCase):
    def test_every_string_translated(self):
        missing = sorted(source_strings() - set(EN))
        self.assertEqual(missing, [], "missing English translations")

    def test_placeholders_kept(self):
        import re
        for fr, en in EN.items():
            self.assertEqual(sorted(re.findall(r"\{\w+\}", fr)), sorted(re.findall(r"\{\w+\}", en)), fr)


if __name__ == "__main__":
    unittest.main()
