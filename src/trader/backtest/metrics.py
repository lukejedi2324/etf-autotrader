"""성과 지표."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from trader.backtest.engine import BacktestResult

TRADING_DAYS = 252


def max_drawdown(equity: pd.Series) -> float:
    """최대 낙폭 (음수, 예: -0.35 = -35%)."""
    peak = equity.cummax()
    return float((equity / peak - 1).min())


def compute_metrics(result: BacktestResult, risk_free: float = 0.0) -> dict[str, float]:
    eq = result.equity
    if len(eq) < 2:
        return {}
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    rets = eq.pct_change().dropna()
    total = eq.iloc[-1] / result.initial_cash - 1
    cagr = (eq.iloc[-1] / result.initial_cash) ** (1 / years) - 1 if years > 0 else np.nan
    vol = rets.std() * np.sqrt(TRADING_DAYS)
    excess = rets - risk_free / TRADING_DAYS
    sharpe = excess.mean() / rets.std() * np.sqrt(TRADING_DAYS) if rets.std() > 0 else np.nan
    mdd = max_drawdown(eq)
    traded = result.trades["value"].sum() if len(result.trades) else 0.0
    return {
        "total_return": float(total),
        "cagr": float(cagr),
        "volatility": float(vol),
        "sharpe": float(sharpe),
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd < 0 else np.nan,
        "trades": float(len(result.trades)),
        "turnover": float(traded / eq.mean() / years) if years > 0 else np.nan,  # 연 회전율
        "fees": float(result.trades["fee"].sum()) if len(result.trades) else 0.0,
    }


def format_table(rows: dict[str, dict[str, float]]) -> str:
    """전략 이름 -> 지표 dict 를 Markdown 표로."""
    header = "| 전략 | CAGR | 변동성 | Sharpe | MDD | Calmar | 거래수 | 연회전율 |\n"
    header += "|---|---:|---:|---:|---:|---:|---:|---:|\n"
    lines = []
    for name, m in rows.items():
        lines.append(
            f"| {name} | {m['cagr']:.1%} | {m['volatility']:.1%} | {m['sharpe']:.2f} | "
            f"{m['max_drawdown']:.1%} | {m['calmar']:.2f} | {m['trades']:.0f} | "
            f"{m['turnover']:.1f}x |"
        )
    return header + "\n".join(lines) + "\n"
