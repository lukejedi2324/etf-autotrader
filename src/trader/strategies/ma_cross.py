"""이동평균 추세추종: 단기 이평 > 장기 이평이면 보유, 아니면 off_ticker(또는 현금)."""

from __future__ import annotations

import pandas as pd

from trader.data.prices import PriceData
from trader.strategies.base import Strategy


class MACross(Strategy):
    def __init__(
        self, ticker: str, short: int = 20, long: int = 120, off_ticker: str | None = None
    ):
        if short >= long:
            raise ValueError("short 는 long 보다 작아야 합니다")
        self.ticker, self.short, self.long, self.off = str(ticker), short, long, off_ticker

    def generate(self, prices: PriceData) -> pd.DataFrame:
        close = prices.close[self.ticker]
        fast = close.rolling(self.short).mean()
        slow = close.rolling(self.long).mean()
        valid = slow.notna()
        if self.off is not None:
            valid &= prices.close[self.off].notna()
        on = (fast > slow)[valid]

        sig = self.empty_signals(prices)
        # 상태가 바뀐 날(과 첫날)에만 신호를 낸다
        changed = on.ne(on.shift())
        for d in on.index[changed.values]:
            sig.loc[d] = 0.0
            if on[d]:
                sig.loc[d, self.ticker] = 1.0
            elif self.off is not None:
                sig.loc[d, self.off] = 1.0
        return sig
