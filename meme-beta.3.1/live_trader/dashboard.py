# live_trader/dashboard.py
"""
Live dashboard for trading simulation
"""
import os
from datetime import datetime
from typing import List, Dict
from .position import Position

class Dashboard:
    """Terminal dashboard for live trading stats"""
    
    def __init__(self):
        self.start_time = datetime.now()
        self.initial_bankroll = 10000.0
    
    def clear_screen(self):
        """Clear terminal screen"""
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def format_money(self, amount: float) -> str:
        """Format money with color (European format: 1.000)"""
        formatted = f"{abs(amount):,.2f}".replace(',', '.')
        if amount >= 0:
            return f"\033[92m+${formatted}\033[0m"  # Green
        else:
            return f"\033[91m-${formatted}\033[0m"  # Red
    
    def format_number(self, amount: float) -> str:
        """Format number without color (European format: 1.000)"""
        return f"{amount:,.2f}".replace(',', '.')
    
    def format_percent(self, pct: float) -> str:
        """Format percentage with color"""
        if pct >= 0:
            return f"\033[92m+{pct:.2f}%\033[0m"  # Green
        else:
            return f"\033[91m{pct:.2f}%\033[0m"  # Red
    
    def render(self, bankroll: float, positions: List[Position], stats: dict, recent_trades: List[dict]):
        """Render the full dashboard"""
        self.clear_screen()
        
        runtime = (datetime.now() - self.start_time).total_seconds() / 60
        
        print("=" * 100)
        print("🤖 LIVE TRADING SIMULATOR - BETA 3.1".center(100))
        print("=" * 100)
        print()
        
        # Bankroll & PnL - CRYSTAL CLEAR
        total_pnl = bankroll - self.initial_bankroll
        pnl_pct = ((bankroll - self.initial_bankroll) / self.initial_bankroll) * 100
        
        print(f"💰 CURRENT CASH: ${self.format_number(bankroll)} (started with ${self.format_number(self.initial_bankroll)})")
        print(f"📊 YOUR PROFIT/LOSS: {self.format_money(total_pnl)} = {self.format_percent(pnl_pct)}")
        print(f"   ⚠️  Note: Cash is low because money is invested in open trades!")
        print(f"⏱️  Runtime: {runtime:.1f} min  |  📋 Total Trades: {stats['total_trades']}")
        print()
        
        # Win Rate Stats
        win_rate_color = "\033[92m" if stats['win_rate'] >= 50 else "\033[91m"
        print(f"📈 Win Rate: {win_rate_color}{stats['win_rate']:.1f}%\033[0m  "
              f"({stats['winning_trades']} wins / {stats['losing_trades']} losses)")
        print()
        
        # Outcome Distribution
        print("=" * 100)
        print("TRADE RESULTS:")
        print(f"  🚀 Pump Wins (+20%+):     {stats['pump_wins']:>3} trades")
        print(f"  💎 Quick Profits (10-20%): {stats['quick_profits']:>3} trades")
        print(f"  ✅ Small Wins (5-10%):     {stats['small_wins']:>3} trades")
        print(f"  ⚠️  Small Losses (0-5%):    {stats['small_losses']:>3} trades")
        print(f"  🛑 Stop Losses (5-20%):    {stats['stop_losses']:>3} trades")
        print(f"  💀 Rugs/Big Losses (20%+): {stats['rugs']:>3} trades")
        print()
        
        # Open Positions - CLEARER
        print("=" * 100)
        print(f"OPEN TRADES ({len([p for p in positions if p.is_open()])} active):")
        print("-" * 100)
        
        open_positions = [p for p in positions if p.is_open()]
        if open_positions:
            print("THE GREEN/RED NUMBERS = YOUR CURRENT PROFIT/LOSS ON EACH TRADE")
            print("Each trade uses 10% of your bankroll (~$1,000 per trade)")
            print()
            for i, pos in enumerate(open_positions, 1):
                profit_indicator = "📈" if pos.pnl_pct > 0 else "📉"
                current_value = pos.position_size_usd * (1 + pos.pnl_pct / 100)
                print(f"{i}) {profit_indicator} {pos.symbol}")
                print(f"   💵 Spent: ${self.format_number(pos.position_size_usd)} to enter this trade")
                print(f"   📊 Worth now: ${self.format_number(current_value)}")
                print(f"   📈 Profit/Loss: {self.format_percent(pos.pnl_pct)} = {self.format_money(pos.pnl_usd)}")
                print(f"   ⏱️  Holding: {pos.hold_duration_min:.1f} min | Entry: ${pos.entry_price:.8f} | Now: ${pos.current_price:.8f}")
                print()
        else:
            print("  Waiting for tokens to trade...")
            print("  Scanner is looking for new coins with good scores.")
        print()
        
        # Recent Closed Trades
        print("=" * 100)
        print("RECENTLY CLOSED TRADES (Last 5):")
        print("-" * 100)
        
        if recent_trades:
            for i, trade in enumerate(recent_trades[:5], 1):
                result_emoji = "✅ WIN" if trade['pnl_pct'] > 0 else "❌ LOSS"
                print(f"{i}) {result_emoji} - {trade['symbol']}")
                print(f"   Bought: ${trade['entry_price']:.8f} → Sold: ${trade.get('exit_price', 0):.8f}")
                print(f"   Result: {self.format_percent(trade['pnl_pct'])} = {self.format_money(trade['pnl_usd'])}")
                print(f"   Why closed: {trade.get('exit_reason', 'N/A')}")
                print()
        else:
            print("  No closed trades yet")
        print()
        
        # VERIFICATION LINKS - ENUMERATED
        print("=" * 100)
        print("🔗 VERIFY ON DEXSCREENER (click to check real prices):")
        print("-" * 100)
        if open_positions:
            for i, pos in enumerate(open_positions, 1):
                print(f"{i}) {pos.symbol}: https://dexscreener.com/solana/{pos.mint}")
        else:
            print("  No open positions to verify")
        print()
        
        print("=" * 100)
        print("⏸️  Press Ctrl+C to stop simulation")
        print("=" * 100)
    
    def render_simple_update(self, message: str):
        """Render a simple status update without clearing screen"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {message}")
