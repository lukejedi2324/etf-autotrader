"""종목별 일봉을 data/raw/{코드}.parquet 로 캐시한다 (data/ 는 gitignore 대상)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from trader.config import DATA_DIR
from trader.data.prices import PriceData
from trader.data.sources import DataSource


class ParquetStore:
    def __init__(self, source: DataSource, root: Path | None = None):
        self.source = source
        self.root = (root or DATA_DIR) / "raw"

    def path(self, ticker: str) -> Path:
        return self.root / f"{ticker}.parquet"

    def get(self, ticker: str, start: str, end: str | None = None, refresh: bool = False):
        path = self.path(ticker)
        # 캐시가 있으면 그대로 쓴다. 최신 데이터로 갱신하려면 refresh=True.
        if path.exists() and not refresh:
            return pd.read_parquet(path).loc[start:end]
        df = self.source.fetch(ticker, start, None)
        self.root.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path)
        return df.loc[start:end]

    def load(
        self, tickers: list[str], start: str, end: str | None = None, refresh: bool = False
    ) -> PriceData:
        frames = {t: self.get(t, start, end, refresh) for t in tickers}
        return PriceData.from_ohlcv(frames)
