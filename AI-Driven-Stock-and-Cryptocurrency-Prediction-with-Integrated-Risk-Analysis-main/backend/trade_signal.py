import pandas as pd
import numpy as np
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class TradeSignalGenerator:
    def __init__(self):
        self.signal_history = {}

    def _to_scalar(self, value):
        """Convert a pandas Series (single element) to a scalar, otherwise return the value unchanged."""
        if hasattr(value, 'item'):
            return value.item()
        return value

    def generate_signal(self, symbol, data):
        """
        Generate trading signal based on technical indicators.
        Always returns stop_loss and take_profit (never None).
        """
        try:
            if data.empty or len(data) < 20:
                raise ValueError(f"Insufficient data for {symbol}: {len(data)} rows (need at least 20)")

            # Drop leading NaNs to ensure clean calculations
            data = data.dropna().copy()
            if len(data) < 20:
                raise ValueError(f"After dropping NaNs, insufficient data: {len(data)} rows")

            # Current price (scalar)
            current_price = self._to_scalar(data["Close"].iloc[-1])

            # --- SMA 20 & 50 ---
            sma_20 = data["Close"].rolling(window=20, min_periods=10).mean()
            sma_50 = data["Close"].rolling(window=50, min_periods=25).mean()

            sma_20_last = self._to_scalar(sma_20.iloc[-1])
            sma_20_val = sma_20_last if not pd.isna(sma_20_last) else current_price

            sma_50_last = self._to_scalar(sma_50.iloc[-1])
            sma_50_val = sma_50_last if not pd.isna(sma_50_last) else current_price

            # --- RSI (14-day) ---
            delta = data["Close"].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14, min_periods=7).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14, min_periods=7).mean()
            rs = gain / loss
            last_rs = self._to_scalar(rs.iloc[-1])
            if pd.isna(last_rs) or last_rs == 0:
                rsi = 50.0
            else:
                rsi = 100 - (100 / (1 + last_rs))

            # --- Volume ratio ---
            volume_avg_series = data["Volume"].rolling(window=20, min_periods=10).mean()
            volume_avg_last = self._to_scalar(volume_avg_series.iloc[-1])
            volume_avg = volume_avg_last if not pd.isna(volume_avg_last) else 1.0
            volume_current = self._to_scalar(data["Volume"].iloc[-1])
            volume_ratio = volume_current / volume_avg if volume_avg > 0 else 1.0

            # --- MACD ---
            exp1 = data["Close"].ewm(span=12, adjust=False).mean()
            exp2 = data["Close"].ewm(span=26, adjust=False).mean()
            macd = exp1 - exp2
            signal_line = macd.ewm(span=9, adjust=False).mean()

            macd_val = self._to_scalar(macd.iloc[-1]) if not macd.empty else 0.0
            signal_val = self._to_scalar(signal_line.iloc[-1]) if not signal_line.empty else 0.0

            # --- Bollinger Bands ---
            bb_upper = data["Close"].rolling(window=20).mean() + (data["Close"].rolling(window=20).std() * 2)
            bb_lower = data["Close"].rolling(window=20).mean() - (data["Close"].rolling(window=20).std() * 2)

            bb_upper_last = self._to_scalar(bb_upper.iloc[-1]) if not bb_upper.empty else current_price * 1.1
            bb_upper_val = bb_upper_last if not pd.isna(bb_upper_last) else current_price * 1.1

            bb_lower_last = self._to_scalar(bb_lower.iloc[-1]) if not bb_lower.empty else current_price * 0.9
            bb_lower_val = bb_lower_last if not pd.isna(bb_lower_last) else current_price * 0.9

            denominator = bb_upper_val - bb_lower_val
            bb_position = (current_price - bb_lower_val) / denominator if denominator != 0 else 0.5

            # --- Signal logic ---
            signal = "HOLD"
            confidence = 50
            risk_level = "MEDIUM"

            # SMA cross / position
            if current_price > sma_20_val and sma_20_val > sma_50_val:
                signal = "BUY"
                confidence += 25
            elif current_price < sma_20_val and sma_20_val < sma_50_val:
                signal = "SELL"
                confidence += 25

            # RSI extremes
            if rsi < 30:
                signal = "BUY"
                confidence += 20
                risk_level = "LOW"
            elif rsi > 70:
                signal = "SELL"
                confidence += 20
                risk_level = "LOW"
            else:
                confidence -= 10

            # Volume confirmation
            if volume_ratio > 1.5 and signal != "HOLD":
                confidence += 15
                risk_level = "LOW"
            elif volume_ratio < 0.7:
                confidence -= 10
                risk_level = "HIGH"

            # MACD alignment
            if macd_val > signal_val and signal == "BUY":
                confidence += 15
            elif macd_val < signal_val and signal == "SELL":
                confidence += 15
            else:
                confidence -= 10

            # Bollinger position
            if bb_position < 0.2:
                signal = "BUY"
                confidence += 15
                risk_level = "LOW"
            elif bb_position > 0.8:
                signal = "SELL"
                confidence += 15
                risk_level = "LOW"

            confidence = max(0, min(100, confidence))

            # --- Stop Loss & Take Profit ---
            if signal == "BUY":
                stop_loss = current_price * 0.95      # 5% stop
                take_profit = current_price * 1.10    # 10% target
            elif signal == "SELL":
                stop_loss = current_price * 1.05      # 5% stop (for short)
                take_profit = current_price * 0.90    # 10% target
            else:   # HOLD – provide neutral bands (e.g., 2% each way)
                stop_loss = current_price * 0.98
                take_profit = current_price * 1.02

            # Ensure they are never None/zero
            stop_loss = max(stop_loss, 0.01)   # avoid zero
            take_profit = max(take_profit, 0.01)

            return {
                "signal": signal,
                "confidence": round(confidence),
                "risk_level": risk_level,
                "current_price": round(current_price, 2),
                "indicators": {
                    "rsi": round(rsi, 2),
                    "volume_ratio": round(volume_ratio, 2),
                    "sma_20": round(sma_20_val, 2),
                    "sma_50": round(sma_50_val, 2),
                    "macd": round(macd_val, 4),
                    "bb_position": round(bb_position, 2)
                },
                "levels": {
                    "stop_loss": round(stop_loss, 2),
                    "take_profit": round(take_profit, 2)
                },
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            logging.error(f"Error generating signal for {symbol}: {e}")
            # Fallback signal with current price only (if data exists)
            current_price = self._to_scalar(data["Close"].iloc[-1]) if not data.empty else 0.0
            return {
                "signal": "HOLD",
                "confidence": 0,
                "risk_level": "HIGH",
                "current_price": round(current_price, 2),
                "indicators": {},
                "levels": {
                    "stop_loss": round(current_price * 0.98, 2) if current_price else 0.01,
                    "take_profit": round(current_price * 1.02, 2) if current_price else 0.01
                },
                "timestamp": datetime.now().isoformat()
            }