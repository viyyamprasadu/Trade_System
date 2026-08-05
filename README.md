# Nifty Options Trading Bot 🤖

A production-ready Python trading bot for **Nifty weekly options** using the
**EMA Crossover + RSI Filter** strategy with automated order execution via
Zerodha Kite Connect.

---

## Strategy Overview

| Parameter        | Value                          |
|-----------------|-------------------------------|
| Market           | NSE — Nifty 50 weekly options |
| Signal           | EMA 9/21 crossover            |
| Filter           | RSI(14) — avoid extremes      |
| Position type    | SELL ATM options (premium)    |
| Stop-loss        | 20% of premium received       |
| Target           | 50% profit on premium         |
| Max trades/day   | 2                             |
| Timeframe        | 5-minute candles              |

**Buy signals (bullish):** EMA9 crosses above EMA21 AND RSI < 65 → Sell CE (call)  
**Sell signals (bearish):** EMA9 crosses below EMA21 AND RSI > 35 → Sell PE (put)

---

## File Structure

```
nifty_options_bot/
├── config.py           ← All settings (API keys, strategy params)
├── bot.py              ← Main bot loop — run this
├── broker.py           ← Zerodha Kite Connect interface
├── indicators.py       ← EMA, RSI, ATR calculations
├── risk_manager.py     ← Position sizing, SL, daily limits
├── notifier.py         ← Telegram alerts
├── generate_token.py   ← One-time daily login helper
└── logs/
    ├── bot.log         ← Runtime log
    └── trade_log.csv   ← Trade history
```

---

## Setup

### 1. Install dependencies
```bash
pip install kiteconnect pandas numpy requests schedule
```

### 2. Zerodha Kite Connect
1. Go to https://developers.kite.trade and create an app
2. Note your **API Key** and **API Secret**
3. Set the redirect URL to `https://127.0.0.1`

### 3. Configure
Edit `config.py`:
```python
API_KEY    = "your_api_key"
API_SECRET = "your_api_secret"
CAPITAL    = 500_000   # Your trading capital in ₹
```

### 4. Set up Telegram alerts (optional)
1. Create a bot via @BotFather on Telegram
2. Get your chat ID via @userinfobot
3. Add to `config.py`:
```python
TELEGRAM_BOT_TOKEN = "your_token"
TELEGRAM_CHAT_ID   = "your_chat_id"
```

### 5. Daily startup (run every trading day before 9:20 AM)
```bash
python generate_token.py   # Login and save access token
python bot.py              # Start the bot
```

---

## Risk Warning ⚠️

- **Test on paper trading first** — Zerodha offers a sandbox/paper mode
- Never risk money you cannot afford to lose
- Options selling carries **unlimited risk** without proper hedging
- This bot is educational — verify all logic before live trading
- Past performance does not guarantee future results

---

## Customisation Tips

| Goal                          | Change in config.py          |
|------------------------------|------------------------------|
| Faster signals               | EMA_FAST=5, EMA_SLOW=13      |
| More conservative entries    | RSI_OVERBOUGHT=60, RSI_OVERSOLD=40 |
| Buy options instead of sell  | OPTION_TYPE = "BUY"          |
| OTM strikes                  | STRIKE_OFFSET = 1 or 2       |
| 15-minute timeframe          | Change in broker.get_historical() call |
| Higher risk per trade        | RISK_PER_TRADE = 0.03        |
