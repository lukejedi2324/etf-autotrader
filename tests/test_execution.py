import pandas as pd
import pytest

from trader.backtest import Costs
from trader.broker.base import Order, Position
from trader.broker.paper import PaperBroker
from trader.execution import Journal, RiskGuard, plan_orders
from trader.execution.risk import RiskError

NO_COST = Costs(commission=0.0, slippage=0.0)


def test_plan_orders_sells_first_and_whole_shares():
    pos = {"A": Position("A", 10, 100.0)}
    orders = plan_orders(
        {"B": 1.0}, pos, cash=0.0, prices={"A": 100.0, "B": 300.0}, costs=NO_COST, cash_buffer=0.0
    )
    assert orders == [Order("A", "sell", 10), Order("B", "buy", 3)]


def test_plan_orders_no_change_when_on_target():
    pos = {"A": Position("A", 10, 100.0)}
    assert plan_orders({"A": 1.0}, pos, 50.0, {"A": 100.0}, NO_COST, 0.0) == []


def test_risk_guard():
    g = RiskGuard(3_000_000, 0.05, 1_000_000, ("A",))
    assert g.loss_limit_hit(2_850_000) and not g.loss_limit_hit(2_850_001)
    g.check(Order("A", "buy", 1), 100.0)
    with pytest.raises(RiskError):
        g.check(Order("B", "buy", 1), 100.0)
    with pytest.raises(RiskError):
        g.check(Order("A", "buy", 20), 100_000.0)


def test_paper_broker_fills_next_open_and_persists(tmp_path):
    path = tmp_path / "s.json"
    b = PaperBroker(path, 1000.0, NO_COST)
    b.place(Order("A", "buy", 5))
    opens = pd.DataFrame({"A": [100.0, 110.0]}, index=pd.to_datetime(["2026-12-01", "2026-12-02"]))
    fills = b.settle(opens, pd.Timestamp("2026-12-01"))
    assert fills[0]["price"] == 110.0 and b.positions()["A"].qty == 5
    assert b.cash() == pytest.approx(450.0)
    b.save()
    assert PaperBroker(path, 0.0).positions()["A"].qty == 5


def test_paper_broker_waits_without_next_day_data(tmp_path):
    b = PaperBroker(tmp_path / "s.json", 1000.0, NO_COST)
    b.place(Order("A", "buy", 1))
    opens = pd.DataFrame({"A": [100.0]}, index=pd.to_datetime(["2026-12-01"]))
    assert b.settle(opens, pd.Timestamp("2026-12-01")) == []
    assert len(b.state["pending"]) == 1


def test_journal_appends(tmp_path):
    j = Journal(tmp_path / "j.csv")
    j.write("order", ticker="A", qty=1)
    j.write("fill", ticker="A", qty=1, unknown="ignored")
    assert len((tmp_path / "j.csv").read_text().splitlines()) == 3


def test_nh_error_and_token_rules():
    from trader.broker.nh import NHError, Token

    e = NHError("IGW42902")
    assert e.retryable and "호출 거래건수" in str(e)
    assert not NHError("IGW40031").retryable
    t = Token("x", issued_at=0)
    assert t.valid(now=3600) and not t.valid(now=24 * 3600 - 300)
