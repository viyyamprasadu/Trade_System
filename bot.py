"""
bot.py — Main Nifty Options Trading Bot loop.

Run:
    python bot.py

Requirements:
    pip install kiteconnect pandas numpy requests schedule
"""

import time
import logging
import schedule
import csv
import os
from datetime import datetime, date

import config as cfg
import indicators as ind
import broker
import notifier
from risk_manager import RiskManager

# ── Logging setup ─────────────────────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-14s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(cfg.LOG_FILE),
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger("bot")

# ── State ─────────────────────────────────────────────────────────────────────
risk   = RiskManager()
kite   = None      # Initialised at startup
INSTRUMENT_TOKEN = None   # Nifty 50 futures/index token (fetched at startup)


# ── Helpers ───────────────────────────────────────────────────────────────────

def log_trade(row: dict):
    """Append a trade record to the CSV log."""
    file_exists = os.path.isfile(cfg.TRADE_LOG_CSV)
    with open(cfg.TRADE_LOG_CSV, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def get_next_expiry() -> date:
    """Return the date of the next Thursday (weekly expiry)."""
    today = date.today()
    days_ahead = 3 - today.weekday()   # Thursday = 3
    if days_ahead <= 0:
        days_ahead += 7
    return today + __import__("datetime").timedelta(days=days_ahead)


def within_trading_hours() -> bool:
    now = datetime.now().strftime("%H:%M")
    return cfg.MARKET_OPEN <= now < cfg.MARKET_CLOSE


def time_to_close() -> bool:
    now = datetime.now().strftime("%H:%M")
    return now >= cfg.MARKET_CLOSE


# ── Core strategy logic ───────────────────────────────────────────────────────

def run_strategy():
    if not within_trading_hours():
        logger.debug("Outside market hours — skipping scan.")
        return

    # ── 1. Fetch candle data ──────────────────────────────────────────────────
    try:
        df = broker.get_historical(kite, INSTRUMENT_TOKEN,
                                   interval="5minute", days=5)
    except Exception as e:
        logger.error(f"Failed to fetch historical data: {e}")
        return

    # ── 2. Compute signals ────────────────────────────────────────────────────
    df = ind.compute_signals(df, cfg)
    latest = ind.get_latest_signal(df)
    signal = latest["signal"]

    logger.info(f"Scan | close={latest['close']} EMA{cfg.EMA_FAST}={latest['ema_fast']} "
                f"EMA{cfg.EMA_SLOW}={latest['ema_slow']} RSI={latest['rsi']:.1f} signal={signal}")

    # ── 3. Monitor open positions ─────────────────────────────────────────────
    for sym in list(risk.open_positions.keys()):
        try:
            ltp = broker.get_option_ltp(kite, sym)
        except Exception as e:
            logger.warning(f"Could not fetch LTP for {sym}: {e}")
            continue

        exit_reason = risk.check_exit(sym, ltp)
        if exit_reason:
            logger.info(f"Exiting {sym} at ₹{ltp} — {exit_reason}")
            pos = risk.open_positions[sym]
            transaction = "BUY" if cfg.OPTION_TYPE == "SELL" else "SELL"
            try:
                broker.place_order(kite, sym, transaction, pos["qty"])
            except Exception as e:
                logger.error(f"Exit order failed for {sym}: {e}")
                continue
            pnl = risk.close_position(sym, ltp)
            notifier.alert_exit(sym, ltp, exit_reason, pnl)
            log_trade({
                "date": date.today(), "symbol": sym,
                "action": "EXIT", "exit_reason": exit_reason,
                "price": ltp, "pnl": round(pnl, 2)
            })

    # ── 4. New trade entry ────────────────────────────────────────────────────
    if signal == 0:
        return   # No crossover — nothing to do

    ok, reason = risk.can_trade()
    if not ok:
        logger.info(f"Trade skipped: {reason}")
        return

    spot   = latest["close"]
    expiry = get_next_expiry()

    try:
        chain = broker.get_option_chain(kite, expiry)
    except Exception as e:
        logger.error(f"Failed to fetch option chain: {e}")
        return

    atm  = broker.get_atm_strike(spot)
    otype = "CE" if signal == 1 else "PE"   # sell call on bull, sell put on bear

    # Pick ATM or offset strike
    target_strike = atm + (cfg.STRIKE_OFFSET * 50 * (1 if signal == 1 else -1))
    row = chain[(chain["strike"] == target_strike) &
                (chain["instrument_type"] == otype)]
    if row.empty:
        logger.warning(f"No option found: strike={target_strike} type={otype}")
        return

    tradingsymbol = row.iloc[0]["tradingsymbol"]

    try:
        premium = broker.get_option_ltp(kite, tradingsymbol)
    except Exception as e:
        logger.error(f"Could not fetch premium for {tradingsymbol}: {e}")
        return

    if premium < cfg.MIN_PREMIUM:
        logger.info(f"Premium ₹{premium} < min ₹{cfg.MIN_PREMIUM} — skipping.")
        return

    lots = risk.calculate_lots(premium)
    if lots == 0:
        logger.warning("Calculated 0 lots — check capital/risk settings.")
        return

    qty = lots * cfg.LOT_SIZE
    transaction = "SELL" if cfg.OPTION_TYPE == "SELL" else "BUY"

    try:
        order_id = broker.place_order(kite, tradingsymbol, transaction, qty)
    except Exception as e:
        logger.error(f"Order placement failed: {e}")
        return

    notifier.alert_signal(signal, tradingsymbol, spot,
                          latest["ema_fast"], latest["ema_slow"], latest["rsi"])

    position = risk.register_entry(tradingsymbol, premium, signal, lots)
    notifier.alert_entry(tradingsymbol, qty, premium,
                         position["sl"], position["target"])

    log_trade({
        "date":   date.today(),
        "symbol": tradingsymbol,
        "action": transaction,
        "signal": signal,
        "lots":   lots,
        "qty":    qty,
        "premium": premium,
        "sl":     position["sl"],
        "target": position["target"],
        "order_id": order_id,
        "pnl": ""
    })


def square_off_all():
    """Force-close all positions at end of day."""
    logger.info("End-of-day square-off triggered.")
    for sym, pos in list(risk.open_positions.items()):
        try:
            ltp = broker.get_option_ltp(kite, sym)
            transaction = "BUY" if cfg.OPTION_TYPE == "SELL" else "SELL"
            broker.place_order(kite, sym, transaction, pos["qty"])
            pnl = risk.close_position(sym, ltp)
            notifier.alert_exit(sym, ltp, "EOD_SQUAREOFF", pnl)
        except Exception as e:
            logger.error(f"Square-off failed for {sym}: {e}")

    notifier.alert_daily_summary(risk.trades_today, risk.daily_pnl)
    logger.info(f"Day complete | trades={risk.trades_today} "
                f"P&L=₹{risk.daily_pnl:,.0f}")
    risk.reset_daily()


# ── Startup ───────────────────────────────────────────────────────────────────

def startup():
    global kite, INSTRUMENT_TOKEN
    logger.info("=" * 60)
    logger.info("Nifty Options Bot starting up...")
    kite = broker.get_kite()

    # Fetch instrument token for Nifty 50 index (used for OHLCV history)
    instruments = kite.instruments("NSE")
    nifty = next((i for i in instruments if i["tradingsymbol"] == "NIFTY 50"), None)
    if nifty is None:
        raise RuntimeError("Could not find NIFTY 50 instrument token.")
    INSTRUMENT_TOKEN = nifty["instrument_token"]
    logger.info(f"Nifty 50 token: {INSTRUMENT_TOKEN}")

    risk.reset_daily()
    logger.info("Startup complete. Scheduling jobs...")

    schedule.every(cfg.SCAN_INTERVAL).seconds.do(run_strategy)
    schedule.every().day.at(cfg.MARKET_CLOSE).do(square_off_all)

    logger.info(f"Scanning every {cfg.SCAN_INTERVAL}s | "
                f"Market hours: {cfg.MARKET_OPEN}–{cfg.MARKET_CLOSE}")
    notifier.send_message("🤖 Nifty Options Bot <b>started</b>.")


# ── Main loop ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    startup()
    while True:
        schedule.run_pending()
        time.sleep(1)
