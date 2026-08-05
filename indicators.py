"""
indicators.py — Technical indicators for Nifty Options Bot
All functions accept a pandas DataFrame with OHLCV columns.
"""

import pandas as pd
import numpy as np


def ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=period, adjust=False).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index (Wilder's smoothing)."""
    delta = series.diff()
    gain  = delta.clip(lower=0)
    loss  = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range."""
    high  = df["high"]
    low   = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low  - prev_close).abs()
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def compute_signals(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """
    Add signal columns to the OHLCV dataframe.

    Columns added:
        ema_fast, ema_slow, rsi, atr,
        signal  (1=bullish, -1=bearish, 0=no trade)
    """
    df = df.copy()
    df["ema_fast"] = ema(df["close"], cfg.EMA_FAST)
    df["ema_slow"] = ema(df["close"], cfg.EMA_SLOW)
    df["rsi"]      = rsi(df["close"], cfg.RSI_PERIOD)
    df["atr"]      = atr(df, cfg.ATR_PERIOD)

    # Crossover detection
    df["cross_up"]   = (df["ema_fast"] > df["ema_slow"]) & \
                       (df["ema_fast"].shift(1) <= df["ema_slow"].shift(1))
    df["cross_down"] = (df["ema_fast"] < df["ema_slow"]) & \
                       (df["ema_fast"].shift(1) >= df["ema_slow"].shift(1))

    # Raw signals
    bullish = df["cross_up"]  & (df["rsi"] < cfg.RSI_OVERBOUGHT)
    bearish = df["cross_down"] & (df["rsi"] > cfg.RSI_OVERSOLD)

    df["signal"] = 0
    df.loc[bullish, "signal"] =  1
    df.loc[bearish, "signal"] = -1

    return df


def get_latest_signal(df: pd.DataFrame) -> dict:
    """Return the latest bar's signal summary."""
    row = df.iloc[-1]
    return {
        "signal":   int(row["signal"]),
        "ema_fast": round(row["ema_fast"], 2),
        "ema_slow": round(row["ema_slow"], 2),
        "rsi":      round(row["rsi"], 2),
        "atr":      round(row["atr"], 2),
        "close":    round(row["close"], 2),
    }
