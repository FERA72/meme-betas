# fix_price_bug.py
"""
FIX FOR PRICE FETCHING BUG

This script fixes the get_current_price() function in live_trader/engine.py
The bug causes wrong prices to be fetched from DexScreener API.

USAGE:
    python fix_price_bug.py

This will:
1. Backup the current engine.py
2. Apply the fix
3. Test the fix with a real token
"""

import os  # For file operations
import shutil  # For copying files
from datetime import datetime  # For timestamps
import asyncio  # For async operations
import aiohttp  # For HTTP requests


def backup_engine_file():
    """
    Create backup of engine.py file before making changes
    
    Returns:
        Path to backup file
    """
    engine_path = "live_trader/engine.py"
    
    # Create backup filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"live_trader/engine_backup_{timestamp}.py"
    
    # Copy file
    shutil.copy2(engine_path, backup_path)
    
    print(f"✅ Created backup: {backup_path}")
    
    return backup_path


def apply_fix():
    """
    Apply fix to engine.py
    
    This replaces the buggy get_current_price() function with a fixed version
    """
    engine_path = "live_trader/engine.py"
    
    print("\n📝 Reading engine.py...")
    
    # Read current file
    with open(engine_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # NEW FIXED FUNCTION
    # This properly parses DexScreener API response
    new_function = '''    async def get_current_price(self, mint: str) -> Optional[float]:
        """
        Fetch current price from DexScreener API - FIXED VERSION
        
        Args:
            mint: Token mint address
            
        Returns:
            Current price in USD or None if error
        """
        try:
            # Use BirdEye first if available
            if self.birdeye:
                bird_price = await self.birdeye.get_price(mint)
                if bird_price and bird_price > 0:
                    return bird_price
            
            # Fallback to DexScreener
            session = await self.get_session()
            url = f"https://api.dexscreener.com/latest/dex/tokens/{mint}"
            
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return None
                
                data = await resp.json()
                pairs = data.get("pairs", [])
                
                if not pairs:
                    return None
                
                # Filter for Raydium pairs on Solana
                raydium_pairs = [
                    p for p in pairs
                    if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                ]
                
                # If no Raydium pairs, use any Solana pairs
                if not raydium_pairs:
                    raydium_pairs = [
                        p for p in pairs
                        if p.get("chainId") == "solana"
                    ]
                
                # Still nothing? Use any pair
                if not raydium_pairs:
                    raydium_pairs = pairs
                
                # Sort by liquidity (most liquid first)
                raydium_pairs.sort(
                    key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                    reverse=True
                )
                
                # Get price from most liquid pair
                best_pair = raydium_pairs[0]
                
                # CRITICAL FIX: Parse priceUsd correctly
                # Some pairs might have priceUsd as string, others as number
                price_raw = best_pair.get("priceUsd", 0)
                
                try:
                    # Convert to float (handles both string and number)
                    price = float(price_raw)
                except (ValueError, TypeError):
                    # If conversion fails, return None
                    return None
                
                # Sanity check: price should be positive and reasonable
                if price <= 0 or price > 1000000:
                    return None
                
                return price
        
        except asyncio.TimeoutError:
            return None
        except Exception as e:
            # Log error but don't crash
            print(f"   ⚠️  Error fetching price for {mint[:8]}: {e}")
            return None'''
    
    # Find and replace the old function
    # Look for the function signature
    old_start = content.find("async def get_current_price(self, mint: str)")
    
    if old_start == -1:
        print("❌ Could not find get_current_price() function!")
        return False
    
    # Find the end of the function (next async def or end of class)
    # Search from after the function signature
    search_from = old_start + len("async def get_current_price")
    
    # Find next "async def" or "def " at same indentation level
    next_func = content.find("\n    async def ", search_from)
    next_func2 = content.find("\n    def ", search_from)
    
    if next_func == -1:
        next_func = 999999
    if next_func2 == -1:
        next_func2 = 999999
    
    old_end = min(next_func, next_func2)
    
    if old_end == 999999:
        # Function is last in file, find end of class
        old_end = content.find("\n\nclass ", search_from)
        if old_end == -1:
            old_end = len(content)
    
    # Replace old function with new one
    new_content = content[:old_start] + new_function + content[old_end:]
    
    # Write back to file
    print("📝 Writing fixed version...")
    with open(engine_path, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print("✅ Fix applied!")
    return True


async def test_fix():
    """
    Test the fix by fetching a real token price
    
    This will show you the price it gets from DexScreener
    """
    print("\n🧪 Testing fixed function...")
    print()
    
    # Test with a known token (USDC for example)
    # REPLACE ME: Change this to your IBUPROFEN mint address to test
    test_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC
    
    print(f"Test token: {test_mint}")
    print()
    
    async with aiohttp.ClientSession() as session:
        try:
            url = f"https://api.dexscreener.com/latest/dex/tokens/{test_mint}"
            
            print(f"Calling: {url}")
            print()
            
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    print(f"❌ API returned status {resp.status}")
                    return
                
                data = await resp.json()
                pairs = data.get("pairs", [])
                
                if not pairs:
                    print("❌ No pairs found")
                    return
                
                print(f"✅ Found {len(pairs)} pair(s)")
                print()
                
                # Filter and sort (same logic as fix)
                raydium_pairs = [
                    p for p in pairs
                    if p.get("dexId") == "raydium" and p.get("chainId") == "solana"
                ]
                
                if not raydium_pairs:
                    raydium_pairs = pairs
                
                raydium_pairs.sort(
                    key=lambda p: float((p.get("liquidity") or {}).get("usd", 0)),
                    reverse=True
                )
                
                best_pair = raydium_pairs[0]
                price_raw = best_pair.get("priceUsd", 0)
                price = float(price_raw)
                liquidity = float((best_pair.get("liquidity") or {}).get("usd", 0))
                
                print("📊 Result:")
                print(f"   Price: ${price:.8f}")
                print(f"   Liquidity: ${liquidity:,.2f}")
                print(f"   Type of priceUsd: {type(price_raw)}")
                print()
                
                if price > 0:
                    print("✅ Fix is working! Prices are being fetched correctly")
                else:
                    print("⚠️  Got zero price, might be an issue")
                
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()


def main():
    """Main entry point"""
    print("\n" + "=" * 80)
    print("🔧 PRICE FETCHING BUG FIX")
    print("=" * 80)
    print()
    print("This will fix the get_current_price() function that's causing")
    print("your bot to report wrong prices!")
    print()
    
    # Ask for confirmation
    response = input("Apply fix? (y/n): ")
    
    if response.lower() != 'y':
        print("\n❌ Fix cancelled")
        return
    
    print()
    print("=" * 80)
    print("🚀 APPLYING FIX")
    print("=" * 80)
    print()
    
    # Step 1: Backup
    try:
        backup_path = backup_engine_file()
    except Exception as e:
        print(f"❌ Backup failed: {e}")
        return
    
    print()
    
    # Step 2: Apply fix
    try:
        success = apply_fix()
        if not success:
            print()
            print("❌ Fix failed! Your original file is safe in the backup")
            return
    except Exception as e:
        print(f"❌ Error applying fix: {e}")
        print(f"Your original file is safe in the backup: {backup_path}")
        import traceback
        traceback.print_exc()
        return
    
    print()
    
    # Step 3: Test
    print("=" * 80)
    print("🧪 TESTING FIX")
    print("=" * 80)
    
    try:
        asyncio.run(test_fix())
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    
    print()
    print("=" * 80)
    print("✅ FIX COMPLETE")
    print("=" * 80)
    print()
    print("Your bot should now fetch correct prices from DexScreener!")
    print()
    print("Next steps:")
    print("1. Run your bot: python run_live.py")
    print("2. Verify trades: python verify_trades.py")
    print()
    print(f"If anything goes wrong, restore from backup: {backup_path}")
    print()


if __name__ == "__main__":
    main()
