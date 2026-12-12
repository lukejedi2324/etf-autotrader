"""듀얼 모멘텀 (상대 + 절대).

매 리밸런싱일에 risk 자산들의 lookback 수익률을 비교해 가장 높은 것을 고르고(상대 모멘텀),
그 수익률이 0 이하면 safe 자산으로 피한다(절대 모멘텀).
"""

from __future__ import annotations

import pandas as pd

from trader.data.prices import PriceData
from trader.strategies.base import Strategy, rebalance_dates


class DualMomentum(Strategy):
    def __init__(self, risk: list[str], safe: str, lookback: int = 252, rebalance: str = "monthly"):
        self.risk = [str(t) for t in risk]
        self.safe = str(safe)
        self.lookback = lookback
        self.rebalance = rebalance

    def generate(self, prices: PriceData) -> pd.DataFrame:
        close = prices.close[self.risk + [self.safe]]
        mom = close[self.risk] / close[self.risk].shift(self.lookback) - 1
        ready = mom.notna().all(axis=1) & close[self.safe].notna()
        sig = self.empty_signals(prices)
        for d in rebalance_dates(prices.dates[ready.values], self.rebalance):
            best = mom.loc[d].idxmax()
            sig.loc[d] = 0.0
            sig.loc[d, best if mom.loc[d, best] > 0 else self.safe] = 1.0
        return sig
