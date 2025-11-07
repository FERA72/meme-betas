# check_ibuprofen.py
"""
QUICK CHECK FOR IBUPROFEN TOKEN

This checks the current real price for IBUPROFEN from DexScreener
"""

import asyncio  # For async operations
import aiohttp  # For HTTP requests


async def check_token():
    """Check IBUPROFEN token"""
    
    # REPLACE ME: Put the actual IBUPROFEN mint address here
    # You can find it on the DexScreener URL you showed me
    mint = "YOUR_IBUPROFEN_MINT_ADDRESS_HERE"
    
    print("\n" + "=" * 80)
    print("🔍 CHECKING IBUPROFEN TOKEN")
    print("=" * 80)
    print()
    print(f"Mint: {mint}")
    print()
    
    # Create HTTP session
    async with aiohttp.ClientSession() as session:
        try:
            # Call DexScreener API
            url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
            print(f"Fetching from: {url}")
            print()
            
            async with session.get(url) as resp:
                if resp.status != 200:
                    print(f"❌ API returned status {resp.status}")
                    return
                
                data = await resp.json()
                pairs = data.get("pairs", [])
                
                if not pairs:
                    print("❌ No pairs found for this token")
                    return
                
                print(f"✅ Found {len(pairs)} pair(s)")
                print()
                
                # Show all pairs
                for i, pair in enumerate(pairs, 1):
                    price = float(pair.get("priceUsd", 0))
                    liquidity = float((pair.get("liquidity") or {}).get("usd", 0))
                    dex = pair.get("dexId", "unknown")
                    chain = pair.get("chainId", "unknown")
                    pair_addr = pair.get("pairAddress", "")
                    
                    print(f"Pair #{i}:")
                    print(f"   DEX: {dex} on {chain}")
                    print(f"   Price: ${price:.8f}")
                    print(f"   Liquidity: ${liquidity:,.2f}")
                    print(f"   Pair Address: {pair_addr}")
                    print()
                
                # Find Raydium pair (most liquid)
                raydium_pairs = [
                    p for p in pairs
                    if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                ]
                
                if raydium_pairs:
                    raydium_pairs.sort(
                        key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                        reverse=True
                    )
                    
                    best_pair = raydium_pairs[0]
                    price = float(best_pair.get("priceUsd", 0))
                    liquidity = float((best_pair.get("liquidity") or {}).get("usd", 0))
                    
                    print("=" * 80)
                    print("📊 BEST PAIR (Most Liquid Raydium):")
                    print("=" * 80)
                    print(f"   Current Price: ${price:.8f}")
                    print(f"   Liquidity: ${liquidity:,.2f}")
                    print(f"   🔗 https://dexscreener.com/solana/{mint}")
                    print()
                    
                    # Compare to bot's prices
                    bot_entry = 0.00002149
                    bot_exit = 0.00002988
                    
                    print("=" * 80)
                    print("🤖 BOT'S REPORTED PRICES:")
                    print("=" * 80)
                    print(f"   Entry: ${bot_entry:.8f}")
                    print(f"   Exit:  ${bot_exit:.8f}")
                    print(f"   PnL:   +37.96%")
                    print()
                    
                    print("=" * 80)
                    print("⚠️  COMPARISON:")
                    print("=" * 80)
                    
                    if abs(price - bot_exit) / price > 0.05:  # More than 5% difference
                        diff = ((price - bot_exit) / bot_exit) * 100
                        print(f"   MISMATCH DETECTED!")
                        print(f"   Bot Exit Price:  ${bot_exit:.8f}")
                        print(f"   Real Price:      ${price:.8f}")
                        print(f"   Difference:      {diff:+.1f}%")
                        print()
                        print("   ❌ BOT IS USING WRONG PRICES!")
                    else:
                        print(f"   ✅ Prices match")
                    
                    print("=" * 80)
                    print()
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    print("\n🚀 Checking IBUPROFEN token...")
    asyncio.run(check_token())
    print("✅ Done!\n")
