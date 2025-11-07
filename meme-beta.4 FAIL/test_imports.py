# test_imports.py
"""Quick test to verify all imports work"""

print("Testing ML Agent...")
from ml_agent.agent import MLAgent
print("✅ ML Agent imports successfully")

print("\nTesting Feature Engineering...")
from feature_engineer import collect_all_features
print("✅ Feature engineering imports successfully")

print("\nTesting Safety Module...")
from safety import calculate_risk_score
print("✅ Safety module imports successfully")

print("\n🎉 ALL IMPORTS WORKING!")
