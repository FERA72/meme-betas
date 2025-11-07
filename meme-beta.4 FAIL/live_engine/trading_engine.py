# live_engine/trading_engine.py
"""
TRADING ENGINE V2 - IMPROVED

Changes from V1:
- PRE-SELL TESTING: Test exit before entry (avoid honeypots)
- NO FORCED ENTRY: Agent makes ALL decisions (learns properly)
- Track rejections: Agent learns from tokens it didn't enter
- Better position tracking
"""

import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timezone, timedelta
import logging
import random
import json
from pathlib import Path
import os
from sim_exec.simulator import ExecutionSimulator
from live_engine.price_fetcher import PriceFetcher

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TradingEngine:
    """
    Trading engine with improved decision making
    """
    
    def __init__(self, bankroll: float, mode: str, database):
        self.bankroll = bankroll
        self.available_capital = bankroll
        self.initial_bankroll = bankroll
        self.mode = mode
        self.database = database

        # Positions: mint -> position_data
        self.positions: Dict[str, Dict] = {}

        # Watching tokens
        self.watching_tokens: Dict[str, Dict] = {}

        # Token states (for price tracking)
        self.token_states: Dict[str, Dict] = {}

        # Closed trades
        self.closed_trades: List[Dict] = []

        # Stats
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_pnl = 0.0

        # Components
        from ml_agent.agent import MLAgent
        self.agent = MLAgent()
        self.simulator = ExecutionSimulator()
        self.dashboard = None
        self.price_fetcher = PriceFetcher()
        
        # Cooldown tracking
        self.recent_failures: Dict[str, datetime] = {}
        self.failed_trade_cooldown = timedelta(minutes=15)

        # Save trades to file
        self.trades_file = Path("simulation_trades.jsonl")

        logger.info(f"🤖 ML Agent initialized ({'BOOTSTRAP' if self.agent.bootstrap_mode else 'AI'} mode)")
        logger.info("✅ Pre-sell testing ENABLED")
        logger.info("✅ Forced entry DISABLED (agent makes all decisions)")

    async def initialize(self):
        pass

    def set_agent(self, agent):
        self.agent = agent

    def set_dashboard(self, dashboard):
        self.dashboard = dashboard

    def _save_trade_to_file(self, trade_data: Dict):
        """Always save trades to file as backup"""
        try:
            record = dict(trade_data)
            executed_at = record.get('executed_at')
            if isinstance(executed_at, datetime):
                record['executed_at'] = executed_at.isoformat()
            record['saved_at'] = datetime.now(timezone.utc).isoformat()

            with open(self.trades_file, 'a') as f:
                f.write(json.dumps(record, default=str) + "\n")
        except Exception as e:
            logger.error(f"Failed to save to file: {e}")

    def _is_on_cooldown(self, mint: str) -> bool:
        """Return True if a mint is currently on the post-loss cooldown"""
        failure_ts = self.recent_failures.get(mint)
        if not failure_ts:
            return False

        elapsed = datetime.now(timezone.utc) - failure_ts
        if elapsed >= self.failed_trade_cooldown:
            self.recent_failures.pop(mint, None)
            return False

        return True

    async def add_token(self, token: Dict):
        """Add token to watching list"""
        mint = token['mint']
        
        if self._is_on_cooldown(mint):
            return

        if mint not in self.watching_tokens and mint not in self.positions:
            self.watching_tokens[mint] = token

            # Initialize price state
            self.token_states[mint] = {
                'entry_price': token.get('price_usd', 0.00001),
                'current_price': token.get('price_usd', 0.00001),
                'trend': random.choice([1, 1, 1, -1]),
                'volatility': random.uniform(0.02, 0.08),
                'last_update': datetime.now(timezone.utc)
            }

            logger.info(f"👀 Watching {token.get('symbol', mint[:8])}")

    async def process_decisions(self):
        """Main decision loop"""
        # Update prices
        await self._fetch_real_prices()

        # Check entries
        for mint in list(self.watching_tokens.keys()):
            if mint in self.positions:
                continue
            await self._check_entry(mint)

        # Check exits
        for mint in list(self.positions.keys()):
            await self._check_exit(mint)

    async def _check_entry(self, mint: str):
        """
        Check if we should enter - V2 IMPROVED
        
        Changes:
        1. AGENT MAKES ALL DECISIONS (no forced entry)
        2. PRE-SELL TESTING (test exit before entry)
        3. TRACK REJECTIONS (agent learns from these too)
        """
        token = self.watching_tokens.get(mint)
        if not token:
            return

        symbol = token.get('symbol', mint[:8])

        # Check cooldown
        if self._is_on_cooldown(mint):
            return

        # Check capacity
        if len(self.positions) >= 3:
            return
        if self.available_capital < 1.5:
            return

        # Update token state
        token['current_price'] = self.token_states[mint]['current_price']
        self._enrich_token_metrics(token)

        # === AGENT DECISION (NO FORCED ENTRY!) ===
        should_enter, confidence, details = self.agent.decide_entry(token)
        details = details or {}

        mode_str = "BOOTSTRAP" if self.agent.bootstrap_mode else "AI"

        if not should_enter:
            # NEW: Track rejection for learning
            features = self.agent._extract_features(token)
            self.agent.track_rejection(token, features)
            
            logger.debug(f"❌ [{mode_str}] REJECTED {symbol}: confidence {confidence:.2f}")
            return

        # === PRE-SELL TEST (NEW!) ===
        current_price = self.token_states[mint]['current_price']
        liquidity = token.get('liquidity_usd', 10000)
        
        # Calculate how many tokens we'd get
        position_size_pct = details.get('position_size_pct', 0.20)
        position_size = self.available_capital * position_size_pct
        position_size = min(position_size, 2.5)
        
        if position_size < 1.5:
            return
        
        # Estimate tokens received
        estimated_tokens = position_size / current_price
        
        # Test if we can SELL these tokens
        presell_result = self.simulator.simulate_sell(
            tokens_to_sell=estimated_tokens,
            current_price=current_price,
            liquidity_usd=liquidity,
            reserve_tokens=1000000000,
            volatility=1.0
        )
        
        if not presell_result.success():
            logger.warning(f"⚠️  PRE-SELL FAILED for {symbol}: {presell_result.reason}")
            return
        
        # Check impact
        impact_pct = abs(presell_result.slippage_pct)
        if impact_pct > 0.6:  # Max 0.6% impact
            logger.warning(f"⚠️  PRE-SELL impact too high for {symbol}: {impact_pct:.2f}%")
            return
        
        logger.info(f"✅ PRE-SELL test passed for {symbol} (impact: {impact_pct:.2f}%)")

        # === SIMULATE BUY ===
        result = self.simulator.simulate_buy(
            amount_usd=position_size,
            current_price=current_price,
            liquidity_usd=liquidity,
            reserve_tokens=1000000000,
            volatility=1.0
        )

        if not result.success():
            logger.warning(f"❌ Buy simulation failed for {symbol}: {result.reason}")
            return

        # === CREATE POSITION ===
        position = {
            'mint': mint,
            'symbol': token.get('symbol', 'UNKNOWN'),
            'entry_time': datetime.now(timezone.utc),
            'entry_price': result.actual_price,
            'entry_amount_usd': position_size,
            'tokens': result.tokens_received,
            'peak_price': result.actual_price,
            'peak_value': position_size,
            'token_data': token
        }

        self.positions[mint] = position
        self.available_capital -= position_size

        # Log entry
        predicted_info = ""
        if 'predicted_outcome' in details:
            predicted_info = f" | Predicted: {details['predicted_outcome']} ({details.get('predicted_multiplier', 0):.2f}x)"

        logger.info(
            f"🟢 [{mode_str}] ENTERED {position['symbol']} @ ${result.actual_price:.8f} "
            f"(${position_size:.2f}) Conf: {confidence:.2f}{predicted_info}"
        )

        # Save trade
        trade_data = {
            'mint': mint,
            'symbol': position['symbol'],
            'action': 'BUY',
            'executed_at': position['entry_time'],
            'amount_usd': position_size,
            'price': result.actual_price,
            'tokens': result.tokens_received,
            'confidence': confidence,
            'source': token.get('source'),
            'pair_address': token.get('pair_address')
        }

        self._save_trade_to_file(trade_data)

        if self.database:
            try:
                await self.database.save_trade(trade_data)
            except Exception as e:
                logger.error(f"DB save error: {e}")

    def _enrich_token_metrics(self, token: Dict) -> None:
        """Fill missing metrics"""
        volume_24h = token.get('volume_24h_usd')
        volume_6h = token.get('volume_6h_usd')
        volume_1h = token.get('volume_1h_usd')

        if (volume_1h is None or volume_1h <= 0):
            if volume_6h and volume_6h > 0:
                token['volume_1h_usd'] = volume_6h / 6.0
            elif volume_24h and volume_24h > 0:
                token['volume_1h_usd'] = volume_24h / 24.0

        if (volume_6h is None or volume_6h <= 0) and volume_24h and volume_24h > 0:
            token['volume_6h_usd'] = volume_24h / 4.0

        if token.get('price_change_1h') is None:
            price_change_6h = token.get('price_change_6h')
            price_change_24h = token.get('price_change_24h')
            if price_change_6h is not None:
                token['price_change_1h'] = price_change_6h / 6.0
            elif price_change_24h is not None:
                token['price_change_1h'] = price_change_24h / 24.0

    async def _check_exit(self, mint: str):
        """Check if we should exit position"""
        position = self.positions[mint]

        # Get current price
        state = self.token_states.get(mint)
        if not state:
            return

        current_price = state['current_price']
        current_value = position['tokens'] * current_price

        # Update peak
        if current_value > position['peak_value']:
            position['peak_price'] = current_price
            position['peak_value'] = current_value

        # Calculate PnL
        pnl_usd = current_value - position['entry_amount_usd']
        pnl_pct = (pnl_usd / position['entry_amount_usd']) * 100

        hold_time = (datetime.now(timezone.utc) - position['entry_time']).total_seconds() / 60

        # Update position
        position['current_price'] = current_price
        position['current_pnl_pct'] = pnl_pct
        position['hold_time'] = hold_time

        # Get token state
        token = self.watching_tokens.get(mint) or position.get('token_data', {})
        token['current_price'] = current_price

        # === AGENT DECISION ===
        should_exit, reason, details = self.agent.decide_exit(token, position)

        if not should_exit:
            return

        # === SIMULATE SELL ===
        result = self.simulator.simulate_sell(
            tokens_to_sell=position['tokens'],
            current_price=current_price,
            liquidity_usd=token.get('liquidity_usd', 10000),
            reserve_tokens=1000000000,
            volatility=1.0
        )

        if not result.success():
            logger.warning(f"❌ Exit simulation failed for {position['symbol']}: {result.reason}")
            return

        # Calculate final PnL
        exit_value = result.actual_amount_usd
        final_pnl = exit_value - position['entry_amount_usd']
        final_pnl_pct = (final_pnl / position['entry_amount_usd']) * 100

        # Update stats
        self.available_capital += exit_value
        self.total_trades += 1
        self.total_pnl += final_pnl

        if final_pnl > 0:
            self.winning_trades += 1
            self.recent_failures.pop(mint, None)
        else:
            self.losing_trades += 1
            self.recent_failures[mint] = datetime.now(timezone.utc)
            self.watching_tokens.pop(mint, None)
            self.token_states.pop(mint, None)

        # Create trade record
        trade = {
            'mint': mint,
            'symbol': position['symbol'],
            'entry_time': position['entry_time'],
            'exit_time': datetime.now(timezone.utc),
            'entry_price': position['entry_price'],
            'exit_price': result.actual_price,
            'pnl_usd': final_pnl,
            'pnl_pct': final_pnl_pct,
            'hold_minutes': hold_time,
            'reason': reason
        }

        self.closed_trades.append(trade)

        # Log exit
        emoji = "✅" if final_pnl > 0 else "❌"
        mode_str = "BOOTSTRAP" if self.agent.bootstrap_mode else "AI"

        logger.info(
            f"{emoji} [{mode_str}] EXITED {position['symbol']} @ ${result.actual_price:.8f} "
            f"PnL: ${final_pnl:+.2f} ({final_pnl_pct:+.1f}%) [{reason}]"
        )

        # === AGENT LEARNS ===
        final_multiplier = result.actual_price / position['entry_price']

        trade_outcome = {
            'entry_state': position.get('token_data', {}),
            'exit_state': token,
            'entry_price': position['entry_price'],
            'exit_price': result.actual_price,
            'pnl_usd': final_pnl,
            'pnl_pct': final_pnl_pct,
            'final_multiplier': final_multiplier,
            'hold_time': hold_time,
            'exit_reason': reason
        }

        self.agent.learn_from_trade(trade_outcome)

        # Save trade
        trade_data = {
            'mint': mint,
            'symbol': position['symbol'],
            'action': 'SELL',
            'executed_at': trade['exit_time'],
            'amount_usd': exit_value,
            'price': result.actual_price,
            'pnl_usd': final_pnl,
            'pnl_pct': final_pnl_pct,
            'entry_price': position['entry_price'],
            'exit_price': result.actual_price,
            'hold_minutes': hold_time,
            'reason': reason,
            'source': position['token_data'].get('source') if position.get('token_data') else None,
            'pair_address': position['token_data'].get('pair_address') if position.get('token_data') else None
        }

        self._save_trade_to_file(trade_data)

        if self.database:
            try:
                await self.database.save_trade(trade_data)
            except Exception as e:
                logger.error(f"DB save error: {e}")

        # Auto-save agent
        self._maybe_save_agent()
        
        # Remove position
        del self.positions[mint]
    
    def _maybe_save_agent(self):
        """Auto-save ML agent every 10 trades"""
        if self.total_trades > 0 and self.total_trades % 10 == 0:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            model_path = Path(f"models/agent_autosave_{timestamp}.npz")
            model_path.parent.mkdir(exist_ok=True)
            
            try:
                self.agent.save(str(model_path))
                logger.info(f"💾 Auto-saved agent after {self.total_trades} trades")
            except Exception as e:
                logger.error(f"Auto-save failed: {e}")

    async def _fetch_real_prices(self):
        """Fetch REAL prices from DexScreener"""
        now = datetime.now(timezone.utc)
        
        all_mints = set(self.token_states.keys())
        if not all_mints:
            return
        
        for mint in all_mints:
            state = self.token_states[mint]
            
            # Rate limit: Update every 2 seconds
            elapsed = (now - state['last_update']).total_seconds()
            if elapsed < 2:
                continue
            
            try:
                # Get fallback price
                token_data = self.watching_tokens.get(mint) or \
                    self.positions.get(mint, {}).get('token_data', {})
                fallback_price = state.get('current_price') or \
                    token_data.get('price_usd') or 0.00001
                
                # Fetch real price
                price = await self.price_fetcher.get_price(mint, fallback=fallback_price, token_data=token_data)
                
                if price and price > 0:
                    state['current_price'] = price
                    state['last_update'] = now
                    
                    # Track momentum
                    if 'previous_price' in state:
                        price_change = ((price - state['previous_price']) / state['previous_price']) * 100
                        state['price_change_1sec'] = price_change
                    
                    state['previous_price'] = price
                    
            except Exception as e:
                logger.error(f"Error fetching price for {mint[:8]}: {e}")

    async def update_positions(self):
        """Additional updates if needed"""
        pass

    def get_stats(self):
        """Get current statistics"""
        win_rate = (self.winning_trades / max(1, self.total_trades)) * 100

        position_value = 0.0
        unrealized_pnl = 0.0

        for mint, pos in self.positions.items():
            state = self.token_states.get(mint)
            current_price = state.get('current_price', pos['entry_price']) if state else pos['entry_price']
            current_value = pos['tokens'] * current_price
            position_value += current_value
            unrealized_pnl += current_value - pos['entry_amount_usd']

        cash = self.available_capital
        equity = cash + position_value
        realized_pnl = self.total_pnl
        total_pnl = realized_pnl + unrealized_pnl

        return {
            'cash': cash,
            'position_value': position_value,
            'equity': equity,
            'bankroll': equity,
            'total_pnl': total_pnl,
            'realized_pnl': realized_pnl,
            'unrealized_pnl': unrealized_pnl,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'win_rate': win_rate,
            'active_positions': len(self.positions)
        }

    def get_positions(self):
        """Get current positions"""
        result = []
        now = datetime.now(timezone.utc)

        for mint, pos in self.positions.items():
            state = self.token_states.get(mint)
            if not state:
                continue

            current_price = state['current_price']
            current_value = pos['tokens'] * current_price
            pnl_usd = current_value - pos['entry_amount_usd']
            pnl_pct = (pnl_usd / pos['entry_amount_usd']) * 100
            hold_time = (now - pos['entry_time']).total_seconds() / 60

            result.append({
                'symbol': pos['symbol'],
                'pnl_usd': pnl_usd,
                'pnl_pct': pnl_pct,
                'hold_minutes': hold_time,
                'amount_usd': pos['entry_amount_usd']
            })

        return result

    def get_recent_trades(self, limit=None):
        """Get closed trades"""
        if limit is None:
            return self.closed_trades
        else:
            return self.closed_trades[-limit:]
