from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .hours import DATA_DIR


@dataclass(frozen=True)
class Stock:
    symbol: str
    name: str
    industry: str

    @property
    def yahoo_symbol(self) -> str:
        return f"{self.symbol}.NS"


def load_universe(name: str = "nifty50", path: Path | None = None) -> list[Stock]:
    if path is None and name not in {"nifty50", "nifty200", "nse_eq"}:
        raise ValueError(f"Unknown universe: {name}")
    csv_path = path or DATA_DIR / f"{name}.csv"
    stocks: list[Stock] = []
    with csv_path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            symbol = (row.get("Symbol") or "").strip()
            if not symbol:
                continue
            stocks.append(
                Stock(
                    symbol=symbol,
                    name=(row.get("Company Name") or symbol).strip(),
                    industry=(row.get("Industry") or "").strip(),
                )
            )
    if not stocks:
        raise ValueError(f"Universe file is empty: {csv_path}")
    return stocks
