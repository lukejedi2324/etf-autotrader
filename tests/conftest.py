import numpy as np
import pandas as pd
import pytest

from trader.data import PriceData


def make_prices(close, open_=None, high=None, low=None):
    dates = pd.bdate_range("2020-01-01", periods=len(next(iter(close.values()))))

    def frame(d):
        return None if d is None else pd.DataFrame(d, index=dates, dtype=float)

    return PriceData(
        open=frame(open_ or close), close=frame(close), high=frame(high), low=frame(low)
    )


@pytest.fixture
def rising():
    """A: 매일 1%씩 상승, B: 고정."""
    n = 300
    a = 100 * 1.01 ** np.arange(n)
    return make_prices({"A": list(a), "B": [100.0] * n})
