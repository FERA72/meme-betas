# live_engine/dashboard.py
"""
Live dashboard for trading simulation - BETA 3.1 STYLE
"""
import os
from datetime import datetime
from typing import List, Dict


class Dashboard:
    """Terminal dashboard for live trading stats"""
    
    def __init__(self, trading_engine, scanner):
        self.engine = trading_engine
        self.scanner = scanner
        self.start_time = datetime.now()
        self.initial_bankroll = trading_engine.bankroll
    
    def clear_screen(self):
        """Clear terminal screen"""
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def format_money(self, amount: float) -> str:
        """Format money with color"""
        formatted = f"{abs(amount):,.2f}"
        if amount >= 0:
            return f"\033[92m+${formatted}\033[0m"  # Green
        else:
            return f"\033[91m-${formatted}\033[0m"  # Red
    
    def format_number(self, amount: float) -> str:
        """Format number without color"""
        return f"{amount:,.2f}"
    
    def format_percent(self, pct: float) -> str:
        """Format percentage with color"""
        if pct >= 0:
            return f"\033[92m+{pct:.2f}%\033[0m"  # Green
        else:
            return f"\033[91m{pct:.2f}%\033[0m"  # Red
    
    def display(self):
        """Render the full dashboard"""
        self.clear_screen()
        
        # Get data
        stats = self.engine.get_stats()
        positions = self.engine.get_positions()
        recent_trades = self.engine.get_recent_trades()  # Get ALL trades, not just last 5
        
        runtime = (datetime.now() - self.start_time).total_seconds() / 60
        
        print("=" * 100)
        print("🤖 LIVE TRADING SIMULATOR - BETA 3.1".center(100))
        print("=" * 100)
        print()
        
        # Bankroll & PnL
        cash = stats.get('cash', stats.get('bankroll', 0.0))
        invested = stats.get('position_value', 0.0)
        equity = stats.get('equity', cash + invested)
        total_pnl = equity - self.initial_bankroll
        pnl_pct = (total_pnl / self.initial_bankroll) * 100 if self.initial_bankroll else 0.0
        realized_pnl = stats.get('realized_pnl', 0.0)
        unrealized_pnl = stats.get('unrealized_pnl', total_pnl - realized_pnl)
        
        print(f"💰 CURRENT CASH: ${self.format_number(cash)}")
        print(f"📦 INVESTED IN POSITIONS: ${self.format_number(invested)}")
        print(f"🏦 TOTAL EQUITY: ${self.format_number(equity)} (started with ${self.format_number(self.initial_bankroll)})")
        print(f"📊 YOUR PROFIT/LOSS: {self.format_money(total_pnl)} = {self.format_percent(pnl_pct)}")
        print(f"   Realized: {self.format_money(realized_pnl)} | Unrealized: {self.format_money(unrealized_pnl)}")
        print(f"⏱️  Runtime: {runtime:.1f} min  |  📋 Total Trades: {stats['total_trades']}")
        print()
        
        # Win Rate Stats
        win_rate_color = "\033[92m" if stats['win_rate'] >= 50 else "\033[91m"
        print(f"📈 Win Rate: {win_rate_color}{stats['win_rate']:.1f}%\033[0m  "
              f"({stats['winning_trades']} wins / {stats['losing_trades']} losses)")
        print()
        
        # Calculate outcome distribution
        pump_wins = 0
        quick_profits = 0
        small_wins = 0
        small_losses = 0
        stop_losses = 0
        rugs = 0
        
        for trade in recent_trades:
            pnl_pct = trade.get('pnl_pct', 0)
            if pnl_pct >= 20:
                pump_wins += 1
            elif pnl_pct >= 10:
                quick_profits += 1
            elif pnl_pct >= 5:
                small_wins += 1
            elif pnl_pct >= 0:
                small_losses += 1
            elif pnl_pct >= -20:
                stop_losses += 1
            else:
                rugs += 1
        
        # Outcome Distribution
        print("=" * 100)
        print("TRADE RESULTS:")
        print(f"  🚀 Pump Wins (+20%+):     {pump_wins:>3} trades")
        print(f"  💎 Quick Profits (10-20%): {quick_profits:>3} trades")
        print(f"  ✅ Small Wins (5-10%):     {small_wins:>3} trades")
        print(f"  ⚠️  Small Losses (0-5%):    {small_losses:>3} trades")
        print(f"  🛑 Stop Losses (5-20%):    {stop_losses:>3} trades")
        print(f"  💀 Rugs/Big Losses (20%+): {rugs:>3} trades")
        print()
        
        # Open Positions
        print("=" * 100)
        print(f"OPEN TRADES ({len(positions)} active):")
        print("-" * 100)
        
        if positions:
            print("THE GREEN/RED NUMBERS = YOUR CURRENT PROFIT/LOSS ON EACH TRADE")
            print()
            for i, pos in enumerate(positions, 1):
                profit_indicator = "📈" if pos['pnl_pct'] > 0 else "📉"
                current_value = pos['amount_usd'] * (1 + pos['pnl_pct'] / 100)
                print(f"{i}) {profit_indicator} {pos['symbol']}")
                print(f"   💵 Spent: ${self.format_number(pos['amount_usd'])} to enter this trade")
                print(f"   📊 Worth now: ${self.format_number(current_value)}")
                print(f"   📈 Profit/Loss: {self.format_percent(pos['pnl_pct'])} = {self.format_money(pos['pnl_usd'])}")
                print(f"   ⏱️  Holding: {pos['hold_minutes']:.1f} min")
                print()
        else:
            print("  Waiting for tokens to trade...")
            print("  Scanner is looking for new coins with good scores.")
        print()
        
        # Recent Closed Trades - SHOW TOP 5 BIGGEST WINS/LOSSES
        print("=" * 100)
        print("TOP 5 BIGGEST WINS/LOSSES:")  # CHANGED: Now shows most significant trades
        print("-" * 100)
        
        if recent_trades:
            # Sort by ABSOLUTE PnL % to get biggest movers (wins OR losses)
            sorted_trades = sorted(recent_trades, key=lambda t: abs(t['pnl_pct']), reverse=True)
            top_5 = []
            seen_mints = set()

            for trade in sorted_trades:
                mint = trade.get('mint')
                if mint and mint in seen_mints:
                    continue
                top_5.append(trade)
                if mint:
                    seen_mints.add(mint)
                if len(top_5) == 5:
                    break
            
            for i, trade in enumerate(top_5, 1):
                result_emoji = "✅ WIN" if trade['pnl_pct'] > 0 else "❌ LOSS"
                
                # Add special emoji for BIG wins/losses
                if trade['pnl_pct'] >= 50:
                    result_emoji = "🚀 HUGE WIN"
                elif trade['pnl_pct'] >= 20:
                    result_emoji = "💎 BIG WIN"
                elif trade['pnl_pct'] <= -20:
                    result_emoji = "💀 BIG LOSS"
                
                mint = trade.get('mint', 'unknown')
                print(f"{i}) {result_emoji} - {trade['symbol']}")
                print(f"   Mint: {mint}")
                print(f"   Bought: ${trade['entry_price']:.8f} → Sold: ${trade.get('exit_price', 0):.8f}")
                print(f"   Result: {self.format_percent(trade['pnl_pct'])} = {self.format_money(trade['pnl_usd'])}")
                print(f"   Why closed: {trade.get('reason', 'N/A')}")
                if mint != 'unknown':
                    print(f"   🔗 DexScreener: https://dexscreener.com/solana/{mint}")
                print()
        else:
            print("  No closed trades yet")
        print()
        print("💡 TIP: After simulation, run 'python view_logs.py' to see ALL trades!")
        print()
        
        # VERIFICATION LINKS
        print("=" * 100)
        print("🔗 VERIFY ON DEXSCREENER (click to check real prices):")
        print("-" * 100)
        if positions:
            for i, pos in enumerate(positions, 1):
                mint = None
                position_record = None
                for m, p in self.engine.positions.items():
                    if p['symbol'] == pos['symbol']:
                        mint = m
                        position_record = p
                        break

                if not mint:
                    continue

                token_data = position_record.get('token_data', {}) if position_record else {}
                source = (token_data.get('source') or '').lower()
                pair_address = token_data.get('pair_address')

                if source == 'pumpfun' and not pair_address:
                    print(f"{i}) {pos['symbol']}:")
                    print(f"    • Pump.fun bonding curve: https://pump.fun/{mint}")
                    print(f"    • DexScreener (appears after Raydium listing): https://dexscreener.com/solana/{mint}")
                else:
                    print(f"{i}) {pos['symbol']}: https://dexscreener.com/solana/{pair_address or mint}")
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
