"""
notifier.py — Telegram alert system for the trading bot.
"""

import requests
import logging
import config as cfg

logger = logging.getLogger("notifier")

BASE_URL = f"https://api.telegram.org/bot{cfg.TELEGRAM_BOT_TOKEN}"


def send_message(text: str) -> bool:
    """Send a plain-text message to the configured Telegram chat."""
    if not cfg.TELEGRAM_BOT_TOKEN or not cfg.TELEGRAM_CHAT_ID:
        logger.debug("Telegram not configured — skipping alert.")
        return False
    try:
        resp = requests.post(
            f"{BASE_URL}/sendMessage",
            json={"chat_id": cfg.TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"},
            timeout=5
        )
        return resp.status_code == 200
    except Exception as e:
        logger.warning(f"Telegram send failed: {e}")
        return False


def alert_signal(signal: int, symbol: str, price: float,
                 ema_fast: float, ema_slow: float, rsi: float):
    direction = "🟢 BULLISH" if signal == 1 else "🔴 BEARISH"
    msg = (
        f"<b>⚡ Signal Detected</b>\n"
        f"Direction : {direction}\n"
        f"Symbol    : {symbol}\n"
        f"Spot      : ₹{price:,.2f}\n"
        f"EMA {cfg.EMA_FAST}/{cfg.EMA_SLOW}: {ema_fast} / {ema_slow}\n"
        f"RSI({cfg.RSI_PERIOD})   : {rsi:.1f}"
    )
    send_message(msg)


def alert_entry(symbol: str, qty: int, premium: float,
                sl: float, target: float):
    send_message(
        f"<b>📥 Trade Entry</b>\n"
        f"Symbol : {symbol}\n"
        f"Action : {'SELL' if cfg.OPTION_TYPE == 'SELL' else 'BUY'}\n"
        f"Qty    : {qty}\n"
        f"Premium: ₹{premium:.2f}\n"
        f"SL     : ₹{sl:.2f}\n"
        f"Target : ₹{target:.2f}"
    )


def alert_exit(symbol: str, exit_price: float, reason: str, pnl: float):
    emoji = "✅" if pnl >= 0 else "❌"
    send_message(
        f"<b>{emoji} Trade Exit — {reason}</b>\n"
        f"Symbol    : {symbol}\n"
        f"Exit price: ₹{exit_price:.2f}\n"
        f"P&L       : ₹{pnl:,.0f}"
    )


def alert_daily_summary(trades: int, pnl: float):
    emoji = "📈" if pnl >= 0 else "📉"
    send_message(
        f"<b>{emoji} Daily Summary</b>\n"
        f"Trades today : {trades}\n"
        f"Net P&L      : ₹{pnl:,.0f}"
    )
