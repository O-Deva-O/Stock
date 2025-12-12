import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import ta


##########################################################################################
# PART 1 — Data Fetching & Processing
##########################################################################################

def fetch_stock_data(ticker, period, interval):
    end_date = datetime.now()
    if period == '1wk':
        start_date = end_date - timedelta(days=7)
        data = yf.download(ticker, start=start_date, end=end_date, interval=interval)
    else:
        data = yf.download(ticker, period=period, interval=interval)
    return data


def process_data(data):
    # Fix: Flatten MultiIndex columns from yfinance
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = ['_'.join([str(c) for c in col if c]) for col in data.columns]

    # Fix: Ensure index is timezone-aware
    if data.index.tz is None:
        data.index = data.index.tz_localize('UTC')

    data.index = data.index.tz_convert('US/Eastern')

    data.reset_index(inplace=True)
    data.rename(columns={"Date": "Datetime"}, inplace=True)

    return data


def get_col(data, name):
    """Return the first column that contains name (Close, Open, High, Volume)."""
    return [c for c in data.columns if name in c][0]


def calculate_metrics(data):
    close_col = get_col(data, "Close")
    high_col = get_col(data, "High")
    low_col = get_col(data, "Low")
    vol_col = get_col(data, "Volume")

    last_close = float(data[close_col].iloc[-1])
    prev_close = float(data[close_col].iloc[0])
    change = last_close - prev_close
    pct_change = (change / prev_close) * 100
    high = float(data[high_col].max())
    low = float(data[low_col].min())
    volume = int(data[vol_col].sum())

    return last_close, change, pct_change, high, low, volume


def add_technical_indicators(data):
    close_col = get_col(data, "Close")
    data["SMA_20"] = ta.trend.sma_indicator(data[close_col], window=20)
    data["EMA_20"] = ta.trend.ema_indicator(data[close_col], window=20)
    return data


##########################################################################################
# PART 2 — Streamlit Dashboard
##########################################################################################

st.set_page_config(layout="wide")
st.title("Real Time Stock Dashboard")

# Sidebar inputs
st.sidebar.header("Chart Parameters")
ticker = st.sidebar.text_input("Ticker", "AAPL")
time_period = st.sidebar.selectbox("Time Period", ["1d", "1wk", "1mo", "1y", "max"])
chart_type = st.sidebar.selectbox("Chart Type", ["Candlestick", "Line"])
indicators = st.sidebar.multiselect("Technical Indicators", ["SMA 20", "EMA 20"])

interval_mapping = {
    "1d": "1m",
    "1wk": "30m",
    "1mo": "1d",
    "1y": "1wk",
    "max": "1wk"
}


##########################################################################################
# MAIN CHART AREA
##########################################################################################

if st.sidebar.button("Update"):
    data = fetch_stock_data(ticker, time_period, interval_mapping[time_period])

    if data.empty:
        st.error("No data found for this ticker or time range.")
        st.stop()

    data = process_data(data)
    data = add_technical_indicators(data)

    last_close, change, pct_change, high, low, volume = calculate_metrics(data)

    st.metric(
        label=f"{ticker} Last Price",
        value=f"{last_close:.2f} USD",
        delta=f"{change:.2f} ({pct_change:.2f}%)"
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("High", f"{high:.2f} USD")
    col2.metric("Low", f"{low:.2f} USD")
    col3.metric("Volume", f"{volume:,}")

    close_col = get_col(data, "Close")
    open_col = get_col(data, "Open")
    high_col = get_col(data, "High")
    low_col = get_col(data, "Low")

    # Chart
    fig = go.Figure()

    if chart_type == "Candlestick":
        fig.add_trace(go.Candlestick(
            x=data["Datetime"],
            open=data[open_col],
            high=data[high_col],
            low=data[low_col],
            close=data[close_col]
        ))
    else:
        fig = px.line(data, x="Datetime", y=close_col)

    # Indicators
    if "SMA 20" in indicators:
        fig.add_trace(go.Scatter(x=data["Datetime"], y=data["SMA_20"], name="SMA 20"))

    if "EMA 20" in indicators:
        fig.add_trace(go.Scatter(x=data["Datetime"], y=data["EMA_20"], name="EMA 20"))

    fig.update_layout(
        title=f"{ticker} {time_period.upper()} Chart",
        xaxis_title="Time",
        yaxis_title="Price (USD)",
        height=600
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Historical Data")
    st.dataframe(data[["Datetime", open_col, high_col, low_col, close_col, get_col(data, "Volume")]])

    st.subheader("Technical Indicators")
    st.dataframe(data[["Datetime", "SMA_20", "EMA_20"]])


##########################################################################################
# SIDEBAR REAL-TIME TICKER LIST
##########################################################################################

st.sidebar.header("Real-Time Stock Prices")
stock_symbols = ["AAPL", "GOOGL", "AMZN", "MSFT"]

for symbol in stock_symbols:
    rt = fetch_stock_data(symbol, "1d", "1m")

    if rt.empty:
        st.sidebar.metric(symbol, "N/A", "No Data")
        continue

    rt = process_data(rt)

    close_col = get_col(rt, "Close")
    open_col = get_col(rt, "Open")

    last_price = float(rt[close_col].iloc[-1])
    first_open = float(rt[open_col].iloc[0])

    change = last_price - first_open
    pct_change = (change / first_open) * 100

    st.sidebar.metric(
        symbol,
        f"{last_price:.2f} USD",
        f"{change:.2f} ({pct_change:.2f}%)"
    )

# Sidebar info
st.sidebar.subheader("About")
st.sidebar.info("This dashboard provides real-time stock data with technical indicators.")
