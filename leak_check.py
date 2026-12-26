"""Start the Secret Leak Checker: python leak_check.py --help"""

import sys

from leakcheck.cli import main

if __name__ == "__main__":
    sys.exit(main(script=__file__))
