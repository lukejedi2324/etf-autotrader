"""RSI 단기 평균회귀.

장기 추세가 위(종가 > trend 일 이동평균)일 때 RSI(period)가 entry 아래로 떨어지면 매수,
RSI가 exit 위로 올라오거나 max_hold 거래일이 지나면 매도한다. 쉬는 동안은 off_ticker(또는 현금).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from trader.data.prices import PriceData
from trader.strategies.base import Strategy


def rsi(close: pd.Series, period: int) -> pd.Series:
    """Wilder 방식 RSI."""
    diff = close.diff()
    up = diff.clip(lower=0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    down = (-diff.clip(upper=0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = up / down.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).where(down > 0, 100.0).where(up.notna())


class RSIRevert(Strategy):
    def __init__(
        self,
        ticker: str,
        period: int = 3,
        entry: float = 15,
        exit: float = 60,
        trend: int = 200,
        max_hold: int = 10,
        off_ticker: str | None = None,
    ):
        self.ticker, self.period, self.entry, self.exit = str(ticker), period, entry, exit
        self.trend, self.max_hold, self.off = trend, max_hold, off_ticker

    def generate(self, prices: PriceData) -> pd.DataFrame:
        close = prices.close[self.ticker]
        r = rsi(close, self.period)
        uptrend = close > close.rolling(self.trend).mean()
        valid = r.notna() & close.rolling(self.trend).mean().notna()
        if self.off is not None:
            valid &= prices.close[self.off].notna()

        sig = self.empty_signals(prices)
        holding, held_days, started = False, 0, False
        for d in prices.dates[valid.values]:
            if not started:  # 첫날: 쉬는 상태로 시작
                self._set(sig, d, on=False)
                started = True
            if holding:
                held_days += 1
                if r[d] > self.exit or held_days >= self.max_hold:
                    holding = False
                    self._set(sig, d, on=False)
            elif uptrend[d] and r[d] < self.entry:
                holding, held_days = True, 0
                self._set(sig, d, on=True)
        return sig

    def _set(self, sig: pd.DataFrame, d, on: bool) -> None:
        sig.loc[d] = 0.0
        if on:
            sig.loc[d, self.ticker] = 1.0
        elif self.off is not None:
            sig.loc[d, self.off] = 1.0
