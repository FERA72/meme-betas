# check_ai_status.py
"""
CHECK IF YOUR AI IS ENABLED

Quick script to check if AI model is loaded and working
"""

from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent))

from model_core.ai_decision import AIDecisionMaker

print("\n" + "=" * 70)
print("🔍 CHECKING AI STATUS")
print("=" * 70)

# Initialize AI
ai = AIDecisionMaker()

# Check if model is loaded
if ai.has_model():
    print("\n✅ AI IS ENABLED!")
    print("\n📊 AI Model Info:")
    info = ai.get_model_info()
    for key, value in info.items():
        print(f"   {key}: {value}")
    
    print("\n✅ Your bot is using AI to make trading decisions!")
    print("   The AI learned from past trading data and will:")
    print("   - Identify profitable patterns")
    print("   - Avoid risky tokens")
    print("   - Make BUY/HOLD/SELL decisions")
    
    print("\n🎯 Current Settings:")
    print(f"   Min Confidence: 35% (aggressive)")
    print(f"   This means AI will accept trades at 35% confidence or higher")
    
else:
    print("\n❌ AI IS NOT ENABLED")
    print("\n📁 Checking for model files...")
    
    models_dir = Path("./models")
    models_backup = Path("./models_BACKUP")
    
    if models_backup.exists() and not models_dir.exists():
        print("\n⚠️  AI model is DISABLED (models folder renamed)")
        print("\n🔧 To ENABLE AI:")
        print("   1. Rename: models_BACKUP → models")
        print("   2. Restart bot: python run_live.py")
        
    elif not models_dir.exists():
        print("\n⚠️  No AI model found")
        print("\n🔧 To ENABLE AI:")
        print("   1. Train a model: python cli.py train --days 7")
        print("   2. This will take 5-30 minutes")
        print("   3. Then restart bot: python run_live.py")
        
    else:
        print("\n⚠️  Models folder exists but no model loaded")
        print("   The models folder might be empty or corrupted")
        print("\n🔧 To FIX:")
        print("   1. Train a new model: python cli.py train --days 7")
        print("   2. Restart bot: python run_live.py")

print("\n" + "=" * 70)

# Test AI with sample token
if ai.has_model():
    print("\n🧪 TESTING AI WITH SAMPLE TOKEN:")
    print("=" * 70)
    
    test_token = {
        'score': 42.5,
        'liquidity': 2500,
        'market_cap': 150000,
        'fdv': 200000,
        'vol_24h_usd': 50000,
        'price': 0.00001234,
        'holders': 150,
        'buys_1h': 45,
        'sells_1h': 30,
    }
    
    print(f"\nTest Token:")
    print(f"   Score: {test_token['score']}")
    print(f"   Liquidity: ${test_token['liquidity']:,.0f}")
    print(f"   Market Cap: ${test_token['market_cap']:,.0f}")
    
    should_enter, confidence, reason = ai.should_enter(test_token, min_confidence=0.35)
    
    print(f"\n🧠 AI Decision:")
    print(f"   Confidence: {confidence:.0%}")
    print(f"   Reason: {reason}")
    
    if should_enter:
        print(f"   ✅ RESULT: Would ENTER this trade!")
    else:
        print(f"   ⏸️  RESULT: Would SKIP this trade")
    
    print("\n" + "=" * 70)
