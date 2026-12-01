import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "clean"

# jurisdiction code -> file prefix
FILE_PREFIX = {"federal": "federal", "ON": "ontario", "QC": "quebec"}

@lru_cache(maxsize=24)
def load_tax_data(jurisdiction: str, year: int) -> dict:
    """Load read-only tax configuration once per jurisdiction and year."""
    prefix = FILE_PREFIX.get(jurisdiction)
    if prefix is None:
        raise ValueError(f"No data for jurisdiction '{jurisdiction}'")
    path = DATA_DIR / f"{prefix}_{year}.json"
    if not path.exists():
        raise FileNotFoundError(f"No data file for {jurisdiction} {year}: {path.name}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)
