"""변동성 돌파 시뮬레이터 (장중 체결이 필요해서 일반 엔진과 따로 둔다).

매일:
1. 전날 보유분이 있으면 오늘 시가에 매도.
2. 목표가 = 오늘 시가 + k x (전일 고가 - 전일 저가).
3. 장중 고가가 목표가 이상이면 목표가에 매수 (시가가 이미 목표가 위면 시가에 매수).
4. 보유분은 다음 날 시가에 판다.
선택 필터: 전일 종가가 ma_filter 일 이동평균 위인 날만 진입.

주의: 일봉 고가로 돌파 여부를 판단하므로 실제로는 돌파 순간의 체결 지연·호가 공백이 더 있다.
슬리피지를 넉넉히 잡는다.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from trader.backtest.engine import BacktestResult, Costs, _trade
from trader.data.prices import PriceData


def run_vol_breakout(
    prices: PriceData,
    ticker: str,
    k: float = 0.5,
    ma_filter: int | None = None,
    initial_cash: float = 3_000_000,
    costs: Costs | None = None,
    start: int = 1,
    end: int | None = None,
    whole_shares: bool = True,
) -> BacktestResult:
    """prices 의 [start, end) 구간을 시뮬레이션한다. start-1 일의 고가·저가를 쓰므로 start>=1."""
    if prices.high is None or prices.low is None:
        raise ValueError("변동성 돌파에는 고가·저가 데이터가 필요합니다")
    costs = costs or Costs()
    start = max(start, 1)
    end = len(prices.dates) if end is None else end

    o = prices.open[ticker].to_numpy(float)
    h = prices.high[ticker].to_numpy(float)
    lo = prices.low[ticker].to_numpy(float)
    c = prices.close[ticker].to_numpy(float)
    ma = prices.close[ticker].rolling(ma_filter).mean().to_numpy() if ma_filter else None
    dates = prices.dates

    cash, shares = float(initial_cash), 0.0
    equity, held, trades = [], [], []
    for i in range(start, end):
        if shares > 0:  # 1) 전날 산 것 시가 매도
            px = o[i] * (1 - costs.slippage)
            fee = shares * px * costs.commission
            cash += shares * px - fee
            trades.append(_trade(dates[i], ticker, -shares, px, fee))
            shares = 0.0

        prev_ok = not np.isnan(h[i - 1]) and not np.isnan(o[i])
        if ma is not None:
            prev_ok = prev_ok and not np.isnan(ma[i - 1]) and c[i - 1] > ma[i - 1]
        if prev_ok:
            target = o[i] + k * (h[i - 1] - lo[i - 1])
            if h[i] >= target:  # 2) 돌파 시 매수
                px = max(target, o[i]) * (1 + costs.slippage)
                qty = cash / (px * (1 + costs.commission))
                qty = np.floor(qty) if whole_shares else qty
                if qty > 0:
                    fee = qty * px * costs.commission
                    cash -= qty * px + fee
                    shares = qty
                    trades.append(_trade(dates[i], ticker, qty, px, fee))
        hv = shares * c[i]
        held.append(hv)
        equity.append(cash + hv)

    idx = dates[start:end]
    eq = pd.Series(equity, index=idx, name="equity")
    w = pd.DataFrame({ticker: np.array(held)}, index=idx).div(eq, axis=0)
    tr = pd.DataFrame(trades, columns=["date", "ticker", "qty", "price", "fee", "value"])
    result = BacktestResult(equity=eq, weights=w, trades=tr, initial_cash=float(initial_cash))
    from trader.backtest.metrics import compute_metrics

    result.metrics = compute_metrics(result)
    return result
