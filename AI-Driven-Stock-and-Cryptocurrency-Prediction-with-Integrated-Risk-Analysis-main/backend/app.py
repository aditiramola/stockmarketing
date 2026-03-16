from flask import Flask, request
from flask_socketio import SocketIO
import time
import threading
import logging
from threading import Lock

from data_fetcher import fetch_data
from trade_signal import TradeSignalGenerator
from news_sentiment import get_news_sentiment

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

# In-memory data stores
prices = {
    "AAPL": 0.0,
    "MSFT": 0.0,
    "BTC-USD": 0.0,
    "ETH-USD": 0.0,
    "META": 0.0,
    "ETC": 0.0,
}

signal_cache = {}
cache_lock = Lock()
signal_generator = TradeSignalGenerator()

# Map internal symbols to Yahoo Finance symbols if needed
YF_SYMBOL_MAP = {
    "ETC": "ETC-USD",
}

def update_symbol(symbol):
    """Fetch latest price and generate signal for one symbol."""
    try:
        yf_symbol = YF_SYMBOL_MAP.get(symbol, symbol)

        # Intraday data for current price
        df_intraday = fetch_data(yf_symbol, period="1d", interval="1m")
        if not df_intraday.empty:
            current_price = df_intraday["Close"].iloc[-1].item()
            with cache_lock:
                prices[symbol] = round(current_price, 2)
            logging.info(f"Updated price for {symbol}: {prices[symbol]}")

        # Daily data for signal generation
        df_daily = fetch_data(yf_symbol, period="2mo", interval="1d")
        if df_daily.empty:
            logging.warning(f"No daily data for {symbol}, skipping signal")
            return

        signal = signal_generator.generate_signal(symbol, df_daily)
        with cache_lock:
            signal_cache[symbol] = signal
        logging.info(f"Generated signal for {symbol}: {signal['signal']} (conf: {signal['confidence']})")

    except Exception as e:
        logging.error(f"Error updating {symbol}: {e}")

def update_data():
    """Background thread: refresh all data every 60 seconds."""
    symbols = list(prices.keys())
    logging.info("Running initial data fetch...")
    for symbol in symbols:
        update_symbol(symbol)

    while True:
        time.sleep(60)
        logging.info("Refreshing all market data...")
        for symbol in symbols:
            update_symbol(symbol)

# Start the background updater
threading.Thread(target=update_data, daemon=True).start()

def stream_market(symbols, sid):
    """Per-client thread that emits market updates every 3 seconds."""
    logging.info(f"Started streaming for client {sid} with symbols {symbols}")
    while True:
        try:
            with cache_lock:
                prices_snapshot = prices.copy()
                signals_snapshot = signal_cache.copy()

            results = []
            for symbol in symbols:
                if symbol in signals_snapshot:
                    signal = signals_snapshot[symbol]
                    current_price = prices_snapshot.get(symbol, 0)
                    if signal["signal"] == "BUY":
                        trend = "Bullish"
                        predicted = round(current_price * 1.01, 2)
                    elif signal["signal"] == "SELL":
                        trend = "Bearish"
                        predicted = round(current_price * 0.99, 2)
                    else:
                        trend = "Neutral"
                        predicted = current_price

                    results.append({
                        "symbol": symbol,
                        "current_price": current_price,
                        "predicted_price": predicted,
                        "trend": trend,
                        "risk_level": signal["risk_level"],
                        "trade_signal": signal
                    })
                else:
                    results.append({
                        "symbol": symbol,
                        "current_price": prices_snapshot.get(symbol, 0),
                        "predicted_price": prices_snapshot.get(symbol, 0),
                        "trend": "Neutral",
                        "risk_level": "MEDIUM",
                        "trade_signal": {
                            "signal": "HOLD",
                            "confidence": 0,
                            "risk_level": "MEDIUM",
                            "current_price": prices_snapshot.get(symbol, 0),
                            "indicators": {},
                            "levels": {}
                        }
                    })

            socketio.emit("market_update", results, room=sid)
            time.sleep(3)
        except Exception as e:
            logging.error(f"Error in stream_market for client {sid}: {e}")
            break

@socketio.on("connect")
def handle_connect():
    logging.info(f"Client connected: {request.sid}")

@socketio.on("disconnect")
def handle_disconnect():
    logging.info(f"Client disconnected: {request.sid}")

@socketio.on("start_stream")
def handle_start_stream(data):
    symbols = data.get("symbols", [])
    sid = request.sid
    logging.info(f"Client {sid} started stream for symbols: {symbols}")
    # Start a dedicated thread for this client
    thread = threading.Thread(target=stream_market, args=(symbols, sid), daemon=True)
    thread.start()

@socketio.on("get_signals")
def handle_get_signals(data):
    symbols = data.get("symbols", [])
    signals = {}
    with cache_lock:
        for symbol in symbols:
            if symbol in signal_cache:
                signals[symbol] = signal_cache[symbol]
    socketio.emit("signals_update", signals, room=request.sid)

@socketio.on("get_news_sentiment")
def handle_get_news_sentiment(data):
    symbols = data.get("symbols", [])
    if not symbols:
        return
    logging.info(f"Fetching news sentiment for: {symbols}")
    try:
        sentiment = get_news_sentiment(symbols)
        socketio.emit("news_sentiment_update", sentiment, room=request.sid)
    except Exception as e:
        logging.error(f"News sentiment error: {e}")
        socketio.emit("news_sentiment_update", {}, room=request.sid)

if __name__ == "__main__":
    logging.info("Starting WebSocket server with REAL data from yfinance")
    logging.info(f"Monitoring symbols: {list(prices.keys())}")
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)