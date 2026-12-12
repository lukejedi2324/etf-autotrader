"""여러 ETF의 시가·종가를 날짜 × 종목 표로 묶은 컨테이너."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class PriceData:
    """open/high/low/close: index=날짜, columns=종목코드. 상장 전 등 값이 없으면 NaN.

    high/low 는 장중 전략(변동성 돌파 등)에만 필요해서 선택 항목이다.
    """

    open: pd.DataFrame
    close: pd.DataFrame
    high: pd.DataFrame | None = None
    low: pd.DataFrame | None = None

    def __post_init__(self) -> None:
        if not self.open.index.equals(self.close.index):
            raise ValueError("open/close 날짜 인덱스가 다릅니다")
        if list(self.open.columns) != list(self.close.columns):
            raise ValueError("open/close 종목 컬럼이 다릅니다")

    @property
    def tickers(self) -> list[str]:
        return list(self.close.columns)

    @property
    def dates(self) -> pd.DatetimeIndex:
        return pd.DatetimeIndex(self.close.index)

    @classmethod
    def from_ohlcv(cls, frames: dict[str, pd.DataFrame]) -> PriceData:
        """종목별 OHLCV(DataFrame, 컬럼 Open/Close)를 하나로 합친다."""
        if not frames:
            raise ValueError("가격 데이터가 비어 있습니다")
        opens = pd.DataFrame({t: df["Open"] for t, df in frames.items()}).sort_index()
        closes = pd.DataFrame({t: df["Close"] for t, df in frames.items()}).sort_index()
        # 시가가 0/결측인 날(거래정지 등)은 종가로 대체
        opens = opens.where(opens > 0, closes)
        highs = lows = None
        if all({"High", "Low"} <= set(df.columns) for df in frames.values()):
            highs = pd.DataFrame({t: df["High"] for t, df in frames.items()}).sort_index()
            lows = pd.DataFrame({t: df["Low"] for t, df in frames.items()}).sort_index()
            highs = highs.where(highs > 0, closes)
            lows = lows.where(lows > 0, closes)
        return cls(open=opens, close=closes, high=highs, low=lows)

    def slice(self, start: str | None = None, end: str | None = None) -> PriceData:
        def cut(df: pd.DataFrame | None) -> pd.DataFrame | None:
            return None if df is None else df.loc[start:end]

        return PriceData(
            open=cut(self.open), close=cut(self.close), high=cut(self.high), low=cut(self.low)
        )

    def iloc(self, rows: slice) -> PriceData:
        def cut(df: pd.DataFrame | None) -> pd.DataFrame | None:
            return None if df is None else df.iloc[rows]

        return PriceData(
            open=cut(self.open), close=cut(self.close), high=cut(self.high), low=cut(self.low)
        )
