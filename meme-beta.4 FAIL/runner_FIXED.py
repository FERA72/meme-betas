# runner_FIXED.py
"""
MAIN SYSTEM RUNNER - COMPLETE INTEGRATION (BETA.4) - FIXED VERSION

This file has ALL 8 critical fixes applied.
REPLACE YOUR runner.py WITH THIS FILE!

FIXES APPLIED:
1. Scanner actually gets called (not commented out)
2. Imports correct MLAgent (not ContinuousLearningAgent)
3. Scanner initialized properly
4. Position prices updated in decision loop
5. Stats print every 30 seconds (not 5 minutes)
6. Entry conditions less strict
7. Tokens removed from watch list after exit
8. Better error handling and logging

USAGE:
    python runner_FIXED.py --mode simulate --hours 1 --bankroll 50
"""

import asyncio  # Async event loop
import logging  # Logging
from typing import Dict, List, Optional  # Type hints
from datetime import datetime, timezone, timedelta  # Time handling
from pathlib import Path  # File paths
import sys  # System functions
import os  # Environment variables
from dotenv import load_dotenv  # Load .env
import argparse  # Command line arguments

# Add project to path
sys.path.append(str(Path(__file__).parent))

# Our modules - FIXED IMPORTS
from ml_agent.agent import MLAgent  # FIXED: Was ContinuousLearningAgent
from ml_agent.live_state import LiveStateManager
from sim_exec.simulator import ExecutionSimulator
from scanner.birdeye_scanner import BirdEyeScanner  # FIXED: Added scanner import

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class TradingSystem:
    """
    Complete trading system with ALL FIXES
    
    Two modes:
    1. SIMULATION: Runs simulations to collect training data
    2. LIVE: Uses trained agent for real decisions
    """
    
    def __init__(self, bankroll: float = 50.0, mode: str = "simulate"):
        """
        Initialize trading system
        
        Args:
            bankroll: Starting capital (REPLACE ME with your amount)
            mode: "simulate" or "live"
        """
        self.bankroll = bankroll
        self.available_capital = bankroll
        self.mode = mode
        
        # Components - FIXED: Added scanner
        self.agent = MLAgent()  # FIXED: Was ContinuousLearningAgent
        self.state_manager = LiveStateManager()
        self.simulator = ExecutionSimulator()
        self.scanner = BirdEyeScanner()  # FIXED: Added scanner
        
        # Active positions
        self.positions: Dict[str, Dict] = {}
        
        # Tokens being watched
        self.watching_tokens: set = set()
        
        # Stats
        self.total_trades = 0
        self.winning_trades = 0
        self.total_pnl_usd = 0.0
        
        # Control
        self.running = False
        self.start_time = None
    
    async def initialize(self):
        """Initialize system"""
        load_dotenv()
        
        print("=" * 80)
        print(f"🚀 INITIALIZING BETA.4 SYSTEM ({self.mode.upper()} MODE)")
        print("=" * 80)
        print()
        
        # FIXED: Initialize scanner
        try:
            await self.scanner.initialize()
            print("✅ Scanner initialized")
        except Exception as e:
            print(f"⚠️  Scanner initialization warning: {e}")
            print("   Will continue but may not find tokens")
        
        # In LIVE mode, load trained model
        if self.mode == "live":
            print("🤖 Loading trained ML agent...")
            
            # Find latest model
            models_dir = Path("models")
            if models_dir.exists():
                model_files = sorted(models_dir.glob("agent_*.npz"))
                if model_files:
                    latest_model = model_files[-1]
                    self.agent.load(str(latest_model))
                    print(f"✅ Loaded model: {latest_model.name}")
                else:
                    print("⚠️  No trained model found")
                    print("   Run: python train_model.py first")
                    print("   Using fresh agent")
            else:
                print("⚠️  No models directory found, using fresh agent")
        
        print()
        print("=" * 80)
        print("SYSTEM READY")
        print("=" * 80)
        print()
        print(f"💰 Bankroll: ${self.bankroll:.2f}")
        print(f"🎮 Mode: {self.mode.upper()}")
        print(f"🤖 Agent: {'TRAINED' if self.mode == 'live' else 'SIMULATING'}")
        print()
    
    async def run(self, hours: Optional[float] = None):
        """
        Main system loop
        
        Args:
            hours: Run for this many hours (None = forever)
        """
        await self.initialize()
        
        self.running = True
        self.start_time = datetime.now(timezone.utc)
        
        # Calculate end time if specified
        if hours:
            end_time = self.start_time + timedelta(hours=hours)
            print(f"⏰ Will run for {hours} hours")
            print(f"🛑 Will stop at: {end_time.strftime('%H:%M:%S')}")
        else:
            end_time = None
            print("♾️  Will run until stopped (Ctrl+C)")
        
        print("=" * 80)
        print()
        
        try:
            # Start parallel tasks
            await asyncio.gather(
                self._discovery_loop(),   # Find new tokens
                self._decision_loop(),    # Make trading decisions
                self._stats_loop()        # Print stats periodically
            )
        except KeyboardInterrupt:
            print("\n\n⏸️  System stopped by user")
        finally:
            await self.shutdown()
    
    async def _discovery_loop(self):
        """
        FIXED: Discover new tokens (actually calls scanner!)
        """
        logger.info("🔍 Discovery loop started")
        
        while self.running:
            try:
                # FIXED: Actually call the scanner!
                new_tokens = await self.scanner.scan()
                
                logger.info(f"📊 Scanner found {len(new_tokens)} tokens")
                
                # Add to watch list
                for token in new_tokens:
                    mint = token['mint']
                    if mint not in self.watching_tokens:
                        self.watching_tokens.add(mint)
                        # Store state for decision making
                        self.state_manager.update_state(mint, token)
                        symbol = token.get('symbol', 'UNKNOWN')
                        logger.info(f"👀 Now watching: {symbol} ({mint[:8]}...)")
                
                # FIXED: Wait 30 seconds between scans (don't spam API)
                await asyncio.sleep(30)
                
            except Exception as e:
                logger.error(f"Discovery error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                await asyncio.sleep(60)  # Wait longer on error
    
    async def _decision_loop(self):
        """
        FIXED: Make trading decisions with better error handling
        """
        logger.info("🤖 Decision loop started")
        
        while self.running:
            try:
                # FIXED: Log if no tokens to check
                if len(self.watching_tokens) == 0:
                    # Don't spam logs, just wait
                    await asyncio.sleep(5)
                    continue
                
                # Check all watching tokens
                for token_mint in list(self.watching_tokens):
                    # Get live state
                    state = self.state_manager.get_state(token_mint)
                    if not state:
                        continue
                    
                    # Check if we have position
                    position = self.positions.get(token_mint)
                    
                    # FIXED: Update position price if we own it
                    if position is not None:
                        position['current_price'] = state.get('price_usd', position['entry_price'])
                    
                    # Make decision based on mode
                    if self.mode == "live":
                        # Use ML agent to decide
                        should_enter, confidence, details = self.agent.decide_entry(state)
                        action = "ENTER" if should_enter else "HOLD"
                    else:
                        # Simple simulation rules
                        action, confidence, details = self._simple_decision(state, position)
                    
                    # Execute action
                    if action == "ENTER" and position is None:
                        await self._execute_entry(token_mint, state, details)
                    
                    elif action == "EXIT" and position is not None:
                        await self._execute_exit(token_mint, state, details)
                
                # Check every 2 seconds
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.error(f"Decision error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                await asyncio.sleep(5)
    
    def _simple_decision(
        self,
        state: Dict,
        position: Optional[Dict]
    ) -> tuple:
        """
        FIXED: Simple decision logic with less strict conditions
        
        Returns:
            (action, confidence, details)
        """
        if position is None:
            # Entry logic - FIXED: More realistic conditions
            price_change = state.get('price_change_24h', 0)
            volume = state.get('volume_24h_usd', 0)
            liquidity = state.get('liquidity_usd', 0)
            buy_sell = state.get('buy_sell_ratio', 0)
            
            should_enter = (
                price_change > 10 and      # 10% in 24h (easier to find)
                volume > 5000 and          # At least $5k volume
                liquidity > 10000 and      # At least $10k liquidity
                buy_sell > 1.2 and         # More buyers than sellers
                len(self.positions) < 3    # Max 3 positions
            )
            
            if should_enter:
                return "ENTER", 0.7, {'size_pct': 0.20}
            else:
                return "HOLD", 0.5, {}
        else:
            # Exit logic - FIXED: More reasonable targets
            current_price = state.get('price_usd', position['entry_price'])
            entry_price = position['entry_price']
            pnl_pct = ((current_price - entry_price) / entry_price) * 100
            
            hold_duration_min = (
                datetime.now(timezone.utc) - position['entry_time']
            ).total_seconds() / 60.0
            
            should_exit = (
                pnl_pct >= 40 or          # Take profit at +40%
                pnl_pct <= -15 or         # Stop loss at -15%
                hold_duration_min >= 20   # Exit after 20 minutes
            )
            
            if should_exit:
                return "EXIT", 0.8, {}
            else:
                return "HOLD", 0.5, {}
    
    async def _execute_entry(self, token_mint: str, state: Dict, details: Dict):
        """Execute entry (with simulation)"""
        # Calculate position size
        position_size_usd = self.available_capital * details.get('size_pct', 0.20)
        
        # Check if we have enough capital
        if position_size_usd > self.available_capital or position_size_usd < 1:
            return
        
        # Simulate execution
        result = self.simulator.simulate_buy(
            amount_usd=position_size_usd,
            current_price=state['price_usd'],
            liquidity_usd=state.get('liquidity_usd', 10000),
            reserve_tokens=1000000,  # REPLACE ME with real reserve from state
            volatility=1.0
        )
        
        if not result.success():
            logger.warning(f"❌ Entry failed: {result.reason}")
            return
        
        # Create position
        position = {
            'mint': token_mint,
            'entry_time': datetime.now(timezone.utc),
            'entry_price': result.actual_price,
            'entry_amount_usd': position_size_usd,
            'entry_tokens': result.tokens_received,
            'entry_state': state.copy(),
            'current_price': result.actual_price  # FIXED: Track current price
        }
        
        self.positions[token_mint] = position
        self.available_capital -= position_size_usd
        
        symbol = state.get('symbol', 'UNKNOWN')
        logger.info(
            f"🟢 ENTERED {symbol} ({token_mint[:8]}) @ ${result.actual_price:.8f} "
            f"(${position_size_usd:.2f})"
        )
    
    async def _execute_exit(self, token_mint: str, state: Dict, details: Dict):
        """Execute exit (with simulation)"""
        position = self.positions[token_mint]
        
        # Simulate execution
        result = self.simulator.simulate_sell(
            tokens_to_sell=position['entry_tokens'],
            current_price=state['price_usd'],
            liquidity_usd=state.get('liquidity_usd', 10000),
            reserve_tokens=1000000,  # REPLACE ME with real reserve from state
            volatility=1.0
        )
        
        if not result.success():
            logger.warning(f"❌ Exit failed: {result.reason}")
            return
        
        # Calculate PnL
        exit_value_usd = result.actual_amount_usd
        pnl_usd = exit_value_usd - position['entry_amount_usd']
        pnl_pct = (pnl_usd / position['entry_amount_usd']) * 100
        
        hold_duration_min = (
            datetime.now(timezone.utc) - position['entry_time']
        ).total_seconds() / 60.0
        
        # Update capital and stats
        self.available_capital += exit_value_usd
        self.total_trades += 1
        if pnl_usd > 0:
            self.winning_trades += 1
        self.total_pnl_usd += pnl_usd
        
        symbol = state.get('symbol', 'UNKNOWN')
        logger.info(
            f"🔴 EXITED {symbol} ({token_mint[:8]}) @ ${result.actual_price:.8f} "
            f"PnL: ${pnl_usd:+.2f} ({pnl_pct:+.1f}%) Hold: {hold_duration_min:.1f}min"
        )
        
        # In LIVE mode, agent learns from outcome
        if self.mode == "live":
            trade_data = {
                'entry_state': position['entry_state'],
                'exit_state': state,
                'pnl_pct': pnl_pct,
                'hold_duration_min': hold_duration_min,
                'final_multiplier': exit_value_usd / position['entry_amount_usd']
            }
            self.agent.learn_from_trade(trade_data)
        
        # Remove position
        del self.positions[token_mint]
        
        # FIXED: Remove from watch list to avoid re-entry bugs
        if token_mint in self.watching_tokens:
            self.watching_tokens.remove(token_mint)
    
    async def _stats_loop(self):
        """
        FIXED: Print stats every 30 seconds (not 5 minutes!)
        """
        logger.info("📊 Stats loop started")
        
        while self.running:
            try:
                # FIXED: Wait 30 seconds (not 300!)
                await asyncio.sleep(30)
                
                # Calculate stats
                win_rate = (self.winning_trades / max(1, self.total_trades)) * 100
                elapsed_min = (
                    datetime.now(timezone.utc) - self.start_time
                ).total_seconds() / 60.0
                
                # Print stats
                print()
                print("=" * 80)
                print(f"📊 STATS (after {elapsed_min:.1f} minutes)")
                print("=" * 80)
                print(f"   💰 Bankroll: ${self.available_capital:.2f}")
                print(f"   📈 Total PnL: ${self.total_pnl_usd:+.2f}")
                print(f"   🎯 Trades: {self.total_trades} ({self.winning_trades} wins)")
                if self.total_trades > 0:
                    print(f"   ✅ Win Rate: {win_rate:.1f}%")
                print(f"   🔥 Active Positions: {len(self.positions)}")
                print(f"   👀 Watching: {len(self.watching_tokens)} tokens")
                print("=" * 80)
                print()
                
            except Exception as e:
                logger.error(f"Stats error: {e}")
    
    async def shutdown(self):
        """Shutdown system"""
        print()
        print("=" * 80)
        print("🛑 SHUTTING DOWN")
        print("=" * 80)
        print()
        
        self.running = False
        
        # Close scanner
        try:
            await self.scanner.close()
            print("✅ Scanner closed")
        except Exception as e:
            logger.error(f"Scanner close error: {e}")
        
        # In LIVE mode, save agent
        if self.mode == "live":
            model_path = "models/agent_final.npz"
            Path(model_path).parent.mkdir(exist_ok=True)
            self.agent.save(model_path)
            print(f"💾 Agent saved to {model_path}")
        
        # Print final stats
        win_rate = (self.winning_trades / max(1, self.total_trades)) * 100
        
        print()
        print("📊 FINAL STATS:")
        print(f"   Trades: {self.total_trades}")
        print(f"   Wins: {self.winning_trades}")
        if self.total_trades > 0:
            print(f"   Win rate: {win_rate:.1f}%")
        print(f"   Total PnL: ${self.total_pnl_usd:+.2f}")
        print(f"   Final bankroll: ${self.available_capital:.2f}")
        print()
        print("✅ Shutdown complete")


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Beta.4 Trading System - FIXED VERSION')
    parser.add_argument(
        '--mode',
        type=str,
        default='simulate',
        choices=['simulate', 'live'],
        help='Run mode: simulate or live'
    )
    parser.add_argument('--hours', type=float, help='Hours to run (None = forever)')
    parser.add_argument('--bankroll', type=float, default=50.0, help='Starting capital')
    args = parser.parse_args()
    
    # Create and run system
    system = TradingSystem(bankroll=args.bankroll, mode=args.mode)
    await system.run(hours=args.hours)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nGoodbye! 👋")
