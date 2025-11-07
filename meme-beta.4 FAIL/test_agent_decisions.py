# test_agent_decisions.py
"""
TEST: Is the agent rejecting all tokens?
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from ml_agent.agent import MLAgent
from datetime import datetime, timezone

# Create some test tokens (realistic examples)
test_tokens = [
    {
        'mint': 'TEST1',
        'symbol': 'PEPE',
        'source': 'pumpfun',
        'bonding_curve_progress': 12.5,
        'age_minutes': 5,
        'liquidity_usd': 8000,
        'volume_24h_usd': 15000,
        'volume_1h_usd': 800,
        'price_usd': 0.00123,
        'market_cap_usd': 50000,
        'buy_count_24h': 150,
        'sell_count_24h': 80,
        'unique_buyers_24h': 120,
        'unique_sellers_24h': 60,
        'buy_volume_24h': 10000,
        'sell_volume_24h': 5000,
        'price_change_1h': 15.5,
        'price_change_6h': 0,
        'price_change_24h': 0,
    },
    {
        'mint': 'TEST2',
        'symbol': 'DOGE',
        'source': 'birdeye',
        'age_minutes': 25,
        'liquidity_usd': 12000,
        'volume_24h_usd': 35000,
        'volume_1h_usd': 2000,
        'price_usd': 0.00456,
        'market_cap_usd': 120000,
        'buy_count_24h': 300,
        'sell_count_24h': 200,
        'unique_buyers_24h': 200,
        'unique_sellers_24h': 120,
        'buy_volume_24h': 22000,
        'sell_volume_24h': 13000,
        'price_change_1h': 8.2,
        'price_change_6h': 20.0,
        'price_change_24h': 0,
    },
    {
        'mint': 'TEST3',
        'symbol': 'SHIB',
        'source': 'pumpfun',
        'bonding_curve_progress': 85.0,
        'age_minutes': 45,
        'liquidity_usd': 3000,
        'volume_24h_usd': 5000,
        'volume_1h_usd': 200,
        'price_usd': 0.00089,
        'market_cap_usd': 25000,
        'buy_count_24h': 50,
        'sell_count_24h': 60,
        'unique_buyers_24h': 40,
        'unique_sellers_24h': 45,
        'buy_volume_24h': 2500,
        'sell_volume_24h': 2500,
        'price_change_1h': -5.0,
        'price_change_6h': 0,
        'price_change_24h': 0,
    }
]

def main():
    print("=" * 80)
    print("🤖 TESTING AGENT DECISIONS")
    print("=" * 80)
    print()
    
    # Create agent
    agent = MLAgent()
    
    mode = "BOOTSTRAP" if agent.bootstrap_mode else "AI"
    print(f"Agent Mode: {mode}")
    print(f"Trades Learned: {agent.trades_learned}")
    print()
    
    print("Testing with 3 sample tokens...")
    print()
    
    # Test each token
    for i, token in enumerate(test_tokens, 1):
        print(f"{'='*80}")
        print(f"TOKEN {i}: {token['symbol']} ({token['source']})")
        print(f"{'='*80}")
        print(f"Liquidity: ${token['liquidity_usd']:,.0f}")
        print(f"Volume 24h: ${token['volume_24h_usd']:,.0f}")
        print(f"Volume 1h: ${token['volume_1h_usd']:,.0f}")
        print(f"Age: {token['age_minutes']:.0f} minutes")
        if 'bonding_curve_progress' in token:
            print(f"Bonding Progress: {token['bonding_curve_progress']:.1f}%")
        print()
        
        # Ask agent
        should_enter, confidence, details = agent.decide_entry(token)
        
        print(f"DECISION: {'✅ ENTER' if should_enter else '❌ REJECT'}")
        print(f"Confidence: {confidence:.2f}")
        print(f"Position Size: {details.get('position_size_pct', 0)*100:.0f}%")
        
        if not should_enter:
            print()
            print("Why rejected:")
            if token['source'] == 'pumpfun':
                progress = token.get('bonding_curve_progress', 0)
                age = token.get('age_minutes', 0)
                print(f"  • Bonding progress: {progress:.1f}% (need 5-20%)")
                print(f"  • Age: {age:.0f}min (need <10min)")
                if not (5 <= progress <= 20):
                    print(f"  → Progress outside range!")
                if age >= 10:
                    print(f"  → Too old!")
            else:
                liq = token.get('liquidity_usd', 0)
                vol = token.get('volume_1h_usd', 0)
                print(f"  • Liquidity: ${liq:,.0f} (need ≥$5,000)")
                print(f"  • Volume 1h: ${vol:,.0f} (need ≥$500)")
                if liq < 5000:
                    print(f"  → Liquidity too low!")
                if vol < 500:
                    print(f"  → Volume too low!")
        
        print()
    
    print("=" * 80)
    print("✅ AGENT TEST COMPLETE")
    print("=" * 80)
    print()
    
    print("💡 INTERPRETATION:")
    print()
    if agent.bootstrap_mode:
        print("Agent is in BOOTSTRAP mode (using simple rules).")
        print()
        print("Bootstrap rules for entry:")
        print("  PumpFun tokens:")
        print("    - Bonding curve progress: 5-20%")
        print("    - Age: < 10 minutes")
        print()
        print("  Other tokens:")
        print("    - Liquidity: ≥ $5,000")
        print("    - Volume 1h: ≥ $500")
        print()
        print("If all tokens rejected, the rules are likely TOO STRICT.")
        print("Need to either:")
        print("  1. Relax the rules")
        print("  2. Wait for better tokens")
        print("  3. Add more token sources")
    else:
        print("Agent is in AI mode (using trained neural network).")
        print("If rejecting everything, the model may need retraining.")

if __name__ == "__main__":
    main()
