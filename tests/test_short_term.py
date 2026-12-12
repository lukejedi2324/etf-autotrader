import numpy as np
import pytest

from trader.backtest import Costs
from trader.backtest.breakout import run_vol_breakout
from trader.backtest.windows import evaluate, make_candidate, summarize
from trader.strategies import MomentumRotation, RSIRevert, TrendFilter
from trader.strategies.rsi_revert import rsi

from .conftest import make_prices

NO_COST = Costs(commission=0.0, slippage=0.0)


def nonempty(sig):
    return sig.dropna(how="all")


def test_trend_filter_switches():
    up = list(100 * 1.01 ** np.arange(60))
    down = list(up[-1] * 0.99 ** np.arange(1, 61))
    p = make_prices({"A": up + down, "S": [100.0] * 120})
    sig = nonempty(TrendFilter("A", 10, off_ticker="S").generate(p))
    assert sig.iloc[0]["A"] == 1.0 and sig.iloc[-1]["S"] == 1.0


def test_trend_filter_no_lookahead(rising):
    s = TrendFilter("A", 10, off_ticker="B")
    cut = rising.slice(end=str(rising.dates[150].date()))
    assert (
        s.generate(rising)
        .loc[cut.dates]
        .dropna(how="all")
        .equals(s.generate(cut).dropna(how="all"))
    )


def test_momentum_rotation_top_and_safe():
    n = 80
    p = make_prices(
        {
            "A": list(100 * 1.003 ** np.arange(n)),
            "B": list(100 * 0.997 ** np.arange(n)),
            "S": [100.0] * n,
        }
    )
    sig = nonempty(MomentumRotation(["A", "B"], "S", lookback=20, top=2).generate(p))
    assert (sig["A"] == 0.5).all() and (sig["S"] == 0.5).all() and (sig["B"] == 0).all()


def test_rsi_bounds_and_direction():
    up = rsi(make_prices({"A": list(100 + np.arange(50.0))}).close["A"], 3)
    assert up.dropna().between(0, 100).all() and up.iloc[-1] == 100


def test_rsi_revert_buys_dip_in_uptrend_then_exits():
    base = list(100 * 1.005 ** np.arange(60))
    dip = [base[-1] * f for f in (0.97, 0.94, 0.92)]
    rebound = [dip[-1] * 1.03**k for k in range(1, 6)]
    p = make_prices({"A": base + dip + rebound, "S": [100.0] * 68})
    sig = nonempty(
        RSIRevert("A", period=3, entry=20, exit=60, trend=30, off_ticker="S").generate(p)
    )
    on = sig[sig["A"] == 1.0]
    assert len(on) == 1 and on.index[0] in p.dates[60:63]
    assert sig.iloc[-1]["S"] == 1.0  # 반등 후 청산


def test_vol_breakout_fill_and_exit():
    # 1일: 시가 100, 전일 변동폭 10 -> 목표 105, 고가 110 이므로 105에 매수. 2일 시가 120에 매도.
    p = make_prices(
        close={"A": [100, 108, 120]},
        open_={"A": [100, 100, 120]},
        high={"A": [105, 110, 121]},
        low={"A": [95, 99, 119]},
    )
    r = run_vol_breakout(p, "A", k=0.5, initial_cash=1050, costs=NO_COST, whole_shares=True)
    assert list(r.trades["qty"]) == [10, -10]
    assert r.trades.iloc[0]["price"] == pytest.approx(105)
    assert r.equity.iloc[-1] == pytest.approx(1050 + 10 * 15)


def test_window_return_matches_price_for_buy_hold(rising):
    spec = {"name": "bh", "type": "buy_hold", "params": {"weights": {"A": 1.0}}}
    cand = make_candidate(spec, rising, 1_000_000, NO_COST)
    w = evaluate(cand, [10], horizon=21, costs=NO_COST)
    # 10일 시가 매수 -> 30일 종가. 1주 단위 반올림 오차만 허용
    expected = rising.close["A"].iloc[30] / rising.open["A"].iloc[10] - 1
    assert w["return"].iloc[0] == pytest.approx(expected, abs=1e-3)
    assert summarize(w)["win_rate"] == 1.0
