"""Entry point: `python3 -m instrumentum` and `python3 instrumentum.pyz`."""

import sys

from instrumentum.cli import main

sys.exit(main(sys.argv[1:]))
