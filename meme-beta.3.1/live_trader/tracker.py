# live_trader/tracker.py
"""
Outcome tracker - records all simulation results for ML learning
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict
import sys
sys.path.append(str(Path(__file__).parent.parent))

from db import database as db

class OutcomeTracker:
    """Tracks outcomes of live simulations"""
    
    def __init__(self, log_file: str = "live_outcomes.jsonl"):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Statistics
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_pnl = 0.0
        self.win_rate = 0.0
        
        # Categorized outcomes
        self.pump_wins = []  # Tokens that pumped (>20% gain)
        self.quick_profits = []  # 10-20% gains
        self.small_wins = []  # 5-10% gains
        self.small_losses = []  # 0-5% losses
        self.stop_losses = []  # 5-20% losses
        self.rugs = []  # >20% losses or rugged
    
    def record_outcome(self, position_summary: dict):
        """Record a position outcome"""
        try:
            # Write to JSONL file
            with open(self.log_file, 'a') as f:
                outcome = {
                    'timestamp': datetime.now(timezone.utc).isoformat(),
                    **position_summary
                }
                f.write(json.dumps(outcome) + '\n')
            
            # Update statistics
            self.total_trades += 1
            self.total_pnl += position_summary['pnl_usd']
            
            pnl_pct = position_summary['pnl_pct']
            
            if pnl_pct > 0:
                self.winning_trades += 1
            else:
                self.losing_trades += 1
            
            self.win_rate = (self.winning_trades / self.total_trades) * 100
            
            # Categorize outcome
            if pnl_pct >= 20:
                self.pump_wins.append(position_summary)
            elif pnl_pct >= 10:
                self.quick_profits.append(position_summary)
            elif pnl_pct >= 5:
                self.small_wins.append(position_summary)
            elif pnl_pct >= 0:
                self.small_losses.append(position_summary)
            elif pnl_pct >= -20:
                self.stop_losses.append(position_summary)
            else:
                self.rugs.append(position_summary)
            
            # Save to database
            self._save_to_db(position_summary)
            
        except Exception as e:
            print(f"Failed to record outcome: {e}")
    
    def _save_to_db(self, position_summary: dict):
        """Save outcome to database for ML training"""
        try:
            conn = db.get_connection()
            cursor = conn.cursor()
            
            # Insert into outcomes table
            cursor.execute("""
                INSERT INTO simulation_outcomes (
                    coin_id, entry_time, entry_price, entry_score,
                    exit_time, exit_price, exit_reason,
                    pnl_usd, pnl_pct, max_profit_pct, max_drawdown_pct,
                    hold_duration_min, position_size_usd, created_at
                ) VALUES (
                    (SELECT id FROM coins WHERE mint = %s),
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT DO NOTHING
            """, (
                position_summary['mint'],
                position_summary['entry_time'],
                position_summary['entry_price'],
                position_summary['entry_score'],
                position_summary.get('exit_time'),
                position_summary.get('exit_price'),
                position_summary.get('exit_reason'),
                position_summary['pnl_usd'],
                position_summary['pnl_pct'],
                position_summary['max_profit_pct'],
                position_summary['max_drawdown_pct'],
                position_summary['hold_duration_min'],
                position_summary['position_size_usd'],
                datetime.now(timezone.utc)
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            
        except Exception as e:
            print(f"Failed to save outcome to DB: {e}")
    
    def get_stats(self) -> dict:
        """Get current statistics"""
        return {
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'losing_trades': self.losing_trades,
            'win_rate': round(self.win_rate, 2),
            'total_pnl': round(self.total_pnl, 2),
            'avg_pnl_per_trade': round(self.total_pnl / self.total_trades, 2) if self.total_trades > 0 else 0,
            'pump_wins': len(self.pump_wins),
            'quick_profits': len(self.quick_profits),
            'small_wins': len(self.small_wins),
            'small_losses': len(self.small_losses),
            'stop_losses': len(self.stop_losses),
            'rugs': len(self.rugs)
        }
    
    def get_best_trades(self, n: int = 5) -> List[dict]:
        """Get top N profitable trades"""
        all_trades = (
            self.pump_wins + 
            self.quick_profits + 
            self.small_wins + 
            self.small_losses + 
            self.stop_losses + 
            self.rugs
        )
        return sorted(all_trades, key=lambda x: x['pnl_pct'], reverse=True)[:n]
    
    def get_worst_trades(self, n: int = 5) -> List[dict]:
        """Get worst N trades"""
        all_trades = (
            self.pump_wins + 
            self.quick_profits + 
            self.small_wins + 
            self.small_losses + 
            self.stop_losses + 
            self.rugs
        )
        return sorted(all_trades, key=lambda x: x['pnl_pct'])[:n]
