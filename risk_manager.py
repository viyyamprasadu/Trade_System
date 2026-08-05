"""
risk_manager.py — Position sizing, stop-loss and daily limits.
"""

import logging
import config as cfg

logger = logging.getLogger("risk_manager")


class RiskManager:
    def __init__(self):
        self.trades_today   = 0
        self.daily_pnl      = 0.0
        self.open_positions = {}   # symbol → {entry_price, sl, target, qty}

    # ── Daily limits ─────────────────────────────────────────────────────────

    def can_trade(self) -> tuple[bool, str]:
        """Check whether a new trade is permitted."""
        if self.trades_today >= cfg.MAX_TRADES_DAY:
            return False, f"Max daily trades ({cfg.MAX_TRADES_DAY}) reached."
        if self.daily_pnl <= -(cfg.CAPITAL * 0.02):
            return False, "Daily loss limit (2% capital) hit. Trading halted."
        return True, "OK"

    # ── Position sizing ───────────────────────────────────────────────────────

    def calculate_lots(self, premium: float) -> int:
        """
        Calculate how many lots to trade.
        Risk per trade = cfg.RISK_PER_TRADE × capital.
        Risk on a SELL = premium × SL_PCT × lot_size × lots.
        """
        max_risk  = cfg.CAPITAL * cfg.RISK_PER_TRADE
        risk_1lot = premium * cfg.SL_PCT * cfg.LOT_SIZE
        if risk_1lot <= 0:
            return 0
        lots = int(max_risk / risk_1lot)
        return min(lots, cfg.MAX_LOTS)

    # ── Entry registration ────────────────────────────────────────────────────

    def register_entry(self,
                       symbol: str,
                       entry_price: float,
                       signal: int,
                       lots: int) -> dict:
        """
        Record a new position and compute SL / target levels.

        For SELL strategy:
            SL     = entry_price × (1 + SL_PCT)   — buy back at a loss
            Target = entry_price × (1 - TARGET_PCT) — buy back at profit
        """
        qty = lots * cfg.LOT_SIZE
        if cfg.OPTION_TYPE == "SELL":
            sl     = round(entry_price * (1 + cfg.SL_PCT), 2)
            target = round(entry_price * (1 - cfg.TARGET_PCT), 2)
        else:  # BUY
            sl     = round(entry_price * (1 - cfg.SL_PCT), 2)
            target = round(entry_price * (1 + cfg.TARGET_PCT), 2)

        position = {
            "symbol":       symbol,
            "entry_price":  entry_price,
            "sl":           sl,
            "target":       target,
            "qty":          qty,
            "signal":       signal,
        }
        self.open_positions[symbol] = position
        self.trades_today += 1
        logger.info(f"Registered position | {symbol} | entry={entry_price} "
                    f"SL={sl} target={target} qty={qty}")
        return position

    # ── Exit logic ────────────────────────────────────────────────────────────

    def check_exit(self, symbol: str, ltp: float) -> str | None:
        """
        Return exit reason string if the position should be closed,
        else None.
        """
        pos = self.open_positions.get(symbol)
        if not pos:
            return None

        if cfg.OPTION_TYPE == "SELL":
            if ltp >= pos["sl"]:
                return "STOP_LOSS"
            if ltp <= pos["target"]:
                return "TARGET_HIT"
        else:
            if ltp <= pos["sl"]:
                return "STOP_LOSS"
            if ltp >= pos["target"]:
                return "TARGET_HIT"
        return None

    def close_position(self, symbol: str, exit_price: float) -> float:
        """Record exit and return realised P&L."""
        pos = self.open_positions.pop(symbol, None)
        if not pos:
            return 0.0
        if cfg.OPTION_TYPE == "SELL":
            pnl = (pos["entry_price"] - exit_price) * pos["qty"]
        else:
            pnl = (exit_price - pos["entry_price"]) * pos["qty"]
        self.daily_pnl += pnl
        logger.info(f"Position closed | {symbol} | exit={exit_price} "
                    f"P&L=₹{pnl:,.0f} | daily_pnl=₹{self.daily_pnl:,.0f}")
        return pnl

    def reset_daily(self):
        """Call this at the start of each trading day."""
        self.trades_today = 0
        self.daily_pnl    = 0.0
        self.open_positions.clear()
        logger.info("Daily risk counters reset.")
