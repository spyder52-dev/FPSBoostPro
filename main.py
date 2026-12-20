"""
Entry point for FPS Boost Pro — Windows Gaming Optimizer.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure root package directory is on sys.path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui.app import FPSBoostProApp


def main() -> None:
    app = FPSBoostProApp()
    app.mainloop()


if __name__ == "__main__":
    main()
