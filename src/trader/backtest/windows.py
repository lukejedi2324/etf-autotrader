"""한 달 단위 평가: "과거 아무 날에 현금으로 시작해 horizon 거래일 운용했다면?"을 반복한다.

각 구간은 현금에서 시작하고, 마지막 날 종가에 전량 청산하는 비용까지 뺀다.
지표 계산용 과거 데이터(이동평균 등)는 구간 시작 전 데이터를 써도 된다 (미래 참조 아님).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from trader.backtest.breakout import run_vol_breakout
from trader.backtest.engine import BacktestResult, Costs, run_backtest
from trader.data.prices import PriceData
from trader.strategies import build

# runner(start_idx, end_idx) -> 그 구간의 BacktestResult
Runner = Callable[[int, int], BacktestResult]


@dataclass
class Candidate:
    name: str
    runner: Runner
    first_start: int  # 이 인덱스부터 구간을 시작할 수 있다


def make_candidate(spec: dict, prices: PriceData, initial_cash: float, costs: Costs) -> Candidate:
    type_, params = spec["type"], dict(spec.get("params", {}))
    if type_ == "vol_breakout":
        warmup = max(1, params.get("ma_filter") or 0)

        def run(s: int, e: int) -> BacktestResult:
            return run_vol_breakout(
                prices, initial_cash=initial_cash, costs=costs, start=s, end=e, **params
            )

        return Candidate(spec["name"], run, warmup)

    signals = build(type_, params).generate(prices)
    has = signals.notna().any(axis=1).to_numpy()
    if not has.any():
        raise ValueError(f"{spec['name']}: 신호가 하나도 없습니다")
    first = int(np.argmax(has)) + 1  # 첫 신호 다음 날부터 운용 가능

    def run(s: int, e: int) -> BacktestResult:
        return run_backtest(prices.iloc(slice(s, e)), signals, initial_cash, costs)

    return Candidate(spec["name"], run, first)


def evaluate(cand: Candidate, starts: list[int], horizon: int, costs: Costs) -> pd.DataFrame:
    rows = []
    for s in starts:
        r = cand.runner(s, s + horizon)
        held_value = float((r.weights.iloc[-1] * r.equity.iloc[-1]).sum())
        exit_cost = held_value * (costs.commission + costs.slippage)
        final = r.equity.iloc[-1] - exit_cost
        eq = r.equity
        rows.append(
            {
                "start": eq.index[0],
                "return": final / r.initial_cash - 1,
                "mdd": float((eq / eq.cummax() - 1).min()),
                "trades": len(r.trades),
                "fees": float(r.trades["fee"].sum()) if len(r.trades) else 0.0,
            }
        )
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame) -> dict[str, float]:
    r = df["return"]
    return {
        "windows": float(len(df)),
        "median": float(r.median()),
        "mean": float(r.mean()),
        "p05": float(r.quantile(0.05)),
        "worst": float(r.min()),
        "best": float(r.max()),
        "win_rate": float((r > 0).mean()),
        "avg_mdd": float(df["mdd"].mean()),
        "avg_trades": float(df["trades"].mean()),
    }


def format_summary(rows: dict[str, dict[str, float]]) -> str:
    out = "| 전략 | 중앙값 | 평균 | 하위5% | 최악 | 최고 | 플러스 비율 | 평균 MDD | 월 거래수 |\n"
    out += "|---|---:|---:|---:|---:|---:|---:|---:|---:|\n"
    for name, m in rows.items():
        out += (
            f"| {name} | {m['median']:+.1%} | {m['mean']:+.1%} | {m['p05']:+.1%} | "
            f"{m['worst']:+.1%} | {m['best']:+.1%} | {m['win_rate']:.0%} | "
            f"{m['avg_mdd']:.1%} | {m['avg_trades']:.1f} |\n"
        )
    return out
