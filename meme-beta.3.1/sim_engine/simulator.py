"""
BASIC SIMULATOR - Live Trading Simulation Engine

This is a SIMPLIFIED simulator for testing models.
It processes data tick-by-tick and makes decisions in real-time.

IMPORTANT: This only uses data available at decision time (no future data).

Full simulator implementation coming in next version.
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

import time
from datetime import datetime, timedelta
from typing import Dict, List, Any
import pandas as pd

# Our modules
from model_core.imitation import ImitationLearner
from safety.exit_logic import SafetyManager, Position
from explainability.logger import DecisionLogger


class BasicSimulator:
    """
    Basic simulation engine for testing models.
    
    Processes historical data as if it were live.
    """
    
    def __init__(
        self,
        model: ImitationLearner,
        initial_bankroll: float = 10000.0,
        update_interval: int = 60  # seconds
    ):
        """
        Initialize simulator.
        
        Args:
            model: Trained model to use
            initial_bankroll: Starting capital
            update_interval: Seconds between updates
        """
        self.model = model
        self.bankroll = initial_bankroll
        self.starting_bankroll = initial_bankroll
        self.update_interval = update_interval
        
        # Components
        self.safety = SafetyManager()
        self.logger = DecisionLogger()
        
        # State
        self.positions: Dict[str, Position] = {}  # {mint: Position}
        self.trades: List[Dict] = []
        self.current_time = None
        
        print(f"🎮 Simulator initialized")
        print(f"   Starting bankroll: ${self.bankroll:,.2f}")
        print(f"   Update interval: {self.update_interval}s")
    
    def run(
        self,
        historical_data: pd.DataFrame,
        start_time: datetime = None,
        end_time: datetime = None
    ):
        """
        Run simulation on historical data.
        
        Args:
            historical_data: DataFrame with features over time
            start_time: Start of simulation (None = from beginning)
            end_time: End of simulation (None = to end)
        """
        print(f"\n🚀 Starting simulation...")
        print("=" * 60)
        
        # Filter data by time range
        if start_time:
            historical_data = historical_data[historical_data['timestamp'] >= start_time]
        if end_time:
            historical_data = historical_data[historical_data['timestamp'] <= end_time]
        
        # Sort by time
        historical_data = historical_data.sort_values('timestamp').reset_index(drop=True)
        
        print(f"Simulating from {historical_data['timestamp'].min()} to {historical_data['timestamp'].max()}")
        print(f"Total data points: {len(historical_data)}")
        
        # Process each timestep
        for idx, row in historical_data.iterrows():
            self.current_time = row['timestamp']
            
            # Process this timestep
            self._process_timestep(row)
            
            # Print progress
            if idx % 100 == 0:
                print(f"Progress: {idx}/{len(historical_data)} | Bankroll: ${self.bankroll:,.2f} | Positions: {len(self.positions)}")
        
        # Final summary
        self._print_summary()
    
    def _process_timestep(self, data: pd.Series):
        """Process a single timestep."""
        
        mint = data.get('mint')
        price = data.get('price', 0)
        
        # Check exits first
        self._check_exits(mint, price, data)
        
        # Make decision if not in position
        if mint not in self.positions:
            self._make_decision(mint, price, data)
    
    def _make_decision(self, mint: str, price: float, data: pd.Series):
        """Make trading decision."""
        
        # Convert data to features dict
        features = data.to_dict()
        
        # Get model prediction
        action, confidence = self.model.predict(features)
        
        # Action: 0=BUY, 1=HOLD, 2=SELL
        action_names = ['BUY', 'HOLD', 'SELL']
        action_name = action_names[action]
        
        # Only act if confident enough
        min_confidence = 0.70
        
        if action == 0 and confidence >= min_confidence:  # BUY
            # Calculate position size
            position_size = self.safety.calculate_position_size(self.bankroll)
            
            # Check if we have enough capital
            if position_size <= self.bankroll:
                # Open position
                num_tokens = position_size / price
                
                position = Position(
                    mint=mint,
                    entry_price=price,
                    entry_time=self.current_time,
                    size_usd=position_size,
                    size_tokens=num_tokens
                )
                
                self.positions[mint] = position
                self.bankroll -= position_size
                
                # Log decision
                self.logger.log_buy(
                    mint=mint,
                    confidence=confidence,
                    features=features,
                    feature_importance=self.model.feature_importance,
                    price=price,
                    position_size=position_size
                )
                
                print(f"[{self.current_time}] 💰 BUY {mint[:8]}... at ${price:.8f} | Size: ${position_size:.2f}")
        
        elif action == 2 and mint in self.positions:  # SELL
            # Exit position
            self._exit_position(mint, price, "Model decision")
    
    def _check_exits(self, mint: str, price: float, data: pd.Series):
        """Check if any positions should be exited."""
        
        if mint not in self.positions:
            return
        
        position = self.positions[mint]
        
        # Convert data to market_data dict
        market_data = data.to_dict()
        
        # Check safety exits
        should_exit, reason, message = self.safety.check_exit(
            position,
            price,
            self.current_time,
            market_data
        )
        
        if should_exit:
            self._exit_position(mint, price, message, reason.value if reason else None)
    
    def _exit_position(self, mint: str, price: float, reason: str, exit_type: str = None):
        """Exit a position."""
        
        position = self.positions.get(mint)
        if not position:
            return
        
        # Calculate PnL
        exit_value = position.size_tokens * price
        pnl_usd = exit_value - position.size_usd
        pnl_pct = pnl_usd / position.size_usd if position.size_usd > 0 else 0
        
        # Update bankroll
        self.bankroll += exit_value
        
        # Record trade
        hold_time = position.get_hold_time(self.current_time)
        
        trade = {
            'mint': mint,
            'entry_price': position.entry_price,
            'exit_price': price,
            'entry_time': position.entry_time,
            'exit_time': self.current_time,
            'hold_time_minutes': hold_time,
            'pnl_usd': pnl_usd,
            'pnl_pct': pnl_pct,
            'exit_reason': reason
        }
        
        self.trades.append(trade)
        
        # Log exit
        self.logger.log_exit(
            mint=mint,
            reason=exit_type or "manual",
            pnl=pnl_usd,
            pnl_pct=pnl_pct,
            entry_price=position.entry_price,
            exit_price=price,
            hold_time=hold_time
        )
        
        # Remove position
        del self.positions[mint]
        
        symbol = "🟢" if pnl_usd > 0 else "🔴"
        print(f"[{self.current_time}] {symbol} SELL {mint[:8]}... at ${price:.8f} | PnL: ${pnl_usd:+.2f} ({pnl_pct*100:+.2f}%) | {reason}")
    
    def _print_summary(self):
        """Print simulation summary."""
        
        print("\n" + "=" * 60)
        print("📊 SIMULATION SUMMARY")
        print("=" * 60)
        
        total_pnl = self.bankroll - self.starting_bankroll
        total_pnl_pct = total_pnl / self.starting_bankroll if self.starting_bankroll > 0 else 0
        
        print(f"\n💰 Financial Results:")
        print(f"   Starting Bankroll: ${self.starting_bankroll:,.2f}")
        print(f"   Ending Bankroll: ${self.bankroll:,.2f}")
        print(f"   Net PnL: ${total_pnl:+,.2f} ({total_pnl_pct*100:+.2f}%)")
        
        if self.trades:
            wins = [t for t in self.trades if t['pnl_usd'] > 0]
            losses = [t for t in self.trades if t['pnl_usd'] <= 0]
            
            print(f"\n📈 Trade Statistics:")
            print(f"   Total Trades: {len(self.trades)}")
            print(f"   Wins: {len(wins)} ({len(wins)/len(self.trades)*100:.1f}%)")
            print(f"   Losses: {len(losses)} ({len(losses)/len(self.trades)*100:.1f}%)")
            
            if wins:
                avg_win = sum(t['pnl_usd'] for t in wins) / len(wins)
                print(f"   Avg Win: ${avg_win:.2f}")
            
            if losses:
                avg_loss = sum(t['pnl_usd'] for t in losses) / len(losses)
                print(f"   Avg Loss: ${avg_loss:.2f}")
            
            # Best and worst trades
            best_trade = max(self.trades, key=lambda t: t['pnl_usd'])
            worst_trade = min(self.trades, key=lambda t: t['pnl_usd'])
            
            print(f"\n🏆 Best Trade: ${best_trade['pnl_usd']:+.2f} ({best_trade['pnl_pct']*100:+.2f}%)")
            print(f"💀 Worst Trade: ${worst_trade['pnl_usd']:+.2f} ({worst_trade['pnl_pct']*100:+.2f}%)")
        
        print("\n" + "=" * 60)


if __name__ == "__main__":
    print("⚠️  This is a simplified simulator demo.")
    print("   For full simulation, use scripts/simulate_live.py")
