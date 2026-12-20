"""Global paths and constants."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("QE_ROOT", Path(__file__).resolve().parent.parent))
DATA_DIR = Path(os.environ.get("QE_DATA_DIR", ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"
BARS_DIR = DATA_DIR / "bars"
RESULTS_DIR = Path(os.environ.get("QE_RESULTS_DIR", ROOT / "results"))
DUCKDB_PATH = DATA_DIR / "quant_engine.duckdb"

# Fraction of each instrument's history reserved as untouched final test set.
HOLDOUT_FRACTION = 0.20

# Reproducibility
SEED = 20241220

# Monte Carlo default
N_MONTE_CARLO = 10_000

# Forecast horizons (minutes) for conditional-probability research
HORIZONS_MIN = (1, 5, 15, 30, 60, 120)

for _d in (DATA_DIR, RAW_DIR, BARS_DIR, RESULTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)
