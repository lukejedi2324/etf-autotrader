"""가상 브로커: 실제 시세로 가상 체결한다.

place() 로 낸 주문은 대기열에 들어가고, settle() 이 다음 거래일 시가로 체결한다
(백테스트의 "t일 신호 -> t+1일 시가 체결"과 같은 규칙). 상태는 JSON 파일에 저장해
매일 실행해도 이어진다. state/ 폴더는 gitignore 대상.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from trader.backtest.engine import Costs
from trader.broker.base import Broker, Order, Position


class PaperBroker(Broker):
    def __init__(self, state_path: Path, initial_cash: float, costs: Costs | None = None):
        self.path = state_path
        self.costs = costs or Costs()
        if state_path.exists():
            self.state = json.loads(state_path.read_text(encoding="utf-8"))
        else:
            self.state = {
                "cash": float(initial_cash),
                "positions": {},
                "pending": [],
                "last_prices": {},
                "stopped": False,
            }

    # --- Broker 인터페이스 ---
    def cash(self) -> float:
        return float(self.state["cash"])

    def positions(self) -> dict[str, Position]:
        return {
            t: Position(t, int(p["qty"]), float(p["avg_price"]))
            for t, p in self.state["positions"].items()
            if p["qty"] > 0
        }

    def last_price(self, ticker: str) -> float:
        return float(self.state["last_prices"][ticker])

    def place(self, order: Order, dry_run: bool = True) -> str:
        """가상 브로커는 실제 돈이 오가지 않으므로 dry_run 과 상관없이 대기열에 넣는다."""
        order_id = f"paper-{uuid.uuid4().hex[:8]}"
        self.state["pending"].append({"id": order_id, **asdict(order)})
        return order_id

    # --- 가상 브로커 전용 ---
    def mark(self, prices: dict[str, float]) -> None:
        self.state["last_prices"].update({t: float(p) for t, p in prices.items()})

    def equity(self) -> float:
        lp = self.state["last_prices"]
        return self.cash() + sum(
            p.qty * lp.get(t, p.avg_price) for t, p in self.positions().items()
        )

    def settle(self, opens: pd.DataFrame, signal_date: pd.Timestamp) -> list[dict]:
        """signal_date 다음 거래일 시가로 대기 주문을 체결한다. 데이터가 아직 없으면 그대로 둔다."""
        later = opens.index[opens.index > signal_date]
        if not self.state["pending"] or len(later) == 0:
            return []
        day = later[0]
        fills = []
        # 매도 먼저
        for o in sorted(self.state["pending"], key=lambda o: o["side"] != "sell"):
            px = float(opens.loc[day, o["ticker"]])
            slip = 1 + self.costs.slippage if o["side"] == "buy" else 1 - self.costs.slippage
            fill_px = px * slip
            qty = int(o["qty"])
            gross = qty * fill_px
            fee = gross * self.costs.commission
            pos = self.state["positions"].setdefault(o["ticker"], {"qty": 0, "avg_price": 0.0})
            if o["side"] == "buy":
                qty = min(qty, int(self.cash() // (fill_px * (1 + self.costs.commission))))
                if qty <= 0:
                    continue
                gross, fee = qty * fill_px, qty * fill_px * self.costs.commission
                pos["avg_price"] = (pos["avg_price"] * pos["qty"] + gross) / (pos["qty"] + qty)
                pos["qty"] += qty
                self.state["cash"] -= gross + fee
            else:
                qty = min(qty, pos["qty"])
                pos["qty"] -= qty
                self.state["cash"] += gross - fee
            fills.append(
                {
                    "date": str(day.date()),
                    "ticker": o["ticker"],
                    "side": o["side"],
                    "qty": qty,
                    "price": fill_px,
                    "fee": fee,
                    "order_id": o["id"],
                }
            )
        self.state["pending"] = []
        return fills

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
