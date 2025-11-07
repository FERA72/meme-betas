# view_logs.py
"""
TRADE LOGS VIEWER

View ALL your trades after simulation with detailed stats.
Shows wins, losses, biggest wins, biggest losses, etc.

USAGE:
    python view_logs.py                    # Show all trades
    python view_logs.py --wins             # Only winning trades
    python view_logs.py --losses           # Only losing trades
    python view_logs.py --top 10           # Top 10 trades by PnL %
"""

import json  # For reading JSONL file
from pathlib import Path  # File paths
from typing import List, Dict  # Type hints
from datetime import datetime  # Time handling
import argparse  # Command line arguments


def get_verification_links(position: Dict) -> List[Dict]:
    """
    Build a list of verification links for a trade position.
    
    Returns list of dicts with 'label' and 'url' keys.
    """
    mint = position.get('mint', '')
    pair = position.get('pair_address')
    source = (position.get('source') or '').lower()
    
    links = []
    
    if pair:
        links.append({
            'label': 'DexScreener (pair)',
            'url': f"https://dexscreener.com/solana/{pair}"
        })
    elif mint:
        links.append({
            'label': 'DexScreener (token)',
            'url': f"https://dexscreener.com/solana/{mint}"
        })
    
    # Pump.fun tokens often lack Dex pairs initially
    if 'pumpfun' in source or mint.endswith('pump'):
        if mint:
            links.append({
                'label': 'Pump.fun',
                'url': f"https://pump.fun/{mint}"
            })
    
    return links


def load_trades() -> List[Dict]:
    """
    Load all trades from simulation_trades.jsonl file
    
    Returns:
        List of trade dictionaries
    """
    trades_file = Path("simulation_trades.jsonl")
    
    if not trades_file.exists():
        print("\n❌ No trades file found!")
        print("   Run simulation first: python complete_runner.py --mode simulate --hours 4")
        return []
    
    # Read all trades
    trades = []
    with open(trades_file, 'r') as f:
        for line in f:
            if line.strip():
                trade = json.loads(line)
                trades.append(trade)
    
    return trades


def group_trades_by_position(trades: List[Dict]) -> List[Dict]:
    """
    Group BUY and SELL trades into complete positions
    
    Args:
        trades: List of all trades
        
    Returns:
        List of completed positions with entry and exit
    """
    # Group by mint
    positions = {}
    
    for trade in trades:
        mint = trade['mint']
        action = trade['action']
        
        if mint not in positions:
            positions[mint] = {'entry': None, 'exit': None}
        
        if action == 'BUY':
            positions[mint]['entry'] = trade
        elif action == 'SELL':
            positions[mint]['exit'] = trade
    
    # Build complete positions
    complete_positions = []
    
    for mint, pos in positions.items():
        if pos['entry'] and pos['exit']:
            # This is a complete position
            entry = pos['entry']
            exit_trade = pos['exit']
            
            # Calculate PnL (should already be in exit trade)
            pnl_usd = exit_trade.get('pnl_usd', 0)
            pnl_pct = exit_trade.get('pnl_pct', 0)
            
            complete_positions.append({
                'mint': mint,
                'symbol': entry.get('symbol', 'UNKNOWN'),
                'entry_time': entry['executed_at'],
                'exit_time': exit_trade['executed_at'],
                'entry_price': entry['price'],
                'exit_price': exit_trade['price'],
                'amount_usd': entry['amount_usd'],
                'pnl_usd': pnl_usd,
                'pnl_pct': pnl_pct,
                'hold_minutes': exit_trade.get('hold_minutes', 0),
                'reason': exit_trade.get('reason', 'unknown'),
                'source': entry.get('source') or exit_trade.get('source'),
                'pair_address': entry.get('pair_address') or exit_trade.get('pair_address')
            })
    
    return complete_positions


def print_trade_summary(positions: List[Dict]):
    """
    Print summary statistics
    
    Args:
        positions: List of completed positions
    """
    if not positions:
        print("\n❌ No completed trades found")
        return
    
    # Calculate stats
    total_trades = len(positions)
    winning_trades = [p for p in positions if p['pnl_usd'] > 0]
    losing_trades = [p for p in positions if p['pnl_usd'] <= 0]
    
    total_pnl = sum(p['pnl_usd'] for p in positions)
    avg_pnl = total_pnl / total_trades if total_trades > 0 else 0
    
    win_rate = (len(winning_trades) / total_trades * 100) if total_trades > 0 else 0
    
    avg_win = sum(p['pnl_usd'] for p in winning_trades) / len(winning_trades) if winning_trades else 0
    avg_loss = sum(p['pnl_usd'] for p in losing_trades) / len(losing_trades) if losing_trades else 0
    
    # Find biggest win and loss
    best_trade = max(positions, key=lambda p: p['pnl_pct'])
    worst_trade = min(positions, key=lambda p: p['pnl_pct'])
    
    # Print summary
    print("\n" + "=" * 80)
    print("📊 TRADE SUMMARY")
    print("=" * 80)
    print()
    print(f"   Total Trades: {total_trades}")
    print(f"   Winning Trades: {len(winning_trades)} ({win_rate:.1f}%)")
    print(f"   Losing Trades: {len(losing_trades)}")
    print()
    print(f"   Total PnL: ${total_pnl:+.2f}")
    print(f"   Average PnL: ${avg_pnl:+.2f}")
    print(f"   Average Win: ${avg_win:+.2f}")
    print(f"   Average Loss: ${avg_loss:+.2f}")
    print()
    print(f"   🏆 Best Trade: {best_trade['symbol']} ({best_trade['pnl_pct']:+.1f}% / ${best_trade['pnl_usd']:+.2f})")
    print(f"   💀 Worst Trade: {worst_trade['symbol']} ({worst_trade['pnl_pct']:+.1f}% / ${worst_trade['pnl_usd']:+.2f})")
    print()
    print("=" * 80)
    print()


def print_trades_table(positions: List[Dict], title: str = "ALL TRADES"):
    """
    Print trades in a nice table format
    
    Args:
        positions: List of positions to print
        title: Table title
    """
    if not positions:
        print(f"\n❌ No trades for {title}")
        return
    
    print("\n" + "=" * 100)
    print(f"{title} ({len(positions)} trades)")
    print("=" * 100)
    print()
    
    # Print header
    print(f"{'#':<4} {'SYMBOL':<10} {'ENTRY PRICE':<15} {'EXIT PRICE':<15} {'PNL %':<12} {'PNL $':<12} {'REASON':<15}")
    print("-" * 100)
    
    # Print each trade
    for i, pos in enumerate(positions, 1):
        # Emoji based on win/loss
        emoji = "✅" if pos['pnl_usd'] > 0 else "❌"
        
        print(
            f"{emoji} {i:<2} "
            f"{pos['symbol']:<10} "
            f"${pos['entry_price']:.8f}  "
            f"${pos['exit_price']:.8f}  "
            f"{pos['pnl_pct']:+8.2f}%  "
            f"${pos['pnl_usd']:+9.2f}  "
            f"{pos['reason']:<15}"
        )
    
    print()


def print_detailed_trades(positions: List[Dict], limit: int = None):
    """
    Print detailed information for each trade
    
    Args:
        positions: List of positions
        limit: Max number to show (None = all)
    """
    trades_to_show = positions[:limit] if limit else positions
    
    print("\n" + "=" * 80)
    print(f"📋 DETAILED TRADE LOG ({len(trades_to_show)} trades)")
    print("=" * 80)
    
    for i, pos in enumerate(trades_to_show, 1):
        # Emoji
        emoji = "✅" if pos['pnl_usd'] > 0 else "❌"
        
        # Parse times
        try:
            entry_time = datetime.fromisoformat(pos['entry_time'].replace('Z', '+00:00'))
            exit_time = datetime.fromisoformat(pos['exit_time'].replace('Z', '+00:00'))
            entry_str = entry_time.strftime("%Y-%m-%d %H:%M:%S")
            exit_str = exit_time.strftime("%Y-%m-%d %H:%M:%S")
        except:
            entry_str = str(pos['entry_time'])
            exit_str = str(pos['exit_time'])
        
        print()
        print(f"Trade #{i} {emoji} {pos['symbol']}")
        print(f"   Mint: {pos['mint']}")
        print(f"   Entry Time: {entry_str}")
        print(f"   Exit Time: {exit_str}")
        print(f"   Hold Duration: {pos['hold_minutes']:.1f} minutes")
        print(f"   Entry Price: ${pos['entry_price']:.8f}")
        print(f"   Exit Price: ${pos['exit_price']:.8f}")
        print(f"   Amount: ${pos['amount_usd']:.2f}")
        print(f"   PnL: {pos['pnl_pct']:+.2f}% (${pos['pnl_usd']:+.2f})")
        print(f"   Exit Reason: {pos['reason']}")
        
        links = get_verification_links(pos)
        for link in links:
            print(f"   🔗 {link['label']}: {link['url']}")
    
    print()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='View trade logs')
    
    parser.add_argument(
        '--wins',
        action='store_true',
        help='Show only winning trades'
    )
    
    parser.add_argument(
        '--losses',
        action='store_true',
        help='Show only losing trades'
    )
    
    parser.add_argument(
        '--top',
        type=int,
        default=None,
        help='Show top N trades by PnL %'
    )
    
    parser.add_argument(
        '--bottom',
        type=int,
        default=None,
        help='Show bottom N trades by PnL %'
    )
    
    parser.add_argument(
        '--detailed',
        action='store_true',
        help='Show detailed info for each trade'
    )
    
    parser.add_argument(
        '--sort',
        type=str,
        choices=['pnl_pct', 'pnl_usd', 'time'],
        default='time',
        help='Sort trades by: pnl_pct, pnl_usd, or time'
    )
    
    args = parser.parse_args()
    
    # Load trades
    print("\n📊 Loading trades from simulation_trades.jsonl...")
    trades = load_trades()
    
    if not trades:
        return
    
    print(f"✅ Loaded {len(trades)} trade records")
    
    # Group into positions
    positions = group_trades_by_position(trades)
    
    if not positions:
        print("\n❌ No completed positions found")
        print("   Trades need both BUY and SELL to be complete")
        return
    
    # Filter based on args
    if args.wins:
        positions = [p for p in positions if p['pnl_usd'] > 0]
    elif args.losses:
        positions = [p for p in positions if p['pnl_usd'] <= 0]
    
    # Sort
    if args.sort == 'pnl_pct':
        positions.sort(key=lambda p: p['pnl_pct'], reverse=True)
    elif args.sort == 'pnl_usd':
        positions.sort(key=lambda p: p['pnl_usd'], reverse=True)
    else:  # time
        positions.sort(key=lambda p: p['entry_time'])
    
    # Show top/bottom
    if args.top:
        positions = sorted(positions, key=lambda p: p['pnl_pct'], reverse=True)[:args.top]
    elif args.bottom:
        positions = sorted(positions, key=lambda p: p['pnl_pct'])[:args.bottom]
    
    # Print summary
    print_trade_summary(positions)
    
    # Print trades
    if args.detailed:
        print_detailed_trades(positions)
    else:
        # Determine title
        if args.wins:
            title = "WINNING TRADES"
        elif args.losses:
            title = "LOSING TRADES"
        elif args.top:
            title = f"TOP {args.top} TRADES"
        elif args.bottom:
            title = f"BOTTOM {args.bottom} TRADES"
        else:
            title = "ALL TRADES"
        
        print_trades_table(positions, title)
    
    # Verification links for quick manual review
    unique_links = []
    seen_urls = set()
    for pos in positions:
        links = get_verification_links(pos)
        for link in links:
            url = link['url']
            if not url or url in seen_urls:
                continue
            unique_links.append((pos.get('symbol', url), link['label'], url))
            seen_urls.add(url)

    if unique_links:
        print("=" * 80)
        print("🔗 VERIFICATION LINKS")
        print("-" * 80)
        for symbol, label, url in unique_links:
            print(f"{symbol} - {label}: {url}")
        print()

    print("=" * 80)
    print()
    print("💡 TIP: Use --detailed for more info on each trade")
    print("💡 TIP: Use --top 10 to see best 10 trades")
    print("💡 TIP: Use --wins to see only winning trades")
    print()


if __name__ == "__main__":
    main()
