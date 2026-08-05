# ============================================================
#  config.py — Nifty Options Bot Configuration
# ============================================================

# --- Broker API (Zerodha Kite Connect) ----------------------
API_KEY      = "your_api_key_here"
API_SECRET   = "your_api_secret_here"
ACCESS_TOKEN = ""          # Generated fresh each session via login

# --- Fyers (alternative broker) -----------------------------
FYERS_APP_ID      = "your_fyers_app_id"
FYERS_ACCESS_TOKEN = ""

# --- Telegram Alerts ----------------------------------------
TELEGRAM_BOT_TOKEN = "your_telegram_bot_token"
TELEGRAM_CHAT_ID   = "your_chat_id"

# --- Trading Parameters -------------------------------------
UNDERLYING       = "NSE:NIFTY50-INDEX"
EXCHANGE         = "NFO"
LOT_SIZE         = 50          # Nifty lot size (1 lot = 50 units)
MAX_LOTS         = 2           # Max lots per trade
MAX_TRADES_DAY   = 2           # Max number of trades per day

# --- Strategy Parameters ------------------------------------
EMA_FAST         = 9
EMA_SLOW         = 21
RSI_PERIOD       = 14
RSI_OVERBOUGHT   = 65          # Avoid buying calls above this
RSI_OVERSOLD     = 35          # Avoid buying puts below this
ATR_PERIOD       = 14
ATR_SL_MULT      = 1.5         # Stop-loss = 1.5 × ATR

# --- Options Settings ---------------------------------------
OPTION_TYPE      = "SELL"      # "BUY" or "SELL" premium strategy
STRIKE_OFFSET    = 0           # 0 = ATM, 1 = 1 strike OTM, etc.
MIN_PREMIUM      = 50          # Skip strikes with premium < ₹50
SL_PCT           = 0.20        # Stop-loss at 20% of premium received
TARGET_PCT       = 0.50        # Target at 50% profit on premium

# --- Capital & Risk -----------------------------------------
CAPITAL          = 500_000     # ₹5 Lakh trading capital
RISK_PER_TRADE   = 0.02        # Risk 2% of capital per trade

# --- Schedule -----------------------------------------------
MARKET_OPEN      = "09:20"     # Start scanning 20 mins after open
MARKET_CLOSE     = "15:15"     # Exit all positions before close
SCAN_INTERVAL    = 60          # Seconds between signal checks

# --- Logging ------------------------------------------------
LOG_FILE         = "logs/bot.log"
TRADE_LOG_CSV    = "logs/trade_log.csv"
