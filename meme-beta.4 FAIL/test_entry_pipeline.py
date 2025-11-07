# test_entry_pipeline.py
"""
TEST: Full entry pipeline with detailed logging
"""

import asyncio
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from scanner.integrated_scanner import IntegratedScanner
from live_engine.trading_engine import TradingEngine
from ml_agent.agent import MLAgent
from dotenv import load_dotenv
import logging

# Set up detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%H:%M:%S'
)

async def main():
    load_dotenv()
    
    print("=" * 80)
    print("🔍 TESTING FULL ENTRY PIPELINE")
    print("=" * 80)
    print()
    
    # Create components
    print("📦 Creating components...")
    scanner = IntegratedScanner()
    await scanner.initialize()
    
    engine = TradingEngine(
        bankroll=10.0,
        mode='simulate',
        database=None
    )
    await engine.initialize()
    
    print(f"✅ Engine initialized: ${engine.available_capital:.2f} available")
    print(f"✅ Agent mode: {'BOOTSTRAP' if engine.agent.bootstrap_mode else 'AI'}")
    print()
    
    # Scan for tokens
    print("🔍 Scanning for tokens...")
    tokens = await scanner.scan()
    
    if not tokens:
        print("❌ Scanner found NO tokens!")
        print()
        print("This is the problem! Scanner is not finding any tokens.")
        print()
        print("Possible reasons:")
        print("  1. PumpFun API is down")
        print("  2. No new tokens being created")
        print("  3. Scanner filters are too strict")
        print("  4. API keys not working")
        print()
        await scanner.close()
        return
    
    print(f"✅ Scanner found {len(tokens)} tokens")
    print()
    
    # Try to add each token
    for i, token in enumerate(tokens[:5], 1):  # Test first 5
        print(f"{'='*80}")
        print(f"TOKEN {i}: {token.get('symbol', 'UNKNOWN')}")
        print(f"{'='*80}")
        
        mint = token.get('mint', '')
        source = token.get('source', '')
        
        print(f"Mint: {mint[:8]}...")
        print(f"Source: {source}")
        print(f"Liquidity: ${token.get('liquidity_usd', 0):,.0f}")
        print(f"Volume: ${token.get('volume_24h_usd', 0):,.0f}")
        
        if 'bonding_curve_progress' in token:
            print(f"Bonding Progress: {token.get('bonding_curve_progress', 0):.1f}%")
        
        print()
        print("➡️  Adding to engine...")
        
        # Add token
        await engine.add_token(token)
        
        # Check if it was added to watching
        if mint in engine.watching_tokens:
            print("✅ Token added to watching list")
            
            # Try entry decision
            print("➡️  Checking entry decision...")
            await engine._check_entry(mint)
            
            # Check if position opened
            if mint in engine.positions:
                print("🟢 POSITION OPENED!")
                pos = engine.positions[mint]
                print(f"   Amount: ${pos['entry_amount_usd']:.2f}")
                print(f"   Price: ${pos['entry_price']:.8f}")
                print()
            else:
                print("❌ Agent rejected entry")
                
                # Test agent manually to see why
                token_state = engine.watching_tokens[mint]
                token_state['current_price'] = engine.token_states[mint]['current_price']
                engine._enrich_token_metrics(token_state)
                
                should_enter, confidence, details = engine.agent.decide_entry(token_state)
                
                print(f"   Agent said: {'ENTER' if should_enter else 'REJECT'}")
                print(f"   Confidence: {confidence:.2f}")
                
                if not should_enter:
                    print()
                    print("   Likely reasons:")
                    if source == 'pumpfun':
                        progress = token.get('bonding_curve_progress', 0)
                        age = token.get('age_minutes', 0)
                        print(f"     • Progress: {progress:.1f}% (need 5-20%)")
                        print(f"     • Age: {age:.1f}min (need <10min)")
                    else:
                        print(f"     • Liquidity: ${token.get('liquidity_usd', 0):,.0f} (need ≥$5k)")
                        print(f"     • Volume 1h: ${token.get('volume_1h_usd', 0):,.0f} (need ≥$500)")
                
                # Check forced entry
                forced = engine._maybe_force_trending_entry(token_state)
                if forced:
                    print()
                    print("   ⚠️  Would be forced by trending rules!")
                    print(f"      Reason: {forced.get('forced_reason')}")
                
                forced_pf = engine._maybe_force_pumpfun_entry(token_state)
                if forced_pf:
                    print()
                    print("   ⚠️  Would be forced by PumpFun rules!")
                    print(f"      Reason: {forced_pf.get('forced_reason')}")
                
                print()
        else:
            print("❌ Token NOT added to watching (filtered out)")
            
            # Check why
            if source == 'pumpfun':
                progress = token.get('bonding_curve_progress', 0)
                min_progress = engine.min_pumpfun_progress_to_watch
                print(f"   Progress: {progress:.1f}% (need ≥{min_progress:.0f}%)")
                if progress < min_progress:
                    print(f"   → Filtered: Progress too low!")
            
            # Check cooldown
            if engine._is_on_cooldown(mint):
                print(f"   → Filtered: On cooldown (recent loss)")
            
            print()
    
    print("=" * 80)
    print("✅ PIPELINE TEST COMPLETE")
    print("=" * 80)
    print()
    
    stats = engine.get_stats()
    print(f"Final stats:")
    print(f"  Watching: {len(engine.watching_tokens)} tokens")
    print(f"  Positions: {len(engine.positions)}")
    print(f"  Total trades: {stats['total_trades']}")
    print()
    
    if stats['total_trades'] == 0:
        print("🔍 DIAGNOSIS:")
        print()
        if len(tokens) == 0:
            print("  Problem: SCANNER not finding tokens")
            print("  Fix: Check API keys, relax scanner filters")
        elif len(engine.watching_tokens) == 0:
            print("  Problem: ENGINE filtering out all tokens")
            print("  Fix: Lower min_pumpfun_progress_to_watch in .env")
        else:
            print("  Problem: AGENT rejecting all tokens")
            print("  Fix: Relax bootstrap entry rules")
    
    await scanner.close()

if __name__ == "__main__":
    asyncio.run(main())
