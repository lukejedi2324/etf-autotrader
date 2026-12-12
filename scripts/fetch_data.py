"""대상 ETF 일봉을 받아 data/raw/ 에 캐시한다.

uv run --extra data python scripts/fetch_data.py            # 실제 데이터
uv run python scripts/fetch_data.py --source synthetic      # 가짜 데이터
"""

from __future__ import annotations

import argparse

from trader.config import load_universe, load_yaml
from trader.data import FdrSource, ParquetStore, SyntheticSource


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--source", choices=["fdr", "synthetic"], default="fdr")
    p.add_argument("--start", default=None)
    args = p.parse_args()

    start = args.start or load_yaml("backtest.yaml")["start"]
    source = FdrSource() if args.source == "fdr" else SyntheticSource()
    store = ParquetStore(source)
    for code, info in load_universe().items():
        try:
            df = store.get(code, start, refresh=True)
            print(
                f"{code} {info['name']:<24} {df.index.min():%Y-%m-%d} ~ "
                f"{df.index.max():%Y-%m-%d} ({len(df)}일)"
            )
        except Exception as e:  # noqa: BLE001 - 한 종목 실패가 전체를 멈추지 않게
            print(f"{code} {info['name']:<24} 실패: {e}")


if __name__ == "__main__":
    main()
