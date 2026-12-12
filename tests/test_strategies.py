import numpy as np
import pytest

from trader.strategies import REGISTRY, BuyAndHold, DualMomentum, MACross, build
from trader.strategies.base import rebalance_dates

from .conftest import make_prices


def nonempty(sig):
    return sig.dropna(how="all")


def test_buy_hold_single_signal(rising):
    sig = nonempty(BuyAndHold({"A": 0.6, "B": 0.4}).generate(rising))
    assert len(sig) == 1
    assert sig.iloc[0].to_dict() == {"A": 0.6, "B": 0.4}


def test_buy_hold_rejects_overweight():
    with pytest.raises(ValueError):
        BuyAndHold({"A": 0.7, "B": 0.7})


def test_rebalance_dates_monthly(rising):
    d = rebalance_dates(rising.dates, "monthly")
    assert all(x.month != y.month for x, y in zip(d[:-1], d[1:], strict=True))


def test_ma_cross_switches_off_in_downtrend():
    up = list(100 * 1.01 ** np.arange(150))
    down = list(up[-1] * 0.99 ** np.arange(1, 151))
    p = make_prices({"A": up + down, "S": [100.0] * 300})
    sig = nonempty(MACross("A", 5, 20, off_ticker="S").generate(p))
    assert sig.iloc[0]["A"] == 1.0
    assert sig.iloc[-1]["S"] == 1.0
    # 신호는 상태가 바뀔 때만
    assert len(sig) == 2


def test_dual_momentum_picks_best_or_safe():
    n = 300
    p = make_prices(
        {
            "A": list(100 * 1.002 ** np.arange(n)),
            "B": list(100 * 1.001 ** np.arange(n)),
            "S": [100.0] * n,
        }
    )
    sig = nonempty(DualMomentum(["A", "B"], "S", lookback=60).generate(p))
    assert (sig["A"] == 1.0).all()

    falling = make_prices(
        {
            "A": list(100 * 0.999 ** np.arange(n)),
            "B": list(100 * 0.998 ** np.arange(n)),
            "S": [100.0] * n,
        }
    )
    sig = nonempty(DualMomentum(["A", "B"], "S", lookback=60).generate(falling))
    assert (sig["S"] == 1.0).all()


def test_no_lookahead_signals_unchanged_by_future_data(rising):
    """미래 가격을 바꿔도 과거 신호는 같아야 한다."""
    s = MACross("A", 5, 20, off_ticker="B")
    full = s.generate(rising)
    cut = rising.slice(end=str(rising.dates[150].date()))
    part = s.generate(cut)
    a = full.loc[cut.dates].dropna(how="all")
    b = part.dropna(how="all")
    assert a.equals(b)


def test_registry_build():
    assert set(REGISTRY) >= {"buy_hold", "ma_cross", "dual_momentum"}
    with pytest.raises(ValueError):
        build("nope", {})
