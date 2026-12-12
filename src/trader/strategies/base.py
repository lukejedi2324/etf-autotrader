"""전략 인터페이스.

전략은 "목표 비중"만 정한다. 주문 방법은 모른다.
그래서 같은 전략 코드를 백테스트, 가상매매, 실매매에서 그대로 쓴다.

generate() 반환값 규칙:
- index: 신호 날짜(그날 종가까지의 정보만 사용). 체결은 엔진이 다음 거래일 시가에 한다.
- columns: 종목코드. 값은 비중(0~1). 합계가 1보다 작으면 나머지는 현금.
- 행 전체가 NaN 이면 "이날은 변경 없음".
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd

from trader.data.prices import PriceData


class Strategy(ABC):
    @abstractmethod
    def generate(self, prices: PriceData) -> pd.DataFrame: ...

    @staticmethod
    def empty_signals(prices: PriceData) -> pd.DataFrame:
        return pd.DataFrame(index=prices.dates, columns=prices.tickers, dtype=float)


def rebalance_dates(dates: pd.DatetimeIndex, freq: str | None) -> pd.DatetimeIndex:
    """각 기간의 마지막 거래일. freq: None(첫날만), daily, weekly, monthly, quarterly."""
    if freq is None:
        return dates[:1]
    if freq == "daily":
        return dates
    rule = {"weekly": "W", "monthly": "M", "quarterly": "Q"}[freq]
    s = pd.Series(dates, index=dates)
    last = s.groupby(dates.to_period(rule)).max()
    return pd.DatetimeIndex(last.values)
