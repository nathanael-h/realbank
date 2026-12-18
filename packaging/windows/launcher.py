"""Entry point of the Windows build (PyInstaller cannot start a package's __main__ with relative imports)."""
import sys

from realbank.ui.app import main

sys.exit(main())
