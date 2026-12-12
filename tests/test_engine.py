import numpy as np
import pandas as pd
import pytest

from trader.backtest import Costs, max_drawdown, run_backtest
from trader.strategies import BuyAndHold

from .conftest import make_prices

NO_COST = Costs(commission=0.0, slippage=0.0)


def test_buy_hold_matches_price_return(rising):
    sig = BuyAndHold({"A": 1.0}).generate(rising)
    r = run_backtest(rising, sig, 1_000_000, NO_COST, whole_shares=False)
    # 0일 신호 -> 1일 시가 체결. 이후 수익률은 가격 수익률과 같아야 한다.
    close = rising.close["A"]
    expected = 1_000_000 * close.iloc[-1] / rising.open["A"].iloc[1]
    assert r.equity.iloc[-1] == pytest.approx(expected)
    assert r.equity.iloc[0] == pytest.approx(1_000_000)  # 첫날은 아직 현금


def test_signal_executes_next_day_open_not_same_day():
    # 0일 종가 100, 1일 시가 200: 같은 날 종가에 샀다면 2배가 됐을 상황
    p = make_prices({"A": [100, 200, 200]}, {"A": [100, 200, 200]})
    sig = BuyAndHold({"A": 1.0}).generate(p)
    r = run_backtest(p, sig, 1000, NO_COST, whole_shares=False)
    assert r.equity.iloc[-1] == pytest.approx(1000)
    assert r.trades.iloc[0]["date"] == p.dates[1]


def test_costs_reduce_equity(rising):
    sig = BuyAndHold({"A": 1.0}).generate(rising)
    free = run_backtest(rising, sig, 1_000_000, NO_COST)
    paid = run_backtest(rising, sig, 1_000_000, Costs(commission=0.001, slippage=0.001))
    assert paid.equity.iloc[-1] < free.equity.iloc[-1]
    assert paid.metrics["fees"] > 0


def test_whole_shares_and_cash_never_negative(rising):
    sig = BuyAndHold({"A": 0.5, "B": 0.5}, rebalance="monthly").generate(rising)
    r = run_backtest(rising, sig, 1_000_000, Costs(commission=0.001, slippage=0.002))
    assert (r.trades["qty"] % 1 == 0).all()
    cash_weight = 1 - r.weights.sum(axis=1)
    assert (cash_weight > -1e-9).all()


def test_untradeable_ticker_stays_cash():
    p = make_prices({"A": [np.nan, np.nan, 10, 10], "B": [10, 10, 10, 10]})
    sig = pd.DataFrame({"A": [0.5], "B": [0.5]}, index=p.dates[:1])
    r = run_backtest(p, sig, 1000, NO_COST, whole_shares=False)
    assert set(r.trades["ticker"]) == {"B"}
    assert r.weights["B"].iloc[-1] == pytest.approx(0.5)


def test_signal_before_start_is_carried_in(rising):
    sig = BuyAndHold({"A": 1.0}).generate(rising)
    trimmed = rising.slice(str(rising.dates[100].date()))
    r = run_backtest(trimmed, sig, 1000, NO_COST, whole_shares=False)
    assert r.trades.iloc[0]["date"] == trimmed.dates[0]


def test_max_drawdown():
    eq = pd.Series([100, 120, 60, 90, 130.0])
    assert max_drawdown(eq) == pytest.approx(-0.5)
