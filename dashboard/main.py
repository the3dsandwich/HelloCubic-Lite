from __future__ import annotations

import os

from dashboard.renderer.config import load_config
from dashboard.renderer.loop import run_loop

if __name__ == "__main__":
    config = load_config(dict(os.environ))
    run_loop(config)
