"""비중 기반 일봉 백테스터.

체결 규칙 (미래 데이터 참조 방지):
- t일 신호(그날 종가까지의 정보) -> t+1일 시가에 체결.
- 매도 먼저, 매수 나중. 매수 금액이 현금보다 크면 매수 수량을 비례로 줄인다.
- 슬리피지: 매수는 시가보다 비싸게, 매도는 싸게 체결된 것으로 본다.
- 수수료: 체결 금액 x commission (매수·매도 모두).
- 가격이 없는 종목(상장 전·거래정지)은 거래하지 않는다. 그 몫은 현금으로 남는다.
- 시작일 이전 날짜의 신호가 있으면 그중 마지막 신호를 첫날 시가에 체결한다
  (지표 계산용 워밍업 기간을 잘라내고 돌릴 때 필요).
- 세금은 반영하지 않는다 (국내 주식형 ETF 매매차익 비과세, 그 외 ETF는 실제와 차이가 날 수 있음).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from trader.data.prices import PriceData


@dataclass(frozen=True)
class Costs:
    commission: float = 0.0001
    slippage: float = 0.0005


@dataclass
class BacktestResult:
    equity: pd.Series  # 날짜별 종가 기준 평가금액
    weights: pd.DataFrame  # 날짜별 종가 기준 보유 비중
    trades: pd.DataFrame  # 체결 내역
    initial_cash: float
    metrics: dict[str, float] = field(default_factory=dict)


def run_backtest(
    prices: PriceData,
    signals: pd.DataFrame,
    initial_cash: float = 10_000_000,
    costs: Costs | None = None,
    whole_shares: bool = True,
) -> BacktestResult:
    costs = costs or Costs()
    dates, tickers = prices.dates, prices.tickers
    n_days, n = len(dates), len(tickers)

    sig_all = signals.reindex(columns=tickers).astype(float)
    sig = sig_all.reindex(index=dates)
    opens = prices.open.to_numpy(dtype=float)
    closes_ff = prices.close.ffill().to_numpy(dtype=float)  # 평가용: 마지막 종가 유지

    shares = np.zeros(n)
    cash = float(initial_cash)
    pending: np.ndarray | None = None
    before = sig_all[sig_all.index < dates[0]].dropna(how="all")
    if len(before):
        pending = before.iloc[-1].fillna(0.0).clip(lower=0.0).to_numpy()
    equity = np.empty(n_days)
    held_value = np.empty((n_days, n))
    trades: list[dict] = []

    for i in range(n_days):
        if pending is not None:
            px = opens[i]
            tradeable = ~np.isnan(px)
            prev_close = closes_ff[i - 1] if i > 0 else np.full(n, np.nan)
            mark = np.where(tradeable, px, prev_close)
            mark = np.nan_to_num(mark)
            value = cash + float(shares @ mark)

            buy_px = px * (1 + costs.slippage)
            sell_px = px * (1 - costs.slippage)
            target = shares.copy()
            raw = np.divide(pending * value, buy_px, out=np.zeros(n), where=tradeable)
            target[tradeable] = np.floor(raw[tradeable]) if whole_shares else raw[tradeable]
            delta = target - shares

            # 1) 매도
            for j in np.where(delta < -1e-12)[0]:
                qty = -delta[j]
                gross = qty * sell_px[j]
                fee = gross * costs.commission
                cash += gross - fee
                shares[j] -= qty
                trades.append(_trade(dates[i], tickers[j], -qty, sell_px[j], fee))

            # 2) 매수 (현금 부족 시 비례 축소)
            buys = np.where(delta > 1e-12)[0]
            unit_cost = buy_px * (1 + costs.commission)
            need = float(sum(delta[j] * unit_cost[j] for j in buys))
            scale = min(1.0, cash / need) if need > 0 else 1.0
            for j in buys:
                qty = delta[j] * scale
                qty = np.floor(qty) if whole_shares else qty
                if qty <= 0:
                    continue
                gross = qty * buy_px[j]
                fee = gross * costs.commission
                cash -= gross + fee
                shares[j] += qty
                trades.append(_trade(dates[i], tickers[j], qty, buy_px[j], fee))
            pending = None

        hv = shares * np.nan_to_num(closes_ff[i])
        held_value[i] = hv
        equity[i] = cash + hv.sum()

        row = sig.iloc[i]
        if row.notna().any():
            pending = row.fillna(0.0).clip(lower=0.0).to_numpy()
            if pending.sum() > 1 + 1e-9:
                pending = pending / pending.sum()

    eq = pd.Series(equity, index=dates, name="equity")
    w = pd.DataFrame(held_value, index=dates, columns=tickers).div(eq, axis=0)
    tr = pd.DataFrame(trades, columns=["date", "ticker", "qty", "price", "fee", "value"])
    result = BacktestResult(equity=eq, weights=w, trades=tr, initial_cash=float(initial_cash))

    from trader.backtest.metrics import compute_metrics

    result.metrics = compute_metrics(result)
    return result


def _trade(date, ticker, qty, price, fee) -> dict:
    return {
        "date": date,
        "ticker": ticker,
        "qty": float(qty),
        "price": float(price),
        "fee": float(fee),
        "value": float(abs(qty) * price),
    }
