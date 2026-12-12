"""목표 비중 -> 주문 목록 (1주 단위, 매도 먼저)."""

from __future__ import annotations

import math

from trader.backtest.engine import Costs
from trader.broker.base import Order, Position


def plan_orders(
    target: dict[str, float],
    positions: dict[str, Position],
    cash: float,
    prices: dict[str, float],
    costs: Costs | None = None,
    cash_buffer: float = 0.003,
) -> list[Order]:
    """현재 보유를 target 비중으로 맞추는 주문들.

    cash_buffer: 시가가 전날 종가보다 오를 때 매수 대금이 모자라지 않게 남겨 두는 비율.
    """
    costs = costs or Costs()
    equity = cash + sum(p.qty * prices[t] for t, p in positions.items())
    budget = equity * (1 - cash_buffer)
    tickers = set(target) | set(positions)
    orders: list[Order] = []
    for t in sorted(tickers):
        w = target.get(t, 0.0)
        unit = prices[t] * (1 + costs.slippage) * (1 + costs.commission)
        want = math.floor(budget * w / unit) if w > 0 else 0
        have = positions[t].qty if t in positions else 0
        if want < have:
            orders.append(Order(t, "sell", have - want))
        elif want > have:
            orders.append(Order(t, "buy", want - have))
    return sorted(orders, key=lambda o: o.side != "sell")
