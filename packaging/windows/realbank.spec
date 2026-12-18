# PyInstaller spec of the Windows build, run in MSYS2 UCRT64: pyinstaller packaging/windows/realbank.spec
# The app finds docs/ and data/icons/ next to its package, as in the source tree.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))

a = Analysis(
    [os.path.join(SPECPATH, "launcher.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "docs"), "docs"), (os.path.join(ROOT, "data", "icons"), os.path.join("data", "icons"))],
    hooksconfig={"gi": {"module-versions": {"Gtk": "4.0", "Gdk": "4.0"},
                        "icons": ["Adwaita", "hicolor"], "themes": ["Adwaita"], "languages": ["fr", "en"]}},
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="RealBank", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="RealBank")
