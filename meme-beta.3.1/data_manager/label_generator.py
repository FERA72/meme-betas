"""
LABEL GENERATOR - Generate Training Labels from Historical Data

This module computes ground truth labels from historical price data.
These labels tell the model what SHOULD have been done at each point.

LABEL TYPES:
1. Future returns (5m, 15m, 30m, 1h, 4h)
2. Binary outcomes (is_pump, is_rug, is_profitable)
3. Max return achieved
4. Max drawdown experienced

CRITICAL: Labels are computed using FUTURE data (what happened AFTER decision).
But training uses PAST features (what was known BEFORE decision).
This maintains causality!
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
from db import database as db


class LabelGenerator:
    """
    Generates training labels from historical price data.
    """
    
    def __init__(
        self,
        pump_threshold: float = 0.20,  # 20% gain = pump
        rug_drop_threshold: float = -0.50,  # 50% drop = likely rug
        rug_timeframe_minutes: int = 60  # Within 1 hour
    ):
        """
        Initialize label generator.
        
        Args:
            pump_threshold: % gain to classify as pump
            rug_drop_threshold: % drop to classify as rug
            rug_timeframe_minutes: Timeframe to check for rug
        """
        self.pump_threshold = pump_threshold
        self.rug_drop_threshold = rug_drop_threshold
        self.rug_timeframe_minutes = rug_timeframe_minutes
        
        print(f"📊 Label Generator initialized")
        print(f"   Pump threshold: {pump_threshold*100:.0f}%")
        print(f"   Rug threshold: {rug_drop_threshold*100:.0f}%")
        print(f"   Rug timeframe: {rug_timeframe_minutes} minutes")
    
    def compute_future_returns(
        self,
        prices: pd.Series,
        timestamps: pd.Series,
        current_idx: int
    ) -> Dict[str, float]:
        """
        Compute returns at different future time horizons.
        
        Args:
            prices: Series of prices
            timestamps: Series of timestamps
            current_idx: Current position in series
            
        Returns:
            Dictionary with future returns
        """
        if current_idx >= len(prices) - 1:
            # At end of data, no future returns
            return {
                'return_5m': 0.0,
                'return_15m': 0.0,
                'return_30m': 0.0,
                'return_1h': 0.0,
                'return_4h': 0.0
            }
        
        current_price = prices.iloc[current_idx]
        current_time = timestamps.iloc[current_idx]
        
        if current_price <= 0:
            # Invalid price
            return {
                'return_5m': 0.0,
                'return_15m': 0.0,
                'return_30m': 0.0,
                'return_1h': 0.0,
                'return_4h': 0.0
            }
        
        # Define time windows (in minutes)
        windows = {
            'return_5m': 5,
            'return_15m': 15,
            'return_30m': 30,
            'return_1h': 60,
            'return_4h': 240
        }
        
        returns = {}
        
        for label_name, minutes in windows.items():
            target_time = current_time + timedelta(minutes=minutes)
            
            # Find closest future price
            future_mask = timestamps > current_time
            if future_mask.any():
                future_times = timestamps[future_mask]
                future_prices = prices[future_mask]
                
                # Find closest to target time
                time_diffs = abs((future_times - target_time).dt.total_seconds())
                
                if len(time_diffs) > 0:
                    closest_idx = time_diffs.idxmin()
                    future_price = future_prices[closest_idx]
                    
                    # Calculate return
                    ret = (future_price - current_price) / current_price
                    returns[label_name] = float(ret)
                else:
                    returns[label_name] = 0.0
            else:
                returns[label_name] = 0.0
        
        return returns
    
    def compute_max_metrics(
        self,
        prices: pd.Series,
        timestamps: pd.Series,
        current_idx: int,
        window_minutes: int = 240
    ) -> Dict[str, float]:
        """
        Compute maximum return and drawdown within time window.
        
        Args:
            prices: Series of prices
            timestamps: Series of timestamps
            current_idx: Current position
            window_minutes: Time window to look ahead
            
        Returns:
            Dictionary with max return and drawdown
        """
        if current_idx >= len(prices) - 1:
            return {
                'max_return': 0.0,
                'max_return_time': 0,
                'max_drawdown': 0.0,
                'max_drawdown_time': 0
            }
        
        current_price = prices.iloc[current_idx]
        current_time = timestamps.iloc[current_idx]
        end_time = current_time + timedelta(minutes=window_minutes)
        
        if current_price <= 0:
            return {
                'max_return': 0.0,
                'max_return_time': 0,
                'max_drawdown': 0.0,
                'max_drawdown_time': 0
            }
        
        # Get future prices within window
        future_mask = (timestamps > current_time) & (timestamps <= end_time)
        
        if not future_mask.any():
            return {
                'max_return': 0.0,
                'max_return_time': 0,
                'max_drawdown': 0.0,
                'max_drawdown_time': 0
            }
        
        future_prices = prices[future_mask]
        future_times = timestamps[future_mask]
        
        # Calculate returns for all future prices
        returns = (future_prices - current_price) / current_price
        
        # Find max return
        max_return = returns.max()
        max_return_idx = returns.idxmax()
        max_return_time = int((future_times[max_return_idx] - current_time).total_seconds() / 60)
        
        # Find max drawdown
        min_return = returns.min()
        min_return_idx = returns.idxmin()
        max_drawdown = min_return
        max_drawdown_time = int((future_times[min_return_idx] - current_time).total_seconds() / 60)
        
        return {
            'max_return': float(max_return),
            'max_return_time': max_return_time,
            'max_drawdown': float(max_drawdown),
            'max_drawdown_time': max_drawdown_time
        }
    
    def detect_rug(
        self,
        prices: pd.Series,
        timestamps: pd.Series,
        liquidity: pd.Series,
        current_idx: int
    ) -> bool:
        """
        Detect if a rug pull happens after this point.
        
        A rug is characterized by:
        - Rapid price drop (>50%)
        - Liquidity drain
        - Within short timeframe
        
        Args:
            prices: Series of prices
            timestamps: Series of timestamps
            liquidity: Series of liquidity values
            current_idx: Current position
            
        Returns:
            True if rug detected
        """
        if current_idx >= len(prices) - 1:
            return False
        
        current_price = prices.iloc[current_idx]
        current_time = timestamps.iloc[current_idx]
        end_time = current_time + timedelta(minutes=self.rug_timeframe_minutes)
        
        if current_price <= 0:
            return False
        
        # Get future data within rug timeframe
        future_mask = (timestamps > current_time) & (timestamps <= end_time)
        
        if not future_mask.any():
            return False
        
        future_prices = prices[future_mask]
        future_liq = liquidity[future_mask] if liquidity is not None and len(liquidity) > 0 else None
        
        # Check for severe price drop
        min_future_price = future_prices.min()
        price_drop = (min_future_price - current_price) / current_price
        
        if price_drop <= self.rug_drop_threshold:
            return True  # Price crashed
        
        # Check for liquidity drain
        if future_liq is not None and len(future_liq) > 0:
            current_liq = liquidity.iloc[current_idx]
            min_future_liq = future_liq.min()
            
            if current_liq > 0:
                liq_drop = (min_future_liq - current_liq) / current_liq
                
                if liq_drop <= -0.50:  # 50% liquidity drain
                    return True
        
        return False
    
    def generate_labels_for_coin(
        self,
        mint: str,
        coin_data: pd.DataFrame
    ) -> pd.DataFrame:
        """
        Generate all labels for a specific coin.
        
        Args:
            mint: Coin mint address
            coin_data: DataFrame with price history (timestamp, price, liquidity)
            
        Returns:
            DataFrame with labels for each timestamp
        """
        if coin_data.empty:
            return pd.DataFrame()
        
        # Sort by timestamp
        coin_data = coin_data.sort_values('timestamp').reset_index(drop=True)
        
        labels_list = []
        
        # For each point in time, compute labels
        for idx in range(len(coin_data)):
            timestamp = coin_data['timestamp'].iloc[idx]
            
            # Compute future returns
            returns = self.compute_future_returns(
                coin_data['price'],
                coin_data['timestamp'],
                idx
            )
            
            # Compute max metrics
            max_metrics = self.compute_max_metrics(
                coin_data['price'],
                coin_data['timestamp'],
                idx
            )
            
            # Detect rug
            is_rug = self.detect_rug(
                coin_data['price'],
                coin_data['timestamp'],
                coin_data.get('liquidity', pd.Series()),
                idx
            )
            
            # Create label record
            label = {
                'mint': mint,
                'timestamp': timestamp,
                **returns,
                **max_metrics,
                'is_rug': is_rug,
                'is_pump': max_metrics['max_return'] >= self.pump_threshold,
                'is_profitable_5m': returns['return_5m'] > 0.05,  # 5% profit
                'is_profitable_15m': returns['return_15m'] > 0.05,
                'is_profitable_30m': returns['return_30m'] > 0.05,
                'is_profitable_1h': returns['return_1h'] > 0.05
            }
            
            labels_list.append(label)
        
        return pd.DataFrame(labels_list)
    
    def generate_and_save_labels(
        self,
        start_time: datetime = None,
        end_time: datetime = None,
        batch_size: int = 100
    ) -> int:
        """
        Generate labels for all coins and save to database.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            batch_size: Number of coins to process at once
            
        Returns:
            Number of labels generated
        """
        print(f"\n🏷️  Generating labels...")
        print("=" * 60)
        
        # Get all coins
        coins = db.get_coins(limit=10000)
        
        if not coins:
            print("❌ No coins found in database")
            return 0
        
        print(f"Found {len(coins)} coins")
        
        total_labels = 0
        
        # Process each coin
        for i, coin in enumerate(coins):
            mint = coin['mint']
            
            if (i + 1) % 10 == 0:
                print(f"Progress: {i+1}/{len(coins)} coins processed...")
            
            # Get candle data for this coin
            candles_query = """
                SELECT timestamp, close_price as price, volume
                FROM candles
                WHERE mint = %s
            """
            
            if start_time:
                candles_query += f" AND timestamp >= '{start_time}'"
            if end_time:
                candles_query += f" AND timestamp <= '{end_time}'"
            
            candles_query += " ORDER BY timestamp ASC"
            
            candles = db.query(candles_query, (mint,))
            
            if not candles or len(candles) < 10:
                # Not enough data
                continue
            
            candle_df = pd.DataFrame(candles)
            
            # Get liquidity data
            features_query = """
                SELECT timestamp, liquidity_usd as liquidity
                FROM features
                WHERE mint = %s
            """
            
            if start_time:
                features_query += f" AND timestamp >= '{start_time}'"
            if end_time:
                features_query += f" AND timestamp <= '{end_time}'"
            
            features_query += " ORDER BY timestamp ASC"
            
            features = db.query(features_query, (mint,))
            
            if features:
                features_df = pd.DataFrame(features)
                
                # Merge with candles
                coin_data = pd.merge(
                    candle_df,
                    features_df,
                    on='timestamp',
                    how='left'
                )
            else:
                coin_data = candle_df
                coin_data['liquidity'] = 0
            
            # Generate labels
            labels_df = self.generate_labels_for_coin(mint, coin_data)
            
            if labels_df.empty:
                continue
            
            # Save to database
            for _, label_row in labels_df.iterrows():
                insert_query = """
                    INSERT INTO labels (
                        mint, timestamp, return_5m, return_15m, return_30m,
                        return_1h, return_4h, max_return, max_return_time,
                        max_drawdown, max_drawdown_time, is_profitable_5m,
                        is_profitable_15m, is_profitable_30m, is_profitable_1h,
                        is_pump, is_rug
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (mint, timestamp) DO UPDATE SET
                        return_5m = EXCLUDED.return_5m,
                        return_15m = EXCLUDED.return_15m,
                        is_pump = EXCLUDED.is_pump,
                        is_rug = EXCLUDED.is_rug
                """
                
                try:
                    db.execute(insert_query, (
                        label_row['mint'],
                        label_row['timestamp'],
                        label_row['return_5m'],
                        label_row['return_15m'],
                        label_row['return_30m'],
                        label_row['return_1h'],
                        label_row['return_4h'],
                        label_row['max_return'],
                        label_row['max_return_time'],
                        label_row['max_drawdown'],
                        label_row['max_drawdown_time'],
                        label_row['is_profitable_5m'],
                        label_row['is_profitable_15m'],
                        label_row['is_profitable_30m'],
                        label_row['is_profitable_1h'],
                        label_row['is_pump'],
                        label_row['is_rug']
                    ))
                    
                    total_labels += 1
                    
                except Exception as e:
                    print(f"⚠️  Error saving label: {e}")
                    continue
        
        print(f"\n✅ Generated {total_labels} labels")
        return total_labels


# ============================================
# CLI FUNCTION
# ============================================

def main():
    """Generate labels from command line."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate training labels')
    parser.add_argument('--days', type=int, default=30, help='Days of data to process')
    parser.add_argument('--pump-threshold', type=float, default=0.20, help='Pump threshold')
    parser.add_argument('--rug-threshold', type=float, default=-0.50, help='Rug threshold')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🏷️  LABEL GENERATION")
    print("=" * 60)
    
    # Time range
    end_time = datetime.now()
    start_time = end_time - timedelta(days=args.days)
    
    print(f"\nConfiguration:")
    print(f"  Time range: {args.days} days")
    print(f"  Pump threshold: {args.pump_threshold*100:.0f}%")
    print(f"  Rug threshold: {args.rug_threshold*100:.0f}%")
    
    # Create generator
    generator = LabelGenerator(
        pump_threshold=args.pump_threshold,
        rug_drop_threshold=args.rug_threshold
    )
    
    # Generate labels
    num_labels = generator.generate_and_save_labels(
        start_time=start_time,
        end_time=end_time
    )
    
    print("\n" + "=" * 60)
    print("✅ LABEL GENERATION COMPLETE")
    print("=" * 60)
    print(f"\nGenerated {num_labels} labels")
    print("\nNext step:")
    print("  python cli.py train --days 30")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
