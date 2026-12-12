"""고정 비중 보유. rebalance 를 주면 정해진 주기마다 원래 비중으로 되돌린다."""

from __future__ import annotations

import pandas as pd

from trader.data.prices import PriceData
from trader.strategies.base import Strategy, rebalance_dates


class BuyAndHold(Strategy):
    def __init__(self, weights: dict[str, float], rebalance: str | None = None):
        if sum(weights.values()) > 1 + 1e-9:
            raise ValueError("비중 합계가 1을 넘습니다")
        self.weights = {str(k): float(v) for k, v in weights.items()}
        self.rebalance = rebalance

    def generate(self, prices: PriceData) -> pd.DataFrame:
        sig = self.empty_signals(prices)
        # 모든 대상 종목에 가격이 생긴 첫날부터 시작
        ready = prices.close[list(self.weights)].notna().all(axis=1)
        dates = prices.dates[ready.values]
        for d in rebalance_dates(dates, self.rebalance):
            sig.loc[d] = 0.0
            for t, w in self.weights.items():
                sig.loc[d, t] = w
        return sig
