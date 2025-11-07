# feature_engineer/migration_detector.py
"""
MIGRATION DETECTOR - Detects when tokens migrate between pools

What is migration?
- Dev moves liquidity from one pool to another
- Legitimate: Moving from Pump.fun to Raydium (graduation!)
- Scam: Moving liquidity to drain/rug (RUG PULL!)

Example:
- Legit migration: Pump.fun -> Raydium, holders stay, LP increases
- Rug migration: Raydium -> new pool, LP stolen, holders can't sell

This helps us distinguish real migrations from rugs!
"""

from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import numpy as np


def detect_migration(old_pool: Dict, new_pool: Dict, holders_before: List[Dict], 
                     holders_after: List[Dict]) -> Dict[str, Any]:
    """
    Detect and analyze token migration between pools
    
    Checks:
    1. Holder continuity (do same people still hold?)
    2. LP ratio (is LP similar or did it shrink?)
    3. Timing (did it happen suddenly or gradually?)
    4. Price impact (did price crash during migration?)
    
    Args:
        old_pool: Previous pool data with 'liquidity_usd', 'address'
        new_pool: New pool data
        holders_before: List of holders before migration
        holders_after: List of holders after migration
    
    Returns:
        Dictionary with:
        - 'is_migration': True if migration detected
        - 'migration_type': 'GRADUATION' / 'RUG' / 'SUSPICIOUS' / 'UNKNOWN'
        - 'holder_continuity_pct': % of holders that stayed
        - 'lp_ratio': New LP / Old LP
        - 'risk_score': 0-10 (higher = riskier migration)
    """
    # Check if this is actually a migration
    old_liq = old_pool.get('liquidity_usd', 0)
    new_liq = new_pool.get('liquidity_usd', 0)
    
    if old_liq == 0 or new_liq == 0:
        return {
            'is_migration': False,
            'migration_type': 'UNKNOWN',
            'holder_continuity_pct': 0.0,
            'lp_ratio': 0.0,
            'risk_score': 10.0
        }
    
    # Calculate LP ratio
    lp_ratio = new_liq / old_liq
    
    # Calculate holder continuity
    if not holders_before or not holders_after:
        holder_continuity_pct = 0.0
    else:
        # How many old holders are still present?
        old_addresses = set(h.get('address') for h in holders_before)
        new_addresses = set(h.get('address') for h in holders_after)
        
        retained = len(old_addresses & new_addresses)
        holder_continuity_pct = (retained / len(old_addresses)) * 100
    
    # Determine migration type based on metrics
    risk_score = 0.0
    
    # === GRADUATION (Pump.fun -> Raydium) ===
    # Signs: LP increases, holders stay, price stable
    if lp_ratio >= 0.8 and holder_continuity_pct >= 60:
        migration_type = 'GRADUATION'
        risk_score = 2.0  # Low risk
    
    # === RUG PULL ===
    # Signs: LP disappears, holders gone, price crashes
    elif lp_ratio < 0.3 or holder_continuity_pct < 30:
        migration_type = 'RUG'
        risk_score = 10.0  # CRITICAL risk
    
    # === SUSPICIOUS ===
    # Signs: Mixed signals, unclear intent
    elif lp_ratio < 0.6 or holder_continuity_pct < 50:
        migration_type = 'SUSPICIOUS'
        risk_score = 7.0  # High risk
    
    else:
        migration_type = 'UNKNOWN'
        risk_score = 5.0  # Medium risk
    
    # Additional risk factors
    if lp_ratio < 0.5:
        risk_score += 2.0  # LP shrunk significantly
    
    if holder_continuity_pct < 40:
        risk_score += 2.0  # Many holders bailed
    
    risk_score = min(10.0, risk_score)
    
    return {
        'is_migration': True,
        'migration_type': migration_type,
        'holder_continuity_pct': round(holder_continuity_pct, 1),
        'lp_ratio': round(lp_ratio, 3),
        'risk_score': round(risk_score, 1)
    }


def analyze_migration_timing(events: List[Dict]) -> Dict[str, Any]:
    """
    Analyze timing pattern of LP changes
    
    Sudden LP removal = likely rug
    Gradual migration = likely legit
    
    Args:
        events: List of LP events, each with:
                - 'timestamp': When event happened
                - 'type': 'add' or 'remove'
                - 'amount_usd': How much LP changed
    
    Returns:
        Dictionary with timing analysis
    """
    if not events or len(events) < 2:
        return {
            'is_sudden': False,
            'duration_minutes': 0.0,
            'largest_removal_pct': 0.0
        }
    
    # Sort by timestamp
    sorted_events = sorted(events, key=lambda e: e['timestamp'])
    
    # Calculate duration of migration
    first_event = sorted_events[0]['timestamp']
    last_event = sorted_events[-1]['timestamp']
    duration_minutes = (last_event - first_event).total_seconds() / 60
    
    # Find largest single removal
    removals = [e['amount_usd'] for e in events if e['type'] == 'remove']
    total_lp = sum(e['amount_usd'] for e in events if e['type'] == 'add')
    
    if removals and total_lp > 0:
        largest_removal = max(removals)
        largest_removal_pct = (largest_removal / total_lp) * 100
    else:
        largest_removal_pct = 0.0
    
    # Sudden if:
    # - Duration < 5 minutes
    # - Single removal > 80% of LP
    is_sudden = (duration_minutes < 5 or largest_removal_pct > 80)
    
    return {
        'is_sudden': is_sudden,
        'duration_minutes': round(duration_minutes, 1),
        'largest_removal_pct': round(largest_removal_pct, 1),
        'event_count': len(events)
    }


def calculate_migration_health_score(
    holder_continuity: float,
    lp_ratio: float,
    price_impact: float,
    is_sudden: bool
) -> float:
    """
    Calculate overall migration health score (0-10)
    
    Higher = healthier migration (safe to stay in)
    Lower = suspicious migration (exit now!)
    
    Args:
        holder_continuity: % of holders that stayed (0-100)
        lp_ratio: New LP / Old LP
        price_impact: Price change during migration (%)
        is_sudden: Was migration sudden?
    
    Returns:
        Score 0-10 (10 = very healthy, 0 = definite rug)
    """
    score = 10.0  # Start at perfect
    
    # Penalize holder loss
    if holder_continuity < 30:
        score -= 5.0
    elif holder_continuity < 50:
        score -= 3.0
    elif holder_continuity < 70:
        score -= 1.5
    
    # Penalize LP loss
    if lp_ratio < 0.3:
        score -= 4.0
    elif lp_ratio < 0.6:
        score -= 2.0
    elif lp_ratio < 0.8:
        score -= 1.0
    
    # Penalize price crash
    if price_impact < -50:  # Price crashed 50%+
        score -= 3.0
    elif price_impact < -20:
        score -= 1.5
    
    # Penalize sudden migrations
    if is_sudden:
        score -= 2.0
    
    return max(0.0, min(10.0, round(score, 1)))


def detect_pump_fun_graduation(token: Dict, pools: List[Dict]) -> Dict[str, bool]:
    """
    Specifically detect Pump.fun graduation to Raydium
    
    Pump.fun graduation is USUALLY a good sign:
    - Token hit 100% bonding curve
    - Automatically moved to Raydium
    - Usually means demand is high
    
    Returns:
        Dictionary with:
        - 'is_graduated': True if graduated from Pump.fun
        - 'bonding_curve_completed': Did it hit 100%?
        - 'raydium_pool_exists': Is there a Raydium pool?
    """
    # Check if token source was Pump.fun
    source = token.get('source', '')
    is_pumpfun = 'pumpfun' in source.lower()
    
    # Check bonding curve progress
    bc_progress = token.get('bonding_curve_progress', 0)
    bonding_curve_completed = bc_progress >= 100
    
    # Check if Raydium pool exists
    raydium_pool_exists = any(
        'raydium' in p.get('dex', '').lower() 
        for p in pools
    )
    
    # Graduated if:
    # - Was on Pump.fun
    # - Bonding curve hit 100%
    # - Now has Raydium pool
    is_graduated = (is_pumpfun and bonding_curve_completed and raydium_pool_exists)
    
    return {
        'is_graduated': is_graduated,
        'bonding_curve_completed': bonding_curve_completed,
        'raydium_pool_exists': raydium_pool_exists
    }


# Example usage for REPLACE ME:
"""
# When you detect pool changes:

old_pool = token.get('previous_pool', {})
new_pool = token.get('current_pool', {})
holders_before = token.get('holders_snapshot_before', [])
holders_after = token.get('holders', [])

# Detect migration
migration = detect_migration(old_pool, new_pool, holders_before, holders_after)

if migration['is_migration']:
    print(f"🔄 MIGRATION DETECTED!")
    print(f"   Type: {migration['migration_type']}")
    print(f"   Holder continuity: {migration['holder_continuity_pct']:.1f}%")
    print(f"   LP ratio: {migration['lp_ratio']:.2f}x")
    print(f"   Risk score: {migration['risk_score']}/10")
    
    if migration['migration_type'] == 'RUG':
        print(f"❌ RUG DETECTED - EXIT NOW!")
    elif migration['migration_type'] == 'GRADUATION':
        print(f"✅ Legitimate graduation - BULLISH!")

# Check if Pump.fun graduation
graduation = detect_pump_fun_graduation(token, pools)
if graduation['is_graduated']:
    print(f"🎓 Token graduated from Pump.fun!")

# Analyze timing
lp_events = token.get('lp_events', [])
timing = analyze_migration_timing(lp_events)
if timing['is_sudden']:
    print(f"⚠️  SUDDEN migration detected! Duration: {timing['duration_minutes']} min")

# Calculate health score
health_score = calculate_migration_health_score(
    holder_continuity=migration['holder_continuity_pct'],
    lp_ratio=migration['lp_ratio'],
    price_impact=token.get('price_change_1h', 0),
    is_sudden=timing['is_sudden']
)
print(f"Migration health: {health_score}/10")

# Use in ML features:
features['has_migrated'] = 1.0 if migration['is_migration'] else 0.0
features['migration_is_rug'] = 1.0 if migration['migration_type'] == 'RUG' else 0.0
features['migration_holder_continuity'] = migration['holder_continuity_pct']
features['migration_health'] = health_score
features['is_pumpfun_graduation'] = 1.0 if graduation['is_graduated'] else 0.0
"""
