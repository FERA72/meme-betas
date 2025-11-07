# scripts/analytics.py
# Analytics and calibration tools
import sys
from core import store

def show_regime_performance():
    """Show performance by regime"""
    print("\n📊 REGIME PERFORMANCE (Last 7 Days)")
    print("=" * 60)
    
    win_rates = store.get_win_rate_by_regime(hours_back=168)
    
    for regime in ["FRESH", "YOUNG"]:
        if regime in win_rates:
            rate = win_rates[regime]
            print(f"\n{regime} Regime:")
            print(f"  Win Rate (60m > 10%): {rate:.1f}%")
            
            # Get sample signals
            signals = store.get_signals_by_regime(regime, limit=20)
            if signals:
                avg_score = sum(s['score'] for s in signals) / len(signals)
                print(f"  Average Score: {avg_score:.1f}")
                print(f"  Sample Size: {len(signals)} signals")

def show_score_calibration():
    """Show calibration curve (score vs actual performance)"""
    print("\n📈 SCORE CALIBRATION")
    print("=" * 60)
    
    score_ranges = [
        (40, 50),
        (50, 60),
        (60, 70),
        (70, 100),
    ]
    
    for min_s, max_s in score_ranges:
        signals = store.get_signals_by_score_range(min_s, max_s, limit=100)
        
        if signals:
            # Calculate win rate
            wins = sum(1 for s in signals if s.get('ret_60m', -999) > 10)
            total = sum(1 for s in signals if s.get('ret_60m') is not None)
            
            if total > 0:
                win_rate = (wins / total) * 100
                avg_ret = sum(s.get('ret_60m', 0) for s in signals if s.get('ret_60m')) / total
                
                print(f"\nScore {min_s}-{max_s}:")
                print(f"  Win Rate: {win_rate:.1f}%")
                print(f"  Avg 60m Return: {avg_ret:+.1f}%")
                print(f"  Sample Size: {total} signals")

def show_recent_signals(limit: int = 10):
    """Show most recent signals"""
    print(f"\n🎯 RECENT SIGNALS (Last {limit})")
    print("=" * 80)
    
    signals = store.get_recent_signals(hours_back=24)[:limit]
    
    for sig in signals:
        features = eval(sig['features_json'])
        symbol = features.get('symbol', 'UNKNOWN')
        score = sig['score']
        regime = sig['regime']
        
        ret_60m = sig.get('ret_60m')
        ret_str = f"{ret_60m:+.1f}%" if ret_60m else "pending"
        
        print(f"  {symbol:8s} | Score: {score:5.1f} | {regime:6s} | 60m: {ret_str}")

def main():
    """Run all analytics"""
    print("=" * 80)
    print("📊 FRESHBOT ADVANCED ANALYTICS")
    print("=" * 80)
    
    show_regime_performance()
    show_score_calibration()
    show_recent_signals()
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
