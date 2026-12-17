"""Headless smoke test of the GTK interface: opens a real account and every window and dialog.
Runs on a private Broadway display (gtk4-broadwayd); skipped when it is not installed."""

import os
import shutil
import subprocess
import tempfile
import time
import unittest

HERE = os.path.dirname(__file__)


@unittest.skipUnless(shutil.which("gtk4-broadwayd"), "gtk4-broadwayd not installed")
class UISmokeTest(unittest.TestCase):
    def test_all_windows(self):
        tmp = tempfile.mkdtemp()
        display = ":%d" % (40 + os.getpid() % 50)
        daemon = subprocess.Popen(["gtk4-broadwayd", display], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            time.sleep(0.5)
            env = dict(os.environ, GDK_BACKEND="broadway", BROADWAY_DISPLAY=display, XDG_CONFIG_HOME=tmp,
                       PYTHONPATH=os.path.dirname(HERE), LANGUAGE="fr")
            for name in ("Compte Exemple.rbk", "Virement/Compte A.rbk", "Virement/Compte B.rbk"):
                shutil.copy(os.path.join(HERE, "fixtures", name), tmp)
            for lang in ("fr", "en"):
                r = subprocess.run(["python3", os.path.join(HERE, "ui_driver.py"), tmp], env=dict(env, LANGUAGE=lang),
                                   capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("UI OK", r.stdout, r.stderr)
                self.assertNotIn("Traceback", r.stderr, r.stderr)
        finally:
            daemon.terminate()
            daemon.wait()
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
