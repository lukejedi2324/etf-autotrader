"""가격 데이터 소스.

- FdrSource: FinanceDataReader 로 국내 ETF 일봉을 받는다 (네트워크 필요).
  주의: 분배금이 반영되지 않은 가격이라 채권형 등 분배금이 큰 ETF는 수익률이 낮게 나온다.
- SyntheticSource: 테스트·오프라인 실습용 가짜 가격(기하 브라운 운동).
"""

from __future__ import annotations

from typing import Protocol

import numpy as np
import pandas as pd


class DataSource(Protocol):
    def fetch(self, ticker: str, start: str, end: str | None = None) -> pd.DataFrame:
        """index=날짜, 컬럼에 Open/High/Low/Close/Volume 을 포함한 일봉."""
        ...


class FdrSource:
    def fetch(self, ticker: str, start: str, end: str | None = None) -> pd.DataFrame:
        try:
            import FinanceDataReader as fdr
        except ImportError as e:  # pragma: no cover - 선택 의존성
            raise ImportError("FinanceDataReader 가 필요합니다: uv sync --extra data") from e
        df = fdr.DataReader(ticker, start, end)
        if df.empty:
            raise ValueError(f"{ticker}: 데이터가 없습니다 (코드 확인 필요)")
        df.index = pd.to_datetime(df.index)
        df.index.name = "Date"
        return df[["Open", "High", "Low", "Close", "Volume"]].astype(float)


class SyntheticSource:
    """재현 가능한 가짜 일봉. 종목코드마다 다른 시드를 쓴다."""

    def __init__(self, seed: int = 0, annual_drift: float = 0.06, annual_vol: float = 0.18):
        self.seed = seed
        self.mu = annual_drift
        self.sigma = annual_vol

    def fetch(self, ticker: str, start: str, end: str | None = None) -> pd.DataFrame:
        dates = pd.bdate_range(start, end or pd.Timestamp.today().normalize())
        ticker_seed = int.from_bytes(ticker.encode(), "little") % 10_000
        rng = np.random.default_rng(self.seed + ticker_seed)
        dt = 1 / 252
        drift = (self.mu - 0.5 * self.sigma**2) * dt
        rets = rng.normal(drift, self.sigma * np.sqrt(dt), len(dates))
        close = 10_000 * np.exp(np.cumsum(rets))
        gap = rng.normal(0, self.sigma * np.sqrt(dt) * 0.3, len(dates))
        open_ = np.r_[close[0], close[:-1]] * np.exp(gap)
        df = pd.DataFrame(
            {
                "Open": open_,
                "High": np.maximum(open_, close) * 1.002,
                "Low": np.minimum(open_, close) * 0.998,
                "Close": close,
                "Volume": 100_000.0,
            },
            index=pd.DatetimeIndex(dates, name="Date"),
        )
        return df
