# scripts/update_outcomes.py
# Update paper trading outcomes for recent signals
import asyncio
import sys
from datetime import datetime, timezone
from core.market import MarketClient
from core import store

async def update_outcomes(hours_back: int = 24):
    """
    Update outcomes for signals from the last N hours.
    Calculates returns at 5m, 15m, 60m, 4h, 24h intervals.
    """
    print(f"Updating outcomes for signals from last {hours_back} hours...")
    
    # Get recent signals
    signals = store.get_recent_signals(hours_back)
    print(f"Found {len(signals)} signals to update")
    
    if not signals:
        print("No signals to update")
        return
    
    market = MarketClient()
    updated = 0
    
    try:
        for signal in signals:
            signal_id = signal['id']
            mint = signal['mint']
            created_at = signal['created_at']
            features = eval(signal['features_json'])  # Original features
            
            t0_price = features.get('price_usd', 0)
            if t0_price == 0:
                continue
            
            # Fetch current market data
            current = await market.fetch_market(mint)
            if not current:
                continue
            
            current_price = current.get('price_usd', 0)
            if current_price == 0:
                continue
            
            # Calculate time elapsed since signal
            now = int(datetime.now(timezone.utc).timestamp())
            elapsed_min = (now - created_at) / 60
            
            # Calculate return percentage
            ret_pct = ((current_price - t0_price) / t0_price) * 100
            
            # Determine which intervals to update
            ret_5m = ret_pct if elapsed_min >= 5 else None
            ret_15m = ret_pct if elapsed_min >= 15 else None
            ret_60m = ret_pct if elapsed_min >= 60 else None
            ret_4h = ret_pct if elapsed_min >= 240 else None
            ret_24h = ret_pct if elapsed_min >= 1440 else None
            
            # Update outcome
            store.upsert_outcome(
                signal_id,
                ret_5m=ret_5m,
                ret_15m=ret_15m,
                ret_60m=ret_60m,
                ret_4h=ret_4h,
                ret_24h=ret_24h
            )
            
            updated += 1
            
            if updated % 10 == 0:
                print(f"Updated {updated}/{len(signals)}...")
        
        print(f"\n✅ Updated {updated} outcomes")
        
        # Show win rates by regime
        print("\nWin Rates by Regime (60m returns > 10%):")
        win_rates = store.get_win_rate_by_regime(hours_back=168)  # 7 days
        for regime, rate in win_rates.items():
            print(f"  {regime}: {rate:.1f}%")
        
    finally:
        await market.close()

if __name__ == "__main__":
    hours = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    asyncio.run(update_outcomes(hours))
