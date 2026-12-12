"""단기 모멘텀 로테이션.

리밸런싱일(기본 매주 마지막 거래일)마다 후보 중 최근 lookback 수익률 상위 top 개를
같은 비중으로 보유한다. 수익률이 0 이하인 후보는 제외하고, 그 몫은 safe(또는 현금)로 간다.
"""

from __future__ import annotations

import pandas as pd

from trader.data.prices import PriceData
from trader.strategies.base import Strategy, rebalance_dates


class MomentumRotation(Strategy):
    def __init__(
        self,
        candidates: list[str],
        safe: str | None = None,
        lookback: int = 20,
        top: int = 1,
        rebalance: str = "weekly",
    ):
        self.candidates = [str(t) for t in candidates]
        self.safe = str(safe) if safe else None
        self.lookback, self.top, self.rebalance = lookback, top, rebalance

    def generate(self, prices: PriceData) -> pd.DataFrame:
        close = prices.close[self.candidates]
        mom = close / close.shift(self.lookback) - 1
        ready = mom.notna().all(axis=1)
        if self.safe:
            ready &= prices.close[self.safe].notna()
        sig = self.empty_signals(prices)
        for d in rebalance_dates(prices.dates[ready.values], self.rebalance):
            picks = mom.loc[d].nlargest(self.top)
            picks = picks[picks > 0]
            sig.loc[d] = 0.0
            for t in picks.index:
                sig.loc[d, t] = 1.0 / self.top
            if self.safe and len(picks) < self.top:
                sig.loc[d, self.safe] = (self.top - len(picks)) / self.top
        return sig
