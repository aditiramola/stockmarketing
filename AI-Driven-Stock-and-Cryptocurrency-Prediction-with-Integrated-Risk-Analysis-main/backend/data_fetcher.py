import yfinance as yf
import pandas as pd

def fetch_data(symbol, period="1y", interval="1d"):
    try:
        data = yf.download(symbol, period=period, interval=interval, progress=False)
        if data.empty:
            return pd.DataFrame()
        data.dropna(inplace=True)
        return data
    except Exception as e:
        print(f"Error fetching data for {symbol}: {e}")
        return pd.DataFrame()