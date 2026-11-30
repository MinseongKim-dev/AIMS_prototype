"""Put the team repository (phi35cfg and common) on sys.path. AIMS_BASEMENT points at its root."""
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get('AIMS_BASEMENT') or Path(__file__).resolve().parents[2] / 'aims_basement')
if not (ROOT / 'phi35' / 'phi35cfg').is_dir():
    raise ImportError(f'phi35cfg not found under {ROOT}: set AIMS_BASEMENT to the aims_basement repository root')
for _p in (str(ROOT / 'phi35'), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
