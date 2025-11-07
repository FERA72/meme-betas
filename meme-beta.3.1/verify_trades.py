# verify_trades.py
"""
TRADE VERIFICATION TOOL

This script helps you verify if the bot's reported trades match actual prices on DexScreener.
It fetches REAL prices and compares them to what the bot recorded.

USAGE:
    python verify_trades.py

This will:
1. Read recent trades from the database
2. Fetch current REAL prices from DexScreener
3. Show you if there are mismatches
"""

import asyncio  # For async operations
import aiohttp  # For HTTP requests
import sys  # System functions
from pathlib import Path  # File paths
from datetime import datetime, timezone  # Time handling

# Add project to path so we can import our modules
sys.path.append(str(Path(__file__).parent))

from db import database as db  # Database connection


async def fetch_real_price(session: aiohttp.ClientSession, mint: str) -> dict:
    """
    Fetch REAL current price from DexScreener
    
    Args:
        session: HTTP session
        mint: Token mint address
        
    Returns:
        Dictionary with price info or None if error
    """
    try:
        # Call DexScreener API - REPLACE ME: This is the real API endpoint
        url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
        
        # Make HTTP request
        async with session.get(url) as resp:
            if resp.status != 200:
                return None
                
            data = await resp.json()
            pairs = data.get("pairs", [])
            
            if not pairs:
                return None
            
            # Find Raydium pairs on Solana
            raydium_pairs = [
                p for p in pairs
                if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
            ]
            
            if not raydium_pairs:
                # Fallback to any pair
                raydium_pairs = pairs
            
            # Sort by liquidity (highest first)
            raydium_pairs.sort(
                key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                reverse=True
            )
            
            # Get price from most liquid pair
            pair = raydium_pairs[0]
            price = float(pair.get("priceUsd", 0))
            liquidity = float((pair.get("liquidity") or {}).get("usd", 0))
            
            return {
                'price_usd': price,
                'liquidity_usd': liquidity,
                'pair_address': pair.get('pairAddress', ''),
                'dex_id': pair.get('dexId', '')
            }
            
    except Exception as e:
        print(f"   ❌ Error fetching price for {mint[:8]}: {e}")
        return None


async def verify_closed_trades():
    """
    Verify closed trades from database
    
    This checks if bot's recorded prices match REAL current prices
    """
    print("\n" + "=" * 80)
    print("🔍 TRADE VERIFICATION TOOL")
    print("=" * 80)
    print()
    
    # Connect to database
    print("📊 Connecting to database...")
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # Get recent closed trades - REPLACE ME: Adjust the query based on your schema
        # This assumes you have a trades/positions table
        cursor.execute("""
            SELECT 
                coin_id,
                mint,
                symbol,
                entry_time,
                exit_time,
                entry_price,
                exit_price,
                pnl_pct,
                pnl_usd,
                exit_reason
            FROM 
                live_positions
            WHERE 
                status = 'closed'
            ORDER BY 
                exit_time DESC
            LIMIT 10
        """)
        
        trades = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        if not trades:
            print("⚠️  No closed trades found in database")
            print()
            return
        
        print(f"✅ Found {len(trades)} recent trades")
        print()
        
        # Create HTTP session for API calls
        async with aiohttp.ClientSession() as session:
            print("🔍 Verifying each trade against REAL current prices...")
            print()
            
            mismatches = 0  # Count how many trades have wrong prices
            
            for i, trade in enumerate(trades, 1):
                # Extract trade data
                coin_id, mint, symbol, entry_time, exit_time, entry_price, exit_price, pnl_pct, pnl_usd, exit_reason = trade
                
                print(f"Trade #{i}: {symbol}")
                print(f"   Mint: {mint}")
                print(f"   Bot's Entry Price: ${entry_price:.8f}")
                print(f"   Bot's Exit Price: ${exit_price:.8f}")
                print(f"   Bot's PnL: {pnl_pct:+.2f}% (${pnl_usd:+.2f})")
                print(f"   Exit Time: {exit_time}")
                print(f"   Exit Reason: {exit_reason}")
                
                # Fetch REAL current price
                print(f"   Fetching REAL price from DexScreener...")
                real_data = await fetch_real_price(session, mint)
                
                if not real_data:
                    print(f"   ⚠️  Could not fetch real price (token might be dead)")
                    print()
                    continue
                
                real_price = real_data['price_usd']
                liquidity = real_data['liquidity_usd']
                
                print(f"   REAL Current Price: ${real_price:.8f}")
                print(f"   REAL Liquidity: ${liquidity:,.2f}")
                
                # Compare prices
                # Calculate what the real PnL would be if we exited at real price
                if real_price > 0 and entry_price > 0:
                    real_exit_pnl_pct = ((real_price - entry_price) / entry_price) * 100
                    
                    # Check if prices match (within 5% tolerance)
                    price_diff_pct = abs(exit_price - real_price) / real_price * 100 if real_price > 0 else 999
                    
                    if price_diff_pct > 5:
                        print(f"   ⚠️  MISMATCH DETECTED!")
                        print(f"   Bot Exit Price: ${exit_price:.8f}")
                        print(f"   Real Price: ${real_price:.8f}")
                        print(f"   Difference: {price_diff_pct:.1f}%")
                        
                        print(f"   Bot Reported PnL: {pnl_pct:+.2f}%")
                        print(f"   Real Exit PnL (if exited now): {real_exit_pnl_pct:+.2f}%")
                        
                        mismatches += 1
                    else:
                        print(f"   ✅ Prices match (within 5% tolerance)")
                
                # Show DexScreener link for manual verification
                print(f"   🔗 Verify manually: https://dexscreener.com/solana/{mint}")
                print()
                
                # Small delay to avoid rate limiting
                await asyncio.sleep(0.5)
            
            # Summary
            print("=" * 80)
            print("📊 VERIFICATION SUMMARY")
            print("=" * 80)
            print(f"   Total trades checked: {len(trades)}")
            print(f"   Mismatches found: {mismatches}")
            
            if mismatches > 0:
                print()
                print("   ⚠️  PROBLEM DETECTED:")
                print("   Your bot is recording WRONG prices!")
                print("   This means PnL calculations are INCORRECT!")
                print()
                print("   Possible causes:")
                print("   1. Wrong API endpoint or parsing")
                print("   2. Getting price from wrong DEX")
                print("   3. Decimal point error")
                print("   4. Stale cache data")
                print()
                print("   SOLUTION: Fix the get_current_price() function in live_trader/engine.py")
            else:
                print()
                print("   ✅ All prices match! Bot is working correctly!")
            
            print("=" * 80)
            print()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


async def verify_specific_token(mint: str):
    """
    Verify a specific token by mint address
    
    Args:
        mint: Token mint address to check
    """
    print("\n" + "=" * 80)
    print(f"🔍 VERIFYING TOKEN: {mint}")
    print("=" * 80)
    print()
    
    async with aiohttp.ClientSession() as session:
        print("Fetching REAL data from DexScreener...")
        data = await fetch_real_price(session, mint)
        
        if not data:
            print("❌ Could not fetch data for this token")
            print()
            return
        
        print(f"✅ Token found!")
        print(f"   Price: ${data['price_usd']:.8f}")
        print(f"   Liquidity: ${data['liquidity_usd']:,.2f}")
        print(f"   DEX: {data['dex_id']}")
        print(f"   Pair: {data['pair_address']}")
        print(f"   🔗 https://dexscreener.com/solana/{mint}")
        print()


async def main():
    """Main entry point"""
    import sys
    
    # Check if specific mint provided
    if len(sys.argv) > 1:
        mint = sys.argv[1]
        await verify_specific_token(mint)
    else:
        # Verify all recent trades
        await verify_closed_trades()


if __name__ == "__main__":
    print("\n🚀 Starting trade verification...")
    asyncio.run(main())
    print("✅ Done!\n")
