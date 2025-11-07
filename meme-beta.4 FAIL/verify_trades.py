# verify_trades.py
"""
TRADE VERIFICATION TOOL

Checks if trades in database match REAL prices from DexScreener.
This helps you verify the bot is recording accurate prices.

USAGE:
    python verify_trades.py                  # Check all recent trades
    python verify_trades.py <mint_address>   # Check specific token
"""

import asyncio  # For async operations
from live_engine.price_fetcher import PriceFetcher  # Price fetching
from pathlib import Path  # File paths
import json  # JSON parsing
from datetime import datetime  # Time handling


async def verify_from_file():
    """
    Verify trades from simulation_trades.jsonl file
    
    This reads all trades and checks if prices match reality
    """
    trades_file = Path("simulation_trades.jsonl")
    
    if not trades_file.exists():
        print("\n❌ No trades file found (simulation_trades.jsonl)")
        print("   Run some simulations first!")
        return
    
    print("\n" + "=" * 80)
    print("🔍 TRADE VERIFICATION")
    print("=" * 80)
    print()
    
    # Read all trades
    trades = []
    with open(trades_file, 'r') as f:
        for line in f:
            if line.strip():
                trades.append(json.loads(line))
    
    if not trades:
        print("❌ No trades found in file")
        return
    
    print(f"✅ Found {len(trades)} trades")
    print()
    
    # Group by mint and get latest trade for each
    mints_to_check = {}
    for trade in trades:
        mint = trade['mint']
        mints_to_check[mint] = trade
    
    print(f"🔍 Checking {len(mints_to_check)} unique tokens...")
    print()
    
    # Create price fetcher
    fetcher = PriceFetcher()
    
    try:
        mismatches = 0
        
        for mint, trade in mints_to_check.items():
            symbol = trade.get('symbol', mint[:8])
            recorded_price = trade.get('price', 0)
            
            print(f"Token: {symbol}")
            print(f"   Mint: {mint}")
            print(f"   Recorded price: ${recorded_price:.8f}")
            
            # Fetch REAL current price
            print(f"   Fetching real price...")
            real_price = await fetcher.get_price(mint)
            
            if not real_price:
                print(f"   ⚠️  Could not fetch real price (token might be dead)")
                print()
                continue
            
            print(f"   Real current price: ${real_price:.8f}")
            
            # Compare (within 10% tolerance since time may have passed)
            if recorded_price > 0:
                diff_pct = abs(real_price - recorded_price) / recorded_price * 100
                
                if diff_pct > 10:
                    print(f"   ⚠️  MISMATCH: {diff_pct:.1f}% difference!")
                    mismatches += 1
                else:
                    print(f"   ✅ Prices similar (difference: {diff_pct:.1f}%)")
            
            print(f"   🔗 https://dexscreener.com/solana/{mint}")
            print()
            
            # Small delay to avoid rate limiting
            await asyncio.sleep(0.5)
        
        # Summary
        print("=" * 80)
        print("📊 VERIFICATION SUMMARY")
        print("=" * 80)
        print(f"   Tokens checked: {len(mints_to_check)}")
        print(f"   Mismatches: {mismatches}")
        
        if mismatches == 0:
            print()
            print("   ✅ All prices look correct!")
        else:
            print()
            print("   ⚠️  Some prices don't match")
            print("   This is normal if the token moved after the trade")
        
        print("=" * 80)
        print()
        
    finally:
        await fetcher.close()


async def verify_specific_token(mint: str):
    """
    Verify a specific token by mint address
    
    Args:
        mint: Token mint address to check
    """
    print("\n" + "=" * 80)
    print(f"🔍 CHECKING TOKEN: {mint}")
    print("=" * 80)
    print()
    
    fetcher = PriceFetcher()
    
    try:
        print("Fetching current price from DexScreener...")
        price_data = await fetcher.get_price_with_metadata(mint)
        
        if not price_data:
            print("❌ Could not fetch data for this token")
            print("   Token might not exist or have no liquidity")
            print()
            return
        
        print()
        print("✅ Token found!")
        print(f"   Price: ${price_data['price_usd']:.8f}")
        print(f"   Liquidity: ${price_data['liquidity_usd']:,.2f}")
        print(f"   Volume 24h: ${price_data['volume_24h']:,.2f}")
        print(f"   Price change 24h: {price_data['price_change_24h']:+.2f}%")
        print(f"   DEX: {price_data['dex_id']}")
        print()
        print(f"   🔗 https://dexscreener.com/solana/{mint}")
        print()
        
    finally:
        await fetcher.close()


async def main():
    """Main entry point"""
    import sys
    
    # Check if specific mint provided
    if len(sys.argv) > 1:
        mint = sys.argv[1]
        await verify_specific_token(mint)
    else:
        # Verify all trades
        await verify_from_file()


if __name__ == "__main__":
    print("\n🚀 Starting verification...")
    asyncio.run(main())
    print("✅ Done!\n")
