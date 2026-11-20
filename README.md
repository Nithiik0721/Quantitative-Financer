# KingBob Quant Lab · Sprint 3 prototype

## Start on your Mac

Extract the ZIP. In Terminal type `cd ` (including the space), drag the extracted folder onto Terminal, and press Return. Then run:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run financial_simulator.py
```

Python 3.11+ is recommended. These exact dependency versions were checked with Python 3.14. Always run the command from inside the extracted folder, not by typing the folder path as a command.

## Demonstration

1. Keep Sample data, the 2024 date range, and moving-average crossover. Click Run backtest. Daily sessions advance in batches; the results appear when the run completes.
2. Compare the strategy and buy-and-hold chart. Hover to inspect values. Expand drawdown and open Trade history to compare signal and fill dates.
3. Change starting cash or a parameter: a warning identifies the displayed results as the previous run until you rerun.
4. Try RSI mean reversion. Change fees/slippage and compare results. Download trades, portfolio history, or the exact settings.
5. Start another run and click Stop run. Processing stops at a daily checkpoint and incomplete results are discarded. Reset results clears the run and output while preserving your selected inputs.
6. Download the example CSV, select Upload CSV, and upload it. For real prices choose Yahoo Finance and a symbol such as AAPL. Failed downloads give a message suggesting sample data; no fabricated market prices are substituted.

## Current Jira scope

Read from KingBob board 1 on November 18, 2026. Active sprint: Sprint 3, November 16–30. This sprint includes carried-over and originally Sprint 4 issues. Jira statuses were not changed.

| Jira | Implemented behavior / verification |
| --- | --- |
| SCRUM-54 | Moving-average crossover; known crossovers and future isolation tested |
| SCRUM-55–56 | Chronological next-open execution, whole shares, cash and equity; hand-calculated accounting test |
| SCRUM-57–58 | Interactive benchmark chart, eight metrics, drawdown view, trade table and exports |
| SCRUM-59–60 | Configurable rolling-average RSI and matched-cost buy-and-hold |
| SCRUM-61 | Next-session fills with fees, slippage, signal/fill dates, and realized P/L |
| SCRUM-62–63 | Return, P/L, drawdown, fills, completed-trade win rate, annualized return/volatility/Sharpe |
| SCRUM-64 | Incremental Run/Stop/Reset; duplicate-run prevention |
| SCRUM-65 | Stored run configuration, stale-result warning, clear errors, glass UI |
| SCRUM-66 | Setup and reproducible demo instructions |
| SCRUM-67–68 | CSV upload, sample template, dates/prices/volume checks, data failure messages |
| SCRUM-69–70 | Known signals, future isolation, deterministic execution and costs checked |
| SCRUM-71 | Allocation cap at entry and accounting invariants checked |

## Model notes

Single ticker, long-only, whole shares. A close-generated signal fills at the following session's open, so the last signal cannot fill without another bar. The allocation cap applies at entry; market appreciation may take the position above it. Open positions are valued at the last close, not force-sold. Max drawdown uses closing equity. RSI uses simple rolling averages, not Wilder smoothing. Annualized metrics assume 252 sessions and zero risk-free rate; unavailable metrics display a dash. Returns from very short samples are not reliable forecasts.

Yahoo data uses adjusted OHLC. CSV must contain unique Date, Open, Close, Volume headers and consistent daily dates/prices. Duplicate dates keep the last row; missing/invalid numeric values are rejected. No missing trading dates are invented. Sample data is synthetic. External market availability depends on Yahoo Finance.

## Verification

```sh
python -m unittest discover -v
```

Tests cover hand-calculated fills/accounting, position caps, deterministic replay, incremental checkpoints, crossover signals, RSI warm-up, future-data isolation, duplicate dates, invalid data, empty ranges, and no-trade metrics. A Streamlit headless workflow check additionally covers run/completion, metrics, stale settings, stop, and reset. Browser visual inspection was unavailable in the editing session; the frosted design still needs a check on your own display.
