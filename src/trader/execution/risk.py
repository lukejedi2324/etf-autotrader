"""안전장치: 손실 한도, 허용 종목, 1회 주문 한도."""

from __future__ import annotations

from dataclasses import dataclass

from trader.broker.base import Order


class RiskError(Exception):
    pass


@dataclass(frozen=True)
class RiskGuard:
    capital: float
    max_monthly_loss: float
    max_order_value: float
    allowed_tickers: tuple[str, ...]

    @classmethod
    def from_config(cls, cfg: dict) -> RiskGuard:
        r = cfg["risk"]
        return cls(
            capital=float(cfg["capital"]),
            max_monthly_loss=float(r["max_monthly_loss"]),
            max_order_value=float(r["max_order_value"]),
            allowed_tickers=tuple(map(str, r["allowed_tickers"])),
        )

    def loss_limit_hit(self, equity: float) -> bool:
        return equity <= self.capital * (1 - self.max_monthly_loss)

    def check(self, order: Order, price: float) -> None:
        if order.ticker not in self.allowed_tickers:
            raise RiskError(f"허용되지 않은 종목: {order.ticker}")
        if order.qty <= 0:
            raise RiskError(f"수량 오류: {order}")
        if order.side == "buy" and order.qty * price > self.max_order_value:
            raise RiskError(f"1회 주문 한도 초과: {order.qty * price:,.0f}원")
