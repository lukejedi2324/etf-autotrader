"""단기 추세 필터: 종가가 N일 이동평균 위면 ticker 보유, 아래면 off_ticker(또는 현금)."""

from __future__ import annotations

import pandas as pd

from trader.data.prices import PriceData
from trader.strategies.base import Strategy


class TrendFilter(Strategy):
    def __init__(self, ticker: str, window: int = 20, off_ticker: str | None = None):
        self.ticker, self.window, self.off = str(ticker), window, off_ticker

    def generate(self, prices: PriceData) -> pd.DataFrame:
        close = prices.close[self.ticker]
        ma = close.rolling(self.window).mean()
        valid = ma.notna()
        if self.off is not None:
            valid &= prices.close[self.off].notna()
        on = (close > ma)[valid]
        sig = self.empty_signals(prices)
        for d in on.index[on.ne(on.shift()).values]:
            sig.loc[d] = 0.0
            if on[d]:
                sig.loc[d, self.ticker] = 1.0
            elif self.off is not None:
                sig.loc[d, self.off] = 1.0
        return sig
