"""후보 전략을 "한 달 투자" 기준으로 비교한다 (config/monthly.yaml).

    uv run python scripts/evaluate_monthly.py
    uv run python scripts/evaluate_monthly.py --source synthetic

결과: reports/monthly.md, reports/monthly_windows.csv
"""

from __future__ import annotations

import argparse
from dataclasses import replace

import pandas as pd

from trader.backtest import Costs
from trader.backtest.windows import evaluate, format_summary, make_candidate, summarize
from trader.config import REPORTS_DIR, load_yaml
from trader.data import FdrSource, ParquetStore, SyntheticSource


def tickers_in(spec: dict) -> set[str]:
    p = spec.get("params", {})
    out = set(map(str, p.get("weights", {})))
    out |= {str(p[k]) for k in ("ticker", "off_ticker", "safe") if p.get(k)}
    out |= set(map(str, p.get("candidates", [])))
    out |= set(map(str, p.get("risk", [])))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["fdr", "synthetic"], default="fdr")
    args = ap.parse_args()

    cfg = load_yaml("monthly.yaml")
    specs = cfg["candidates"]
    tickers = sorted(set().union(*(tickers_in(s) for s in specs)))
    source = FdrSource() if args.source == "fdr" else SyntheticSource()
    prices = ParquetStore(source).load(tickers, cfg["start"])
    # 모든 종목이 상장된 이후만 사용 (공정 비교)
    prices = prices.slice(str(prices.close.dropna().index[0].date()))

    horizon, step = cfg["horizon"], cfg["step"]
    costs = Costs(**cfg["costs"])
    stress = replace(
        costs,
        commission=costs.commission * cfg["cost_stress"],
        slippage=costs.slippage * cfg["cost_stress"],
    )

    cands = [make_candidate(s, prices, cfg["initial_cash"], costs) for s in specs]
    stressed = [make_candidate(s, prices, cfg["initial_cash"], stress) for s in specs]
    first = max(c.first_start for c in cands)
    starts = list(range(first, len(prices.dates) - horizon + 1, step))
    recent_cut = prices.dates[-cfg["recent_days"]]

    full, recent, stress_rows, all_windows = {}, {}, {}, []
    for c, cs in zip(cands, stressed, strict=True):
        w = evaluate(c, starts, horizon, costs)
        w["strategy"] = c.name
        all_windows.append(w)
        full[c.name] = summarize(w)
        recent[c.name] = summarize(w[w["start"] >= recent_cut])
        stress_rows[c.name] = summarize(evaluate(cs, starts, horizon, stress))

    d0, d1 = prices.dates[starts[0]], prices.dates[starts[-1]]
    md = [
        "# 한 달 투자 기준 전략 비교",
        "",
        f"- 투자금 {cfg['initial_cash']:,.0f}원, 구간 {horizon}거래일, 시작일 {step}거래일 간격",
        f"- 시작일 범위: {d0:%Y-%m-%d} ~ {d1:%Y-%m-%d} ({len(starts)}개 구간)",
        "- 수익률은 마지막 날 전량 청산 비용까지 뺀 값",
        "",
        "## 전체 기간",
        "",
        format_summary(full),
        f"## 최근 1년 (시작일 {recent_cut:%Y-%m-%d} 이후)",
        "",
        format_summary(recent),
        f"## 비용 {cfg['cost_stress']:.0f}배 가정 (전체 기간)",
        "",
        format_summary(stress_rows),
    ]
    text = "\n".join(md)
    REPORTS_DIR.mkdir(exist_ok=True)
    (REPORTS_DIR / "monthly.md").write_text(text, encoding="utf-8")
    pd.concat(all_windows).to_csv(REPORTS_DIR / "monthly_windows.csv", index=False)
    print(text)


if __name__ == "__main__":
    main()
