"""config/backtest.yaml 의 전략들을 모두 돌려 비교표를 만든다.

    uv run --extra data python scripts/run_backtest.py
    uv run python scripts/run_backtest.py --source synthetic

결과: reports/summary.md (비교표), reports/equity.csv (일별 평가금액). reports/ 는 gitignore 대상.
"""

from __future__ import annotations

import argparse

import pandas as pd

from trader.backtest import Costs, format_table, run_backtest
from trader.config import REPORTS_DIR, load_yaml
from trader.data import FdrSource, ParquetStore, SyntheticSource
from trader.strategies import build


def needed_tickers(strategies: list[dict]) -> list[str]:
    out: set[str] = set()
    for s in strategies:
        p = s["params"]
        out.update(map(str, p.get("weights", {})))
        out.update(str(p[k]) for k in ("ticker", "off_ticker", "safe") if p.get(k))
        out.update(map(str, p.get("risk", [])))
    return sorted(out)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--source", choices=["fdr", "synthetic"], default="fdr")
    args = p.parse_args()

    cfg = load_yaml("backtest.yaml")
    source = FdrSource() if args.source == "fdr" else SyntheticSource()
    prices = ParquetStore(source).load(needed_tickers(cfg["strategies"]), cfg["start"], cfg["end"])
    costs = Costs(**cfg["costs"])

    results = {}
    for s in cfg["strategies"]:
        strat = build(s["type"], s["params"])
        results[s["name"]] = run_backtest(
            prices, strat.generate(prices), cfg["initial_cash"], costs
        )

    # 공정한 비교를 위해 모든 전략이 실제로 투자를 시작한 뒤의 공통 구간만 본다
    starts = [r.trades["date"].min() for r in results.values() if len(r.trades)]
    common_start = max(starts) if starts else prices.dates[0]
    trimmed = prices.slice(str(common_start.date()))
    results = {
        name: run_backtest(
            trimmed, build(s["type"], s["params"]).generate(prices), cfg["initial_cash"], costs
        )
        for name, s in zip(results, cfg["strategies"], strict=True)
    }

    table = format_table({n: r.metrics for n, r in results.items()})
    period = f"{trimmed.dates[0]:%Y-%m-%d} ~ {trimmed.dates[-1]:%Y-%m-%d}"
    header = f"# 백테스트 결과 ({args.source})\n\n기간: {period}\n\n"
    REPORTS_DIR.mkdir(exist_ok=True)
    (REPORTS_DIR / "summary.md").write_text(header + table, encoding="utf-8")
    pd.DataFrame({n: r.equity for n, r in results.items()}).to_csv(REPORTS_DIR / "equity.csv")
    print(header + table)


if __name__ == "__main__":
    main()
