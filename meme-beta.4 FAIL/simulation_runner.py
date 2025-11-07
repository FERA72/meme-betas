# simulation_runner.py
"""
SIMULATION RUNNER - RUNS SIMULATIONS ON NEW TOKENS FOR HOURS

This continuously:
1. Gets new prepool tokens from scanner
2. Runs simulations on them using ExecutionSimulator
3. Tracks outcomes (wins/losses)
4. Saves all data to database for training later

Run this for HOURS to collect training data!

USAGE:
    python simulation_runner.py --hours 4 --bankroll 50
"""

import asyncio  # Async event loop
import logging  # Logging
import sys  # System functions
from pathlib import Path  # File paths
from datetime import datetime, timezone, timedelta  # Time handling
from typing import Dict, List, Optional  # Type hints
import json  # JSON handling
from dotenv import load_dotenv  # Load .env
import os  # Environment variables

# Add project to path
sys.path.append(str(Path(__file__).parent))

# REPLACE ME: Import scanner (from beta.3.1)
# For now using placeholder
# from scanner.runner import ScannerRunner

# Import our modules
from sim_exec.simulator import ExecutionSimulator
from ml_agent.live_state import LiveStateManager
from db.client import create_db_client

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class SimulationRunner:
    """
    Runs simulations on new tokens for hours
    
    Flow:
    1. Scanner finds new tokens
    2. For each token:
       - Get live data (price, liquidity, etc)
       - Decide: Enter or not?
       - If enter: Simulate with ExecutionSimulator
       - Track position
       - Decide when to exit
       - Record outcome
    3. Save all data to DB for training
    """
    
    def __init__(self, bankroll: float = 50.0):
        """
        Initialize simulation runner
        
        Args:
            bankroll: Starting capital in USD
        """
        self.bankroll = bankroll
        self.available_capital = bankroll
        
        # Components
        self.simulator = ExecutionSimulator()
        self.state_manager = LiveStateManager()
        self.db = None
        
        # Positions (mint -> position_data)
        self.positions: Dict[str, Dict] = {}
        
        # Watching tokens (tokens we're tracking but not in yet)
        self.watching_tokens: set = set()
        
        # Stats
        self.total_trades = 0
        self.winning_trades = 0
        self.total_pnl_usd = 0.0
        self.simulation_start_time = None
        
        # Simulation data (for training)
        self.simulation_data: List[Dict] = []
        
        # Control
        self.running = False
    
    async def initialize(self):
        """Initialize all components"""
        load_dotenv()
        
        print("=" * 80)
        print("🔥 INITIALIZING SIMULATION RUNNER")
        print("=" * 80)
        print()
        
        # Connect to database
        print("📊 Connecting to database...")
        try:
            self.db = await create_db_client()
            print("✅ Database connected")
        except Exception as e:
            print(f"⚠️  Database connection failed: {e}")
            print("   Simulations will run but data won't be saved")
        
        print()
        print(f"💰 Bankroll: ${self.bankroll:.2f}")
        print(f"🎮 Execution Simulator: ENABLED (realistic fills)")
        print()
        print("=" * 80)
        print()
    
    async def run(self, hours: float = 4.0):
        """
        Run simulations for specified hours
        
        Args:
            hours: How many hours to run
        """
        await self.initialize()
        
        self.running = True
        self.simulation_start_time = datetime.now(timezone.utc)
        end_time = self.simulation_start_time + timedelta(hours=hours)
        
        print(f"🚀 STARTING SIMULATION")
        print(f"⏰ Duration: {hours} hours")
        print(f"🛑 Will stop at: {end_time.strftime('%H:%M:%S')}")
        print("=" * 80)
        print()
        
        try:
            # Main loop
            while self.running:
                current_time = datetime.now(timezone.utc)
                
                # Check if time's up
                if current_time >= end_time:
                    print(f"\n⏰ Time's up! Ran for {hours} hours")
                    break
                
                # Run simulation cycle
                await self._simulation_cycle()
                
                # Print stats every 5 minutes
                elapsed_min = (current_time - self.simulation_start_time).total_seconds() / 60
                if elapsed_min > 0 and int(elapsed_min) % 5 == 0:
                    self._print_stats()
                
                # Sleep a bit
                await asyncio.sleep(1)
                
        except KeyboardInterrupt:
            print("\n\n⏸️  Simulation stopped by user")
        finally:
            await self.shutdown()
    
    async def _simulation_cycle(self):
        """
        One cycle of simulation
        
        Steps:
        1. Get new tokens from scanner
        2. Update watching tokens
        3. Make entry decisions
        4. Update positions
        5. Make exit decisions
        """
        # STEP 1: Get new tokens
        # REPLACE ME: Integrate with scanner from beta.3.1
        # For now, placeholder that shows structure
        # new_tokens = await scanner.get_new_tokens()
        new_tokens = []  # Placeholder
        
        for token in new_tokens:
            mint = token['mint']
            if mint not in self.watching_tokens and mint not in self.positions:
                self.watching_tokens.add(mint)
                logger.info(f"👀 Watching new token: {mint[:8]}...")
        
        # STEP 2: Update states
        # REPLACE ME: Get live prices from WebSocket/API
        # For now using placeholder
        await self._update_live_states()
        
        # STEP 3: Entry decisions
        for mint in list(self.watching_tokens):
            if mint in self.positions:
                continue  # Already in position
            
            await self._check_entry(mint)
        
        # STEP 4: Exit decisions
        for mint in list(self.positions.keys()):
            await self._check_exit(mint)
    
    async def _update_live_states(self):
        """
        Update live market states
        
        REPLACE ME: Connect to real data source
        For now using placeholder
        """
        # This would connect to:
        # - WebSocket feeds (Birdeye, PumpFun)
        # - Database (for stored data)
        # - API calls
        pass
    
    async def _check_entry(self, mint: str):
        """
        Check if we should enter position on this token
        
        Args:
            mint: Token mint address
        """
        # Get current state
        state = self.state_manager.get_state(mint)
        if not state:
            return
        
        # Simple entry logic (REPLACE ME with ML agent decision)
        # For now: Enter on tokens with good momentum
        price_change = state.get('price_change_1min', 0)
        volume = state.get('volume_1min', 0)
        liquidity = state.get('liquidity_usd', 0)
        
        # Entry conditions
        should_enter = (
            price_change > 5 and  # Price up 5% in 1min
            volume > 1000 and     # At least $1k volume
            liquidity > 5000 and  # At least $5k liquidity
            len(self.positions) < 3  # Max 3 positions
        )
        
        if not should_enter:
            return
        
        # Calculate position size (20% of bankroll)
        position_size_usd = self.available_capital * 0.20
        
        # Check if we have capital
        if position_size_usd > self.available_capital:
            return
        
        # Simulate execution
        current_price = state['price_usd']
        result = self.simulator.simulate_buy(
            amount_usd=position_size_usd,
            current_price=current_price,
            liquidity_usd=liquidity,
            reserve_tokens=10000000,  # REPLACE ME: Get from state
            volatility=1.0
        )
        
        # Check if execution succeeded
        if not result.success():
            logger.warning(f"❌ Entry failed on {mint[:8]}: {result.reason}")
            return
        
        # Create position
        position = {
            'mint': mint,
            'entry_time': datetime.now(timezone.utc),
            'entry_price': result.actual_price,
            'entry_amount_usd': position_size_usd,
            'entry_tokens': result.tokens_received,
            'entry_fees_usd': result.fees_usd,
            'entry_state': state.copy(),
            'peak_price': result.actual_price,
            'peak_value_usd': position_size_usd,
            'current_price': result.actual_price,
            'current_value_usd': position_size_usd
        }
        
        self.positions[mint] = position
        self.available_capital -= position_size_usd
        
        logger.info(
            f"🟢 ENTERED {mint[:8]} @ ${result.actual_price:.8f} "
            f"(${position_size_usd:.2f}, slippage={result.slippage_pct:.2f}%)"
        )
    
    async def _check_exit(self, mint: str):
        """
        Check if we should exit position
        
        Args:
            mint: Token mint address
        """
        position = self.positions[mint]
        
        # Get current state
        state = self.state_manager.get_state(mint)
        if not state:
            return
        
        # Update position with current price
        current_price = state['price_usd']
        position['current_price'] = current_price
        position['current_value_usd'] = position['entry_tokens'] * current_price
        
        # Update peak
        if current_price > position['peak_price']:
            position['peak_price'] = current_price
            position['peak_value_usd'] = position['current_value_usd']
        
        # Calculate unrealized PnL
        unrealized_pnl_usd = position['current_value_usd'] - position['entry_amount_usd']
        unrealized_pnl_pct = (unrealized_pnl_usd / position['entry_amount_usd']) * 100
        
        # Exit conditions (REPLACE ME with ML agent decision)
        hold_duration_min = (datetime.now(timezone.utc) - position['entry_time']).total_seconds() / 60.0
        
        should_exit = (
            unrealized_pnl_pct >= 50 or       # Take profit at +50%
            unrealized_pnl_pct <= -30 or      # Stop loss at -30%
            hold_duration_min >= 30           # Exit after 30 minutes
        )
        
        if not should_exit:
            return
        
        # Simulate exit execution
        liquidity = state.get('liquidity_usd', 5000)
        result = self.simulator.simulate_sell(
            tokens_to_sell=position['entry_tokens'],
            current_price=current_price,
            liquidity_usd=liquidity,
            reserve_tokens=10000000,  # REPLACE ME
            volatility=1.0
        )
        
        # Check if execution succeeded
        if not result.success():
            logger.warning(f"❌ Exit failed on {mint[:8]}: {result.reason}")
            return
        
        # Calculate final PnL
        exit_value_usd = result.actual_amount_usd
        pnl_usd = exit_value_usd - position['entry_amount_usd']
        pnl_pct = (pnl_usd / position['entry_amount_usd']) * 100
        
        # Update capital
        self.available_capital += exit_value_usd
        
        # Update stats
        self.total_trades += 1
        if pnl_usd > 0:
            self.winning_trades += 1
        self.total_pnl_usd += pnl_usd
        
        logger.info(
            f"🔴 EXITED {mint[:8]} @ ${result.actual_price:.8f} "
            f"PnL: ${pnl_usd:+.2f} ({pnl_pct:+.1f}%) "
            f"Hold: {hold_duration_min:.1f}min"
        )
        
        # Save simulation data for training
        simulation_record = {
            'mint': mint,
            'entry_time': position['entry_time'].isoformat(),
            'exit_time': datetime.now(timezone.utc).isoformat(),
            'entry_price': position['entry_price'],
            'exit_price': result.actual_price,
            'entry_amount_usd': position['entry_amount_usd'],
            'exit_value_usd': exit_value_usd,
            'pnl_usd': pnl_usd,
            'pnl_pct': pnl_pct,
            'hold_duration_min': hold_duration_min,
            'entry_fees_usd': position['entry_fees_usd'],
            'exit_fees_usd': result.fees_usd,
            'entry_state': position['entry_state'],
            'exit_state': state
        }
        
        self.simulation_data.append(simulation_record)
        
        # Save to database
        if self.db:
            try:
                await self._save_simulation_record(simulation_record)
            except Exception as e:
                logger.error(f"Failed to save to DB: {e}")
        
        # Remove position
        del self.positions[mint]
    
    async def _save_simulation_record(self, record: Dict):
        """
        Save simulation record to database
        
        Args:
            record: Simulation record dict
        """
        # REPLACE ME: Implement database save
        # This should INSERT into a simulations table
        # WITHOUT deleting any existing data
        pass
    
    def _print_stats(self):
        """Print current statistics"""
        win_rate = (self.winning_trades / max(1, self.total_trades)) * 100
        avg_pnl = self.total_pnl_usd / max(1, self.total_trades)
        
        elapsed = datetime.now(timezone.utc) - self.simulation_start_time
        elapsed_min = elapsed.total_seconds() / 60.0
        
        print()
        print("=" * 80)
        print(f"📊 STATS (after {elapsed_min:.1f} minutes)")
        print("=" * 80)
        print(f"   💰 Bankroll: ${self.available_capital:.2f} (started ${self.bankroll:.2f})")
        print(f"   📈 Total PnL: ${self.total_pnl_usd:+.2f}")
        print(f"   🎯 Trades: {self.total_trades} ({self.winning_trades} wins)")
        print(f"   ✅ Win Rate: {win_rate:.1f}%")
        print(f"   📊 Avg PnL: ${avg_pnl:+.2f}")
        print(f"   🔥 Active Positions: {len(self.positions)}")
        print(f"   👀 Watching: {len(self.watching_tokens)} tokens")
        print(f"   💾 Simulation Records: {len(self.simulation_data)}")
        print("=" * 80)
        print()
    
    async def shutdown(self):
        """Shutdown and save data"""
        print()
        print("=" * 80)
        print("🛑 SHUTTING DOWN SIMULATION")
        print("=" * 80)
        print()
        
        self.running = False
        
        # Print final stats
        self._print_stats()
        
        # Save simulation data to file (backup)
        output_file = f"simulation_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(self.simulation_data, f, indent=2, default=str)
        
        print(f"💾 Saved {len(self.simulation_data)} simulation records to {output_file}")
        
        # Close database
        if self.db:
            await self.db.close()
            print("📊 Database closed")
        
        print()
        print("✅ Simulation complete! Use train_model.py to train on this data")
        print()


async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Run simulations on new tokens')
    parser.add_argument('--hours', type=float, default=4.0, help='Hours to run')
    parser.add_argument('--bankroll', type=float, default=50.0, help='Starting capital')
    args = parser.parse_args()
    
    runner = SimulationRunner(bankroll=args.bankroll)
    await runner.run(hours=args.hours)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nGoodbye! 👋")
