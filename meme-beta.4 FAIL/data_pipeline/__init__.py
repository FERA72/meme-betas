# data_pipeline/__init__.py
"""
Real-time Solana Memecoin Discovery & Triage Pipeline

This package implements a fresh-mint detection system that:
1. Catches tokens at MINT time (via Helius webhooks)
2. Monitors for first liquidity pool creation
3. Runs minimal safety checks
4. Extracts 30+ features
5. Passes to ML model for decision
6. Simulates trades with live data
7. Collects outcomes for training
"""

from .helius_webhook_listener import HeliusWebhookListener
from .token_monitor import TokenMonitor
from .safety_pregate import SafetyPreGate
from .feature_extractor import FeatureExtractor

__all__ = [
    'HeliusWebhookListener',
    'TokenMonitor',
    'SafetyPreGate',
    'FeatureExtractor'
]
