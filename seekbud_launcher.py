"""Entry script for PyInstaller (``build_exe.bat``). Normal use: ``python -m seekbud``."""

import sys

from seekbud.app import main

if __name__ == "__main__":
    sys.exit(main())
