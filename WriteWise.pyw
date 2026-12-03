"""Start WriteWise without a console window: double-click, or run `pythonw WriteWise.pyw`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from writewise.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
