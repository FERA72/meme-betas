"""
STRATEGY SIMULATOR - Generates Training Data (FIXED)

KEY CHANGE: Strategies now ENTER LIBERALLY (score > 30) during simulation.
Then ML learns which entries were PROFITABLE vs UNPROFITABLE.

This way the model learns: "score > 30 is necessary, but what else makes it good?"
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from db import database as db
import json


class Position:
    """Position during simulation"""
    
    def __init__(self, mint: str, entry_mc: float, entry_time: datetime, entry_idx: int, strategy: str):
        self.mint = mint
        self.entry_mc = entry_mc
        self.entry_time = entry_time
        self.entry_idx = entry_idx  # Index in dataframe
        self.strategy = strategy
        self.amount_remaining = 1.0
        self.realized_pnl = 0.0
        self.peak_mc = entry_mc
        self.exits = []


class TradingStrategy:
    """Base strategy - LIBERAL ENTRY, learns from outcomes"""
    
    def __init__(self, name: str, entry_score_threshold: float = 30):
        self.name = name
        self.entry_score_threshold = entry_score_threshold
        self.training_examples = []
    
    def should_enter(self, features: Dict, existing_positions: List[Position]) -> bool:
        """
        LIBERAL ENTRY CONDITIONS (intentionally loose!)
        
        Enter if:
        - Score > threshold (default 30)
        - Liquidity > $1000 (basic safety)
        - Not already in position (unless multi-entry strategy)
        
        This generates MANY entries - some good, some bad.
        ML will learn which features make good vs bad entries!
        """
        score = features.get('score', 0)
        liq = features.get('liq_usd', 0)
        mint = features.get('mint')
        
        # Basic threshold - INTENTIONALLY LOW
        if score < self.entry_score_threshold:
            return False
        
        if liq < 1000:  # Minimum liquidity
            return False
        
        # Check if already in position
        if not self.allows_multiple_entries():
            existing = [p for p in existing_positions if p.mint == mint]
            if len(existing) > 0:
                return False
        
        # ENTER! Let the outcomes teach us if this was good or bad
        return True
    
    def allows_multiple_entries(self) -> bool:
        """Most strategies: one position per coin"""
        return False
    
    def decide_action(
        self,
        position: Position,
        current_mc: float,
        current_features: Dict,
        time_held_min: float
    ) -> Tuple[str, float]:
        """
        Decide exit action
        
        Returns: (action, amount)
        - action: "HOLD", "SELL_25", "SELL_50", "SELL_100"
        - amount: fraction to sell
        """
        raise NotImplementedError
    
    def create_training_example(
        self,
        features: Dict,
        action: str,
        position: Optional[Position],
        current_mc: float,
        future_outcome: Dict
    ):
        """Create ML training example"""
        
        # Position state
        if position:
            profit_pct = ((current_mc - position.entry_mc) / position.entry_mc) * 100
            time_held = (features['timestamp'] - position.entry_time).total_seconds() / 60
            
            position_state = {
                'in_position': 1,
                'entry_mc': position.entry_mc,
                'current_pnl_pct': profit_pct,
                'time_held_min': time_held,
                'amount_remaining': position.amount_remaining,
                'peak_profit_pct': ((position.peak_mc - position.entry_mc) / position.entry_mc) * 100
            }
        else:
            position_state = {
                'in_position': 0,
                'entry_mc': 0,
                'current_pnl_pct': 0,
                'time_held_min': 0,
                'amount_remaining': 0,
                'peak_profit_pct': 0
            }
        
        # Combine everything
        example = {
            # Market features
            'mint': features.get('mint'),
            'timestamp': features.get('timestamp'),
            'score': features.get('score', 0),
            'liq_usd': features.get('liq_usd', 0),
            'market_cap': current_mc,
            'fdv': features.get('fdv', 0),
            'age_min': features.get('age_min', 0),
            'vol_5m_usd': features.get('vol_5m_usd', 0),
            'vol_15m_usd': features.get('vol_15m_usd', 0),
            'vol_1h_usd': features.get('vol_1h_usd', 0),
            'buys_5m': features.get('buys_5m', 0),
            'sells_5m': features.get('sells_5m', 0),
            'buy_sell_ratio_tx': features.get('buy_sell_ratio_tx', 1.0),
            'holders': features.get('holders', 0),
            'top5_pct': features.get('top5_pct', 0),
            
            # Position features
            **position_state,
            
            # Action
            'action': action,
            'strategy': self.name,
            
            # Future outcome (how good was this decision?)
            'future_max_mc': future_outcome.get('max_mc', current_mc),
            'future_5min_mc': future_outcome.get('mc_5min', current_mc),
            'future_15min_mc': future_outcome.get('mc_15min', current_mc),
            'future_30min_mc': future_outcome.get('mc_30min', current_mc),
            'outcome_quality': future_outcome.get('quality', 5)
        }
        
        self.training_examples.append(example)


class QuickFlipStrategy(TradingStrategy):
    """Exit at +30% or -10%"""
    
    def __init__(self):
        super().__init__("Quick Flip", entry_score_threshold=30)
    
    def decide_action(self, position, current_mc, current_features, time_held_min):
        profit_pct = ((current_mc - position.entry_mc) / position.entry_mc) * 100
        
        if current_mc > position.peak_mc:
            position.peak_mc = current_mc
        
        if profit_pct >= 30:
            return "SELL_100", 1.0
        elif profit_pct <= -10:
            return "SELL_100", 1.0
        elif time_held_min >= 60:
            return "SELL_100", 1.0
        
        return "HOLD", 0.0


class RunnerStrategy(TradingStrategy):
    """50% at 2x, hold rest"""
    
    def __init__(self):
        super().__init__("Runner", entry_score_threshold=30)
        self.took_first_profit = set()
    
    def decide_action(self, position, current_mc, current_features, time_held_min):
        profit_pct = ((current_mc - position.entry_mc) / position.entry_mc) * 100
        
        if current_mc > position.peak_mc:
            position.peak_mc = current_mc
        
        key = f"{position.mint}_{position.entry_idx}"
        
        if profit_pct >= 100 and key not in self.took_first_profit:
            self.took_first_profit.add(key)
            return "SELL_50", 0.5
        
        if key in self.took_first_profit:
            if profit_pct >= 200:
                return "SELL_100", 1.0
            
            peak_profit = ((position.peak_mc - position.entry_mc) / position.entry_mc) * 100
            if peak_profit > 100 and profit_pct < peak_profit - 15:
                return "SELL_100", 1.0
        
        if profit_pct <= -12:
            return "SELL_100", 1.0
        
        if time_held_min >= 120:
            return "SELL_100", 1.0
        
        return "HOLD", 0.0


class ScalperStrategy(TradingStrategy):
    """Quick 15% profit"""
    
    def __init__(self):
        super().__init__("Scalper", entry_score_threshold=30)
    
    def decide_action(self, position, current_mc, current_features, time_held_min):
        profit_pct = ((current_mc - position.entry_mc) / position.entry_mc) * 100
        
        if profit_pct >= 15:
            return "SELL_100", 1.0
        elif profit_pct <= -5:
            return "SELL_100", 1.0
        elif time_held_min >= 30:
            return "SELL_100", 1.0
        
        return "HOLD", 0.0


class ConservativeStrategy(TradingStrategy):
    """50% target, 10% stop"""
    
    def __init__(self):
        super().__init__("Conservative", entry_score_threshold=35)  # Slightly higher threshold
    
    def decide_action(self, position, current_mc, current_features, time_held_min):
        profit_pct = ((current_mc - position.entry_mc) / position.entry_mc) * 100
        
        if profit_pct >= 50:
            return "SELL_100", 1.0
        elif profit_pct <= -10:
            return "SELL_100", 1.0
        elif time_held_min >= 90:
            return "SELL_100", 1.0
        
        return "HOLD", 0.0


class MomentumStrategy(TradingStrategy):
    """Partial exits at milestones"""
    
    def __init__(self):
        super().__init__("Momentum", entry_score_threshold=30)
        self.exits_taken = {}
    
    def decide_action(self, position, current_mc, current_features, time_held_min):
        profit_pct = ((current_mc - position.entry_mc) / position.entry_mc) * 100
        
        if current_mc > position.peak_mc:
            position.peak_mc = current_mc
        
        key = f"{position.mint}_{position.entry_idx}"
        
        if key not in self.exits_taken:
            self.exits_taken[key] = []
        
        exits = self.exits_taken[key]
        
        if profit_pct >= 50 and 'first' not in exits:
            self.exits_taken[key].append('first')
            return "SELL_25", 0.25
        
        if profit_pct >= 100 and 'second' not in exits:
            self.exits_taken[key].append('second')
            return "SELL_25", 0.25
        
        if len(exits) >= 2:
            peak_profit = ((position.peak_mc - position.entry_mc) / position.entry_mc) * 100
            if peak_profit > 100 and profit_pct < peak_profit - 10:
                return "SELL_100", 1.0
        
        if profit_pct <= -12:
            return "SELL_100", 1.0
        
        return "HOLD", 0.0


def simulate_strategies(days: int = 7) -> List[Dict]:
    """
    Simulate strategies on historical data
    
    GENERATES MANY ENTRIES (liberal thresholds)
    ML will learn which entries were good/bad
    """
    print("=" * 80)
    print("🎮 STRATEGY SIMULATION - Generating Training Data")
    print("=" * 80)
    
    # Initialize strategies
    strategies = [
        QuickFlipStrategy(),
        RunnerStrategy(),
        ScalperStrategy(),
        ConservativeStrategy(),
        MomentumStrategy()
    ]
    
    print(f"\n📋 Strategies: {len(strategies)}")
    for s in strategies:
        print(f"   - {s.name} (enters if score > {s.entry_score_threshold})")
    
    # Load historical data
    print(f"\n📂 Loading {days} days of historical data...")
    
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)
    
    query = """
        SELECT 
            tf.*,
            c.mint,
            c.symbol
        FROM token_features tf
        JOIN coins c ON c.id = tf.coin_id
        WHERE tf.created_at >= %s AND tf.created_at <= %s
        ORDER BY tf.created_at ASC
    """
    
    features = db.query(query, (start_time, end_time))
    
    if not features:
        print("❌ No historical data found!")
        return []
    
    df = pd.DataFrame(features)
    df['timestamp'] = pd.to_datetime(df['created_at'])
    
    print(f"✅ Loaded {len(df)} market snapshots")
    print(f"   Unique tokens: {df['mint'].nunique()}")
    
    # Simulate each strategy
    all_examples = []
    
    print(f"\n🎮 Simulating strategies...")
    
    unique_mints = df['mint'].unique()
    print(f"   Processing {len(unique_mints)} tokens...")
    
    for i, mint in enumerate(unique_mints):
        if i % 10 == 0:
            print(f"   Progress: {i}/{len(unique_mints)} tokens...")
        
        token_data = df[df['mint'] == mint].sort_values('timestamp').reset_index(drop=True)
        
        if len(token_data) < 5:
            continue
        
        # Simulate each strategy on this token
        for strategy in strategies:
            examples = simulate_strategy_on_token(strategy, token_data)
            all_examples.extend(examples)
    
    print(f"\n✅ Generated {len(all_examples)} training examples")
    
    # Show distribution
    if all_examples:
        df_examples = pd.DataFrame(all_examples)
        print(f"\n📊 Action Distribution:")
        for action in ['BUY', 'HOLD', 'SELL_25', 'SELL_50', 'SELL_100']:
            count = len(df_examples[df_examples['action'] == action])
            pct = count / len(df_examples) * 100 if len(df_examples) > 0 else 0
            print(f"   {action}: {count} ({pct:.1f}%)")
        
        print(f"\n📊 Entry Score Distribution:")
        buy_examples = df_examples[df_examples['action'] == 'BUY']
        if len(buy_examples) > 0:
            print(f"   Min score: {buy_examples['score'].min():.1f}")
            print(f"   Avg score: {buy_examples['score'].mean():.1f}")
            print(f"   Max score: {buy_examples['score'].max():.1f}")
            
            # Show outcome distribution for BUY actions
            print(f"\n📊 Entry Outcomes:")
            profitable = len(buy_examples[buy_examples['outcome_quality'] >= 6])
            print(f"   Good entries: {profitable} ({profitable/len(buy_examples)*100:.1f}%)")
            print(f"   Bad entries: {len(buy_examples)-profitable} ({(len(buy_examples)-profitable)/len(buy_examples)*100:.1f}%)")
    
    return all_examples


def simulate_strategy_on_token(strategy: TradingStrategy, token_data: pd.DataFrame) -> List[Dict]:
    """
    Simulate one strategy on one token
    
    Returns list of training examples
    """
    examples = []
    position = None
    
    for idx in range(len(token_data)):
        row = token_data.iloc[idx]
        features = row.to_dict()
        current_mc = features.get('market_cap', 0)
        
        if current_mc <= 0:
            continue  # Skip if no MC data
        
        timestamp = features['timestamp']
        
        # If no position, check entry
        if position is None or position.amount_remaining <= 0.01:
            if strategy.should_enter(features, [position] if position else []):
                # ENTER!
                position = Position(
                    mint=features['mint'],
                    entry_mc=current_mc,
                    entry_time=timestamp,
                    entry_idx=idx,
                    strategy=strategy.name
                )
                
                # Create BUY training example
                future_outcome = calculate_future_outcome(token_data, idx)
                strategy.create_training_example(
                    features=features,
                    action="BUY",
                    position=None,
                    current_mc=current_mc,
                    future_outcome=future_outcome
                )
                
                if strategy.training_examples:
                    examples.append(strategy.training_examples[-1])
        
        # If we have position, decide action
        else:
            time_held_min = (timestamp - position.entry_time).total_seconds() / 60
            action, amount = strategy.decide_action(position, current_mc, features, time_held_min)
            
            # Create training example
            future_outcome = calculate_future_outcome(token_data, idx)
            strategy.create_training_example(
                features=features,
                action=action,
                position=position,
                current_mc=current_mc,
                future_outcome=future_outcome
            )
            
            if strategy.training_examples:
                examples.append(strategy.training_examples[-1])
            
            # Execute action
            if action != "HOLD":
                position.amount_remaining *= (1 - amount)
                if position.amount_remaining <= 0.01:
                    position = None
    
    return examples


def calculate_future_outcome(token_data: pd.DataFrame, current_idx: int) -> Dict:
    """Calculate what happens in the future"""
    
    if current_idx >= len(token_data) - 1:
        current_mc = token_data.iloc[current_idx].get('market_cap', 0)
        return {
            'max_mc': current_mc,
            'mc_5min': current_mc,
            'mc_15min': current_mc,
            'mc_30min': current_mc,
            'quality': 5
        }
    
    current_row = token_data.iloc[current_idx]
    current_mc = current_row.get('market_cap', 0)
    current_time = current_row['timestamp']
    
    future_rows = token_data.iloc[current_idx + 1:]
    
    if len(future_rows) == 0 or current_mc == 0:
        return {
            'max_mc': current_mc,
            'mc_5min': current_mc,
            'mc_15min': current_mc,
            'mc_30min': current_mc,
            'quality': 5
        }
    
    max_mc = future_rows['market_cap'].max()
    
    # Find MC at specific time intervals
    mc_5min = current_mc
    mc_15min = current_mc
    mc_30min = current_mc
    
    for idx, row in future_rows.iterrows():
        time_diff = (row['timestamp'] - current_time).total_seconds() / 60
        
        if time_diff >= 5 and mc_5min == current_mc:
            mc_5min = row['market_cap']
        if time_diff >= 15 and mc_15min == current_mc:
            mc_15min = row['market_cap']
        if time_diff >= 30 and mc_30min == current_mc:
            mc_30min = row['market_cap']
            break
    
    # Calculate outcome quality (0-10)
    change_pct = ((max_mc - current_mc) / current_mc) * 100 if current_mc > 0 else 0
    
    if change_pct > 100:
        quality = 10
    elif change_pct > 50:
        quality = 9
    elif change_pct > 20:
        quality = 7
    elif change_pct > 0:
        quality = 6
    elif change_pct > -10:
        quality = 4
    elif change_pct > -20:
        quality = 3
    else:
        quality = 1
    
    return {
        'max_mc': max_mc,
        'mc_5min': mc_5min,
        'mc_15min': mc_15min,
        'mc_30min': mc_30min,
        'quality': quality
    }


if __name__ == "__main__":
    # Test
    examples = simulate_strategies(days=1)
    
    if examples:
        print(f"\n✅ Success! Generated {len(examples)} training examples")
        print(f"\nSample example:")
        print(f"  Score: {examples[0]['score']}")
        print(f"  Action: {examples[0]['action']}")
        print(f"  Outcome quality: {examples[0]['outcome_quality']}/10")
    else:
        print("\n❌ No examples generated. Check your database has data!")
