"""Entry point for running CodeGraph as a module.

Usage: python -m codegraph [command] [options]
"""

import sys

from codegraph.cli import main

if __name__ == "__main__":
    sys.exit(main())
