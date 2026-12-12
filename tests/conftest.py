import numpy as np
import pandas as pd
import pytest

from trader.data import PriceData


def make_prices(close: dict[str, list[float]], open_: dict[str, list[float]] | None = None):
    dates = pd.bdate_range("2020-01-01", periods=len(next(iter(close.values()))))
    c = pd.DataFrame(close, index=dates, dtype=float)
    o = pd.DataFrame(open_ or close, index=dates, dtype=float)
    return PriceData(open=o, close=c)


@pytest.fixture
def rising():
    """A: 매일 1%씩 상승, B: 고정."""
    n = 300
    a = 100 * 1.01 ** np.arange(n)
    return make_prices({"A": list(a), "B": [100.0] * n})
