"""KingBob Q2 prototype. Install streamlit and yfinance, then run with Streamlit."""
import math
import re
from dataclasses import dataclass
from datetime import timedelta

import pandas as pd
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from pathlib import Path
import hashlib
import json


@dataclass(frozen=True)
class Settings:
    capital: float
    fee: float
    slippage: float
    limit: float


@st.cache_data
def demo_data():
    dates = pd.bdate_range("2024-01-01", periods=260)
    close = [100 + i * 0.12 + 12 * math.sin(i / 9) for i in range(len(dates))]
    return pd.DataFrame({
        "Date": dates, "Open": [close[0], *close[:-1]],
        "Close": close, "Volume": 100000,
    })


@st.cache_data(ttl=3600)
def market_data(symbol, start, end):
    return yf.Ticker(symbol).history(
        start=start, end=end + timedelta(days=1), auto_adjust=True, raise_errors=True
    ).reset_index()


def clean_data(raw, start, end):
    raw = raw.rename(columns=lambda column: str(column).strip().title())
    columns = ["Date", "Open", "Close", "Volume"]
    if not set(columns).issubset(raw.columns) or not raw.columns.is_unique:
        raise ValueError("Use unique columns named Date, Open, Close, and Volume.")
    bars = raw[columns].copy()
    dates = pd.to_datetime(bars["Date"], errors="coerce")
    if dates.isna().any():
        raise ValueError("Every row needs a valid date.")
    try:
        bars["Date"] = dates.dt.tz_localize(None).dt.normalize()
    except (AttributeError, TypeError, ValueError) as error:
        raise ValueError("Use consistent dates and one timezone in your CSV.") from error
    bars = bars.drop_duplicates("Date", keep="last").sort_values("Date").set_index("Date")
    bars = bars.loc[pd.Timestamp(start):pd.Timestamp(end)].copy()
    for column in columns[1:]:
        bars[column] = pd.to_numeric(bars[column], errors="coerce")
        if not bars[column].map(math.isfinite).all():
            raise ValueError(f"{column} contains missing or invalid values.")
    if (bars[["Open", "Close"]] <= 0).any().any() or (bars["Volume"] < 0).any():
        raise ValueError("Prices must be positive and volume cannot be negative.")
    if len(bars) < 2:
        raise ValueError("Select a date range with at least two daily bars.")
    return bars


def signals(close, strategy, fast=10, slow=30, period=14, low=30, high=70):
    result = pd.Series("HOLD", index=close.index)
    if strategy == "Buy and hold":
        result.iloc[0] = "BUY"
    elif strategy == "Moving-average crossover":
        spread = close.rolling(fast).mean() - close.rolling(slow).mean()
        result[(spread > 0) & (spread.shift() <= 0)] = "BUY"
        result[(spread < 0) & (spread.shift() >= 0)] = "SELL"
    else:
        change = close.diff()
        gain = change.clip(lower=0).rolling(period).mean()
        loss = (-change.clip(upper=0)).rolling(period).mean()
        rsi = (100 * gain / (gain + loss)).mask((gain == 0) & (loss == 0), 50)
        result[rsi <= low] = "BUY"
        result[rsi >= high] = "SELL"
    return result


def backtest_steps(bars, orders, settings):
    cash = settings.capital
    shares = 0
    basis = 0.0
    history, fills = [], []
    for index, (date, bar) in enumerate(bars.iterrows()):
        # The prior session's close determines the order for this open.
        action = orders.iloc[index - 1] if index else "HOLD"
        quantity, realized = 0, None
        if action == "BUY" and not shares:
            price = bar.Open * (1 + settings.slippage)
            budget = min(cash, (cash + shares * bar.Open) * settings.limit)
            quantity = max(0, math.floor((budget - settings.fee) / price))
            if quantity:
                basis = quantity * price + settings.fee
                cash -= basis
                shares = quantity
        elif action == "SELL" and shares:
            price = bar.Open * (1 - settings.slippage)
            proceeds = shares * price - settings.fee
            if cash + proceeds >= 0:
                quantity, shares = shares, 0
                cash += proceeds
                realized = proceeds - basis
        if quantity:
            fills.append({
                "Signal date": bars.index[index - 1].date(), "Fill date": date.date(),
                "Action": action, "Shares": quantity, "Fill price": price,
                "Fee": settings.fee, "Slippage cost": abs(price - bar.Open) * quantity,
                "Realized P/L": realized,
            })
        history.append((cash, shares, cash + shares * bar.Close))
        yield index + 1, history, fills


def backtest(bars, orders, settings):
    for _, history, fills in backtest_steps(bars, orders, settings):
        pass
    return pd.DataFrame(history, index=bars.index, columns=["Cash", "Shares", "Equity"]), fills


def metrics(equity, fills, capital):
    daily = equity.pct_change().dropna()
    sigma = daily.std()
    ending = equity.iloc[-1]
    closed = [fill["Realized P/L"] for fill in fills if fill["Realized P/L"] is not None]
    return {
        "Total return": f"{ending / capital - 1:.2%}",
        "Profit / loss": f"${ending - capital:,.2f}",
        "Max drawdown": f"{(1 - equity / equity.cummax()).max():.2%}",
        "Annualized return": f"{(ending / capital)**(252 / len(daily)) - 1:.2%}" if len(daily) >= 2 else "—",
        "Annualized volatility": f"{sigma * math.sqrt(252):.2%}" if len(daily) >= 2 else "—",
        "Sharpe ratio": f"{daily.mean() / sigma * math.sqrt(252):.2f}" if sigma > 0 else "—",
        "Fills": str(len(fills)),
        "Win rate": f"{sum(value > 0 for value in closed) / len(closed):.1%}" if closed else "—",
    }


def main():
    st.set_page_config(page_title="Financial Simulator", page_icon="📈", layout="wide")
    st.markdown("<style>" + Path(__file__).with_name("glass.css").read_text() + "</style>", unsafe_allow_html=True)
    st.markdown('<div class="eyebrow">KINGBOB · QUANT LAB</div><h1>Clarity in every trade.</h1><p class="hero-sub">Your strategy. A clearer perspective.</p>', unsafe_allow_html=True)
    st.caption("Historical strategy simulator · Sprint 3 · No real orders")

    with st.sidebar:
        st.header("Run settings")
        source = st.selectbox("Data source", ["Sample data", "Yahoo Finance", "Upload CSV"])
        symbol = st.text_input("Ticker", "AAPL").strip().upper() if source == "Yahoo Finance" else ""
        upload = st.file_uploader("CSV with Date, Open, Close, Volume", type="csv") if source == "Upload CSV" else None
        dates = st.date_input("Date range", (pd.Timestamp("2024-01-01").date(), pd.Timestamp("2024-12-31").date()))
        capital = st.number_input("Starting cash ($)", min_value=1.0, value=10000.0)
        strategy = st.selectbox("Strategy", ["Moving-average crossover", "RSI mean reversion", "Buy and hold"])
        fast, slow, period, low, high = 10, 30, 14, 30, 70
        if strategy == "Moving-average crossover":
            fast = st.number_input("Fast window", min_value=1, value=10)
            slow = st.number_input("Slow window", min_value=2, value=30)
        elif strategy == "RSI mean reversion":
            period = st.number_input("RSI window", min_value=2, value=14)
            low, high = st.slider("Buy and sell thresholds", 0, 100, (30, 70))
        with st.expander("Execution assumptions"):
            fee = st.number_input("Fee per fill ($)", min_value=0.0, value=1.0)
            slippage = st.number_input("Slippage (basis points)", 0, 1000, 5)
            limit = st.slider("Max allocation at entry (%)", 1, 100, 100)
        running = "job" in st.session_state
        run = st.button("Run backtest", type="primary", disabled=running, width="stretch")
        if st.button("Stop run", disabled=not running, width="stretch"):
            st.session_state.pop("job", None)
            st.session_state.pop("result", None)
            st.session_state.notice = "Run stopped at a daily checkpoint. No partial results were published."
            st.rerun()
        if st.button("Reset results", width="stretch"):
            for key in ("job", "result", "notice"):
                st.session_state.pop(key, None)
            st.rerun()
        st.caption("Trades fill at the next session’s open. All costs are included.")
        st.download_button("Get example CSV", demo_data().to_csv(index=False), "sample_prices.csv", "text/csv", width="stretch")

    config = dict(source=source, symbol=symbol, dates=[str(d) for d in dates], capital=capital,
                  strategy=strategy, fast=fast, slow=slow, period=period, low=low, high=high,
                  fee=fee, slippage=slippage, limit=limit,
                  upload=hashlib.sha256(upload.getvalue()).hexdigest() if upload is not None else None)
    fingerprint = json.dumps(config, sort_keys=True)
    if "notice" in st.session_state:
        st.info(st.session_state.pop("notice"))

    if run:
        st.session_state.pop("result", None)
        try:
            if len(dates) != 2 or dates[0] >= dates[1]:
                raise ValueError("Select an end date after the start date.")
            if fast >= slow or low >= high:
                raise ValueError("The fast window or buy threshold must be below its paired setting.")
            if source == "Yahoo Finance" and not re.fullmatch(r"[A-Z0-9.^=-]{1,20}", symbol):
                raise ValueError("Enter a valid ticker symbol.")
            if source == "Upload CSV" and upload is None:
                raise ValueError("Upload a CSV to run with your own prices.")
            with st.spinner("Loading prices and simulating trades…"):
                if source == "Sample data":
                    raw = demo_data()
                elif source == "Yahoo Finance":
                    try:
                        raw = market_data(symbol, *dates)
                    except Exception as error:
                        raise ValueError("Yahoo Finance could not load this ticker. Check the symbol or switch to Sample data.") from error
                else:
                    raw = pd.read_csv(__import__("io").BytesIO(upload.getvalue()))
                bars = clean_data(raw, *dates)
                settings = Settings(capital, fee, slippage / 10000, limit / 100)
                orders = signals(bars.Close, strategy, fast, slow, period, low, high)
                st.session_state.job = dict(
                    iterator=backtest_steps(bars, orders, settings), bars=bars, settings=settings,
                    source=source, symbol=symbol, strategy=strategy, fingerprint=fingerprint,
                    progress=0, config=config)
                st.rerun()
        except (ValueError, TypeError, AttributeError, pd.errors.ParserError, UnicodeDecodeError) as error:
            st.error(str(error))

    if "job" in st.session_state:
        @st.fragment(run_every=0.2)
        def advance():
            job = st.session_state.get("job")
            if job is None:
                return
            try:
                for _ in range(5):
                    job["progress"], job["history"], job["fills"] = next(job["iterator"])
                st.progress(job["progress"] / len(job["bars"]), text=f"Simulating session {job['progress']} of {len(job['bars'])}")
                st.caption("Stop pauses processing at the next daily checkpoint. Results appear only after completion.")
            except StopIteration:
                bars, settings = job["bars"], job["settings"]
                history = pd.DataFrame(job["history"], index=bars.index, columns=["Cash", "Shares", "Equity"])
                benchmark, _ = backtest(bars, signals(bars.Close, "Buy and hold"), settings)
                st.session_state.result = (job["source"], job["symbol"], job["strategy"], history, job["fills"], benchmark, settings)
                st.session_state.result_fingerprint = job["fingerprint"]
                st.session_state.result_config = job["config"]
                del st.session_state.job
                st.rerun()
        advance()
        return

    if "result" not in st.session_state:
        st.markdown('<div class="welcome"><h2>A little curiosity.<br>A lot of possibility.</h2><p>Choose a strategy in the sidebar, then run your first backtest.</p></div>', unsafe_allow_html=True)
        a, b, c = st.columns(3)
        a.metric("Strategies", "3")
        b.metric("Execution", "Next open")
        c.metric("Sample sessions", "260")
        st.info("Sample data is synthetic and works offline. Use Yahoo Finance or upload CSV for historical market prices.")
        return
    if fingerprint != st.session_state.get("result_fingerprint"):
        st.warning("Settings have changed. The results below are from your last completed run; run again to apply the new settings.")
    source, symbol, strategy, history, fills, benchmark, settings = st.session_state.result
    start, end = history.index[[0, -1]]
    label = symbol or ("Synthetic sample prices" if source == "Sample data" else "Uploaded CSV")
    st.subheader(strategy)
    st.caption(f"Last run · {label} · {start.date()} to {end.date()} · Starting cash ${settings.capital:,.2f}")
    overview, trades, assumptions = st.tabs(["Performance", "Trade history", "Model notes"])
    with overview:
        values = metrics(history.Equity, fills, settings.capital)
        for offset in (0, 4):
            for column, (label, value) in zip(st.columns(4), list(values.items())[offset:offset + 4]):
                column.metric(label, value)
        chart = go.Figure()
        chart.add_trace(go.Scatter(x=history.index, y=history.Equity, name="Strategy", line=dict(color="#007aff", width=3)))
        chart.add_trace(go.Scatter(x=benchmark.index, y=benchmark.Equity, name="Buy and hold", line=dict(color="#8b83d8", width=2, dash="dot")))
        chart.update_layout(height=410, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                            margin=dict(l=10,r=10,t=35,b=15), hovermode="x unified", font=dict(color="#27364e"),
                            legend=dict(orientation="h", y=1.12), yaxis=dict(title="Portfolio value ($)", gridcolor="rgba(70,90,120,.10)"))
        st.plotly_chart(chart, width="stretch")
        drawdown = (history.Equity / history.Equity.cummax() - 1) * 100
        with st.expander("Explore drawdown"):
            fig = go.Figure(go.Scatter(x=history.index, y=drawdown, fill="tozeroy", line=dict(color="#aa5b92"), name="Drawdown"))
            fig.update_layout(height=220, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", yaxis_title="Below peak (%)", margin=dict(l=10,r=10,t=10,b=10))
            st.plotly_chart(fig, width="stretch")
        st.download_button("Export portfolio history", history.join(benchmark.Equity.rename("Benchmark")).to_csv(), "portfolio_history.csv", "text/csv")
        st.download_button("Export run settings", json.dumps(st.session_state.result_config, indent=2), "run_settings.json", "application/json")
        cash, shares, equity = history.iloc[-1]
        st.caption(f"Ending cash ${cash:,.2f} · Shares held {shares:.0f} · Ending equity ${equity:,.2f}")
    with trades:
        if fills:
            table = pd.DataFrame(fills)
            st.dataframe(table, hide_index=True)
            st.download_button("Download trades", table.to_csv(index=False), "trades.csv", "text/csv")
        else:
            st.info("No fills for this configuration.")
    with assumptions:
        st.markdown("""
- Signals use data through the current close and fill at the following session’s open.
- Positions use whole shares, one ticker, and long-only exposure. The cap applies at entry. Open positions are marked to the last close.
- Strategy and benchmark use the same fees, slippage, cap, starting cash, and trading dates.
- Yahoo prices use adjusted OHLC. For CSV data, use consistent daily prices and ISO dates (YYYY-MM-DD). Duplicate dates keep the last row.
- RSI uses rolling average gains and losses. Annualized metrics assume 252 sessions per year and a 0% risk-free rate.
- Win rate measures completed round trips after costs. Synthetic prices are for demonstration.
""")


if __name__ == "__main__":
    main()
