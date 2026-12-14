"""Module entry point for ``python -m mso6034a``."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
