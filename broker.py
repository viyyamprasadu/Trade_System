"""
broker.py — Zerodha Kite Connect broker interface
Handles login, data fetching, and order placement.
"""

import logging
import pandas as pd
from datetime import datetime, date
from kiteconnect import KiteConnect, KiteTicker
import config as cfg

logger = logging.getLogger("broker")


# ── Login / Session ──────────────────────────────────────────────────────────

def get_kite() -> KiteConnect:
    """Return an authenticated KiteConnect instance."""
    kite = KiteConnect(api_key=cfg.API_KEY)
    if cfg.ACCESS_TOKEN:
        kite.set_access_token(cfg.ACCESS_TOKEN)
    else:
        raise RuntimeError(
            "ACCESS_TOKEN not set in config.py. "
            "Run generate_token.py first to authenticate."
        )
    return kite


# ── Market Data ───────────────────────────────────────────────────────────────

def get_historical(kite: KiteConnect,
                   instrument_token: int,
                   interval: str = "5minute",
                   days: int = 10) -> pd.DataFrame:
    """
    Fetch OHLCV historical candles.

    Parameters
    ----------
    interval : "minute", "5minute", "15minute", "60minute", "day"
    days     : how many calendar days back to fetch
    """
    from datetime import timedelta
    to_date   = datetime.now()
    from_date = to_date - timedelta(days=days)

    records = kite.historical_data(
        instrument_token=instrument_token,
        from_date=from_date,
        to_date=to_date,
        interval=interval
    )
    df = pd.DataFrame(records)
    df.rename(columns={"date": "timestamp"}, inplace=True)
    df.set_index("timestamp", inplace=True)
    return df[["open", "high", "low", "close", "volume"]]


def get_nifty_spot(kite: KiteConnect) -> float:
    """Return the current Nifty 50 spot price."""
    quote = kite.quote(cfg.UNDERLYING)
    return quote[cfg.UNDERLYING]["last_price"]


def get_option_chain(kite: KiteConnect, expiry: date) -> pd.DataFrame:
    """
    Return all Nifty option instruments for a given expiry
    as a DataFrame with columns: tradingsymbol, strike, option_type,
    instrument_token, last_price.
    """
    instruments = kite.instruments("NFO")
    df = pd.DataFrame(instruments)
    df = df[
        (df["name"] == "NIFTY") &
        (df["expiry"] == pd.Timestamp(expiry).date()) &
        (df["instrument_type"].isin(["CE", "PE"]))
    ].copy()
    return df[["tradingsymbol", "strike", "instrument_type",
               "instrument_token", "lot_size"]].reset_index(drop=True)


def get_atm_strike(spot: float, step: int = 50) -> int:
    """Round spot to the nearest Nifty strike (multiples of 50)."""
    return int(round(spot / step) * step)


def get_option_ltp(kite: KiteConnect, tradingsymbol: str) -> float:
    """Fetch the last traded price of a specific option contract."""
    key = f"NFO:{tradingsymbol}"
    quote = kite.quote(key)
    return quote[key]["last_price"]


# ── Order Placement ───────────────────────────────────────────────────────────

def place_order(kite: KiteConnect,
                tradingsymbol: str,
                transaction_type: str,
                quantity: int,
                order_type: str = "MARKET",
                price: float = 0.0,
                tag: str = "nifty_bot") -> str:
    """
    Place an NFO order.

    transaction_type : "BUY" or "SELL"
    order_type       : "MARKET" or "LIMIT"
    Returns the order ID string.
    """
    params = {
        "tradingsymbol":    tradingsymbol,
        "exchange":         cfg.EXCHANGE,
        "transaction_type": transaction_type,
        "quantity":         quantity,
        "order_type":       order_type,
        "product":          kite.PRODUCT_MIS,   # Intraday margin
        "validity":         kite.VALIDITY_DAY,
        "tag":              tag,
    }
    if order_type == "LIMIT":
        params["price"] = price

    order_id = kite.place_order(variety=kite.VARIETY_REGULAR, **params)
    logger.info(f"Order placed | {transaction_type} {tradingsymbol} "
                f"qty={quantity} | order_id={order_id}")
    return str(order_id)


def cancel_order(kite: KiteConnect, order_id: str) -> None:
    kite.cancel_order(variety=KiteConnect.VARIETY_REGULAR, order_id=order_id)
    logger.info(f"Order cancelled | order_id={order_id}")


def get_positions(kite: KiteConnect) -> list[dict]:
    """Return current day's open positions."""
    pos = kite.positions()
    return [p for p in pos["day"] if p["quantity"] != 0]
