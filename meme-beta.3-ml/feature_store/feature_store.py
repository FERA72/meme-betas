# feature_store/feature_store.py
"""
Feature Store - Computes and caches features for trading strategies

Responsibilities:
- Compute OHLCV-based features (breakouts, price action)
- Compute technical indicators (RSI, MACD, Bollinger Bands, VWAP)
- Compute volume/microstructure features (buy/sell flow, volume spikes)
- Compute liquidity metrics (LP growth, FDV ratio)
- Compute whale activity features
- Cache computed features for fast access
- Provide rolling window feature computation

Features are computed from:
1. Raw candle data (from database or live feed)
2. Strategy feature definitions (from YAML spec)

NOTE: This requires these libraries:
- pandas: for data manipulation
- numpy: for numerical operations
- ta-lib (optional): for technical indicators

Install with: pip install pandas numpy ta-lib
(ta-lib requires separate C library install - see https://github.com/mrjbq7/ta-lib)
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

# Try to import TA-Lib (optional but recommended)
try:
    import talib
    HAS_TALIB = True
    logger.info("TA-Lib loaded successfully")
except ImportError:
    HAS_TALIB = False
    logger.warning("TA-Lib not installed. Using fallback implementations for indicators.")
    logger.warning("Install: pip install TA-Lib (requires separate C library)")


class FeatureStore:
    """
    Feature Store for computing and caching trading features.
    
    Usage:
        # Initialize with candle data
        fs = FeatureStore()
        fs.load_candles(candles_df)  # DataFrame with OHLCV data
        
        # Compute features
        features = fs.compute_all_features(strategy_spec)
        
        # Get features for specific timestamp
        current_features = fs.get_features_at_time(timestamp)
    """
    
    def __init__(self):
        self.df = None  # DataFrame holding candles + computed features
        self.feature_cache = {}  # Cache for expensive computations
        
    def load_candles(self, candles: pd.DataFrame):
        """
        Load candle data into feature store.
        
        Args:
            candles: DataFrame with columns:
                - timestamp (datetime)
                - open, high, low, close (float)
                - volume (float)
                - buy_volume, sell_volume (optional)
                - liquidity_usd, fdv, market_cap (optional)
                - whale_inflow, top5_holder_pct (optional)
                
        The DataFrame should be sorted by timestamp ascending.
        """
        if not isinstance(candles, pd.DataFrame):
            raise ValueError("candles must be a pandas DataFrame")
        
        # Validate required columns
        required = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        missing = [col for col in required if col not in candles.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")
        
        # Make a copy and sort
        self.df = candles.copy()
        self.df = self.df.sort_values('timestamp').reset_index(drop=True)
        
        # Add derived columns if not present
        if 'buy_volume' not in self.df.columns:
            self.df['buy_volume'] = self.df['volume'] * 0.5  # Assume 50/50 if not provided
        if 'sell_volume' not in self.df.columns:
            self.df['sell_volume'] = self.df['volume'] * 0.5
            
        logger.info(f"Loaded {len(self.df)} candles into feature store")
    
    def compute_all_features(self):
        """
        Compute all standard features.
        
        This computes:
        - Price action features
        - Technical indicators
        - Volume features
        - Liquidity features
        """
        if self.df is None or len(self.df) == 0:
            raise ValueError("No candle data loaded")
        
        logger.info("Computing all features...")
        
        # Compute features by category
        self._compute_price_action_features()
        self._compute_technical_indicators()
        self._compute_volume_features()
        self._compute_liquidity_features()
        
        logger.info(f"Computed {len(self.df.columns)} total features")
        
        return self.df
    
    # ========================================================================
    # PRICE ACTION FEATURES
    # ========================================================================
    
    def _compute_price_action_features(self):
        """Compute price action features"""
        logger.info("Computing price action features...")
        
        # Returns
        self.df['return_1'] = self.df['close'].pct_change(1)  # 1-candle return
        self.df['return_5'] = self.df['close'].pct_change(5)  # 5-candle return
        self.df['return_20'] = self.df['close'].pct_change(20)  # 20-candle return
        
        # Rolling high/low (for breakouts)
        self.df['high_5'] = self.df['high'].rolling(5).max()
        self.df['high_20'] = self.df['high'].rolling(20).max()
        self.df['low_5'] = self.df['low'].rolling(5).min()
        self.df['low_20'] = self.df['low'].rolling(20).min()
        
        # Breakout signals
        self.df['breakout_5m'] = (self.df['close'] > self.df['high_5'].shift(1)).astype(float)
        self.df['breakout_20m'] = (self.df['close'] > self.df['high_20'].shift(1)).astype(float)
        
        # Breakdown signals
        self.df['breakdown_5m'] = (self.df['close'] < self.df['low_5'].shift(1)).astype(float)
        self.df['breakdown_20m'] = (self.df['close'] < self.df['low_20'].shift(1)).astype(float)
        
        # Pullback from high (how far from recent high)
        self.df['pullback_from_high_20'] = (self.df['close'] - self.df['high_20']) / self.df['high_20']
        
    # ========================================================================
    # TECHNICAL INDICATORS
    # ========================================================================
    
    def _compute_technical_indicators(self):
        """Compute technical indicators"""
        logger.info("Computing technical indicators...")
        
        close = self.df['close'].values
        high = self.df['high'].values
        low = self.df['low'].values
        volume = self.df['volume'].values
        
        if HAS_TALIB:
            # Use TA-Lib for accurate implementations
            
            # RSI (multiple periods)
            self.df['rsi_14'] = talib.RSI(close, timeperiod=14)
            self.df['rsi_7'] = talib.RSI(close, timeperiod=7)
            
            # Bollinger Bands
            upper, middle, lower = talib.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2)
            self.df['bb_upper'] = upper
            self.df['bb_middle'] = middle
            self.df['bb_lower'] = lower
            self.df['bb_width'] = (upper - lower) / middle
            self.df['bb_position'] = (close - lower) / (upper - lower)  # 0-1 position in bands
            
            # MACD
            macd, signal, hist = talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)
            self.df['macd'] = macd
            self.df['macd_signal'] = signal
            self.df['macd_hist'] = hist
            
            # Moving Averages
            self.df['sma_10'] = talib.SMA(close, timeperiod=10)
            self.df['sma_20'] = talib.SMA(close, timeperiod=20)
            self.df['sma_50'] = talib.SMA(close, timeperiod=50)
            self.df['ema_10'] = talib.EMA(close, timeperiod=10)
            self.df['ema_20'] = talib.EMA(close, timeperiod=20)
            
            # ATR (volatility)
            self.df['atr_14'] = talib.ATR(high, low, close, timeperiod=14)
            
        else:
            # Fallback implementations without TA-Lib
            
            # RSI (simplified)
            self.df['rsi_14'] = self._compute_rsi(self.df['close'], 14)
            self.df['rsi_7'] = self._compute_rsi(self.df['close'], 7)
            
            # Bollinger Bands
            sma_20 = self.df['close'].rolling(20).mean()
            std_20 = self.df['close'].rolling(20).std()
            self.df['bb_upper'] = sma_20 + (2 * std_20)
            self.df['bb_middle'] = sma_20
            self.df['bb_lower'] = sma_20 - (2 * std_20)
            self.df['bb_width'] = (self.df['bb_upper'] - self.df['bb_lower']) / self.df['bb_middle']
            self.df['bb_position'] = (self.df['close'] - self.df['bb_lower']) / \
                                     (self.df['bb_upper'] - self.df['bb_lower'])
            
            # Simple Moving Averages
            self.df['sma_10'] = self.df['close'].rolling(10).mean()
            self.df['sma_20'] = self.df['close'].rolling(20).mean()
            self.df['sma_50'] = self.df['close'].rolling(50).mean()
            
            # Exponential Moving Averages
            self.df['ema_10'] = self.df['close'].ewm(span=10).mean()
            self.df['ema_20'] = self.df['close'].ewm(span=20).mean()
        
        # VWAP (Volume-Weighted Average Price)
        self.df['vwap_20'] = (self.df['close'] * self.df['volume']).rolling(20).sum() / \
                             self.df['volume'].rolling(20).sum()
        
        # Price vs VWAP
        self.df['price_below_vwap'] = (self.df['close'] < self.df['vwap_20']).astype(float)
    
    def _compute_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """
        Compute RSI (Relative Strength Index) manually.
        
        Args:
            prices: Price series
            period: RSI period (default 14)
            
        Returns:
            RSI series (0-100)
        """
        # Calculate price changes
        delta = prices.diff()
        
        # Separate gains and losses
        gains = delta.where(delta > 0, 0.0)
        losses = -delta.where(delta < 0, 0.0)
        
        # Calculate average gains and losses
        avg_gains = gains.rolling(window=period).mean()
        avg_losses = losses.rolling(window=period).mean()
        
        # Calculate RS and RSI
        rs = avg_gains / avg_losses
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    # ========================================================================
    # VOLUME FEATURES
    # ========================================================================
    
    def _compute_volume_features(self):
        """Compute volume and microstructure features"""
        logger.info("Computing volume features...")
        
        # Basic volume stats
        self.df['volume_avg_20'] = self.df['volume'].rolling(20).mean()
        self.df['volume_avg_50'] = self.df['volume'].rolling(50).mean()
        self.df['volume_std_20'] = self.df['volume'].rolling(20).std()
        
        # Volume spikes
        self.df['volume_spike'] = (self.df['volume'] > self.df['volume_avg_20'] * 1.5).astype(float)
        
        # Volume trend
        self.df['volume_trend'] = self.df['volume'].rolling(10).mean() / \
                                  self.df['volume'].rolling(20).mean()
        
        # Volume declining
        self.df['volume_declining'] = (
            self.df['volume'].rolling(5).mean() < self.df['volume'].rolling(10).mean().shift(5)
        ).astype(float)
        
        # Buy/Sell flow
        if 'buy_volume' in self.df.columns and 'sell_volume' in self.df.columns:
            # Buy/sell ratio
            self.df['buy_sell_ratio'] = self.df['buy_volume'] / self.df['sell_volume'].replace(0, 1)
            
            # Net flow
            self.df['net_flow'] = self.df['buy_volume'] - self.df['sell_volume']
            self.df['net_flow_5'] = self.df['net_flow'].rolling(5).sum()
            
            # Buy pressure
            self.df['buy_pressure'] = self.df['buy_volume'] / self.df['volume']
            
            # Buy flow spike (95th percentile)
            rolling_60 = self.df['buy_volume'].rolling(60)
            self.df['buy_flow_p95'] = rolling_60.quantile(0.95)
            self.df['buy_flow_spike'] = (self.df['buy_volume'].rolling(3).sum() > 
                                          self.df['buy_flow_p95']).astype(float)
            
            # Sell pressure easing
            self.df['sell_pressure_easing'] = (
                self.df['buy_sell_ratio'] > 
                self.df['buy_sell_ratio'].rolling(10).mean() * 1.2
            ).astype(float)
    
    # ========================================================================
    # LIQUIDITY FEATURES
    # ========================================================================
    
    def _compute_liquidity_features(self):
        """Compute liquidity metrics"""
        logger.info("Computing liquidity features...")
        
        if 'liquidity_usd' in self.df.columns:
            # LP growth
            self.df['lp_growth_5m'] = self.df['liquidity_usd'].pct_change(5)
            self.df['lp_growth_30m'] = self.df['liquidity_usd'].pct_change(30)
            self.df['lp_growth_1h'] = self.df['liquidity_usd'].pct_change(60)
            
            # LP stability
            self.df['lp_stable'] = (
                self.df['lp_growth_1h'].abs() < 0.05
            ).astype(float)  # Less than 5% change
            
            # LP growth stalled
            self.df['lp_growth_stalled'] = (
                self.df['lp_growth_30m'] < 0.02
            ).astype(float)  # Less than 2% growth
        
        if 'fdv' in self.df.columns and 'liquidity_usd' in self.df.columns:
            # FDV to Liquidity ratio
            self.df['fdv_liq_ratio'] = self.df['fdv'] / self.df['liquidity_usd'].replace(0, np.nan)
        
        # Whale activity
        if 'whale_inflow' in self.df.columns:
            self.df['whale_net_flow_5m'] = self.df['whale_inflow'].rolling(5).sum()
            self.df['whale_net_flow_10m'] = self.df['whale_inflow'].rolling(10).sum()
            
            # Whale accumulation
            if 'top5_holder_pct' in self.df.columns:
                self.df['whale_accumulation'] = (
                    (self.df['whale_net_flow_10m'] > 0) & 
                    (self.df['top5_holder_pct'] > 35)
                ).astype(float)
    
    # ========================================================================
    # FEATURE RETRIEVAL
    # ========================================================================
    
    def get_features_at_time(self, timestamp: datetime, lookback: int = 100) -> Dict[str, Any]:
        """
        Get all computed features at a specific timestamp.
        
        Args:
            timestamp: Target timestamp
            lookback: Number of historical candles to include for context
            
        Returns:
            Dict with:
            - 'current': Dict of current feature values
            - 'history': DataFrame of recent historical values
            - 'indicators': Dict of indicators
            - 'features': Dict of custom features
        """
        if self.df is None:
            raise ValueError("No data loaded")
        
        # Find index for this timestamp
        idx = self.df[self.df['timestamp'] == timestamp].index
        if len(idx) == 0:
            # If exact timestamp not found, use closest
            idx = (self.df['timestamp'] - timestamp).abs().idxmin()
        else:
            idx = idx[0]
        
        # Get current row
        current_row = self.df.loc[idx]
        
        # Get historical context
        start_idx = max(0, idx - lookback)
        history = self.df.iloc[start_idx:idx+1].copy()
        
        # Separate features by type
        indicators = {
            col: current_row[col]
            for col in self.df.columns
            if col.startswith(('rsi_', 'bb_', 'macd', 'sma_', 'ema_', 'atr_', 'vwap_'))
        }
        
        features = {
            col: current_row[col]
            for col in self.df.columns
            if col not in ['timestamp', 'open', 'high', 'low', 'close', 'volume'] + list(indicators.keys())
        }
        
        return {
            'current': current_row.to_dict(),
            'history': history,
            'indicators': indicators,
            'features': features
        }
    
    def get_feature_series(self, feature_name: str) -> pd.Series:
        """
        Get time series of a specific feature.
        
        Args:
            feature_name: Name of feature column
            
        Returns:
            pandas Series of feature values
        """
        if self.df is None or feature_name not in self.df.columns:
            raise ValueError(f"Feature '{feature_name}' not found")
        
        return self.df[feature_name]
    
    # ========================================================================
    # CUSTOM FEATURE COMPUTATION
    # ========================================================================
    
    def compute_custom_feature(self, name: str, formula: str) -> pd.Series:
        """
        Compute a custom feature from a formula string.
        
        Args:
            name: Feature name
            formula: Python expression using available columns
                     Example: "pct_change(liquidity.usd, 60)"
                     
        Returns:
            pandas Series with computed values
            
        This evaluates the formula with access to:
        - All DataFrame columns
        - Helper functions: pct_change, avg, max, min, sum, std, percentile
        """
        # Build namespace for eval
        namespace = {
            '__builtins__': {},  # Restrict builtins for safety
            # Helper functions
            'pct_change': lambda series, periods: series.pct_change(periods),
            'avg': lambda series, window: series.rolling(window).mean(),
            'max': lambda series, window: series.rolling(window).max() if isinstance(window, int) else series.max(),
            'min': lambda series, window: series.rolling(window).min() if isinstance(window, int) else series.min(),
            'sum': lambda series, window: series.rolling(window).sum() if isinstance(window, int) else series.sum(),
            'std': lambda series, window: series.rolling(window).std(),
            'percentile': lambda series, window, pct: series.rolling(window).quantile(pct/100),
            'abs': lambda x: np.abs(x),
            # DataFrame columns
            **{col: self.df[col] for col in self.df.columns}
        }
        
        try:
            # Evaluate formula
            result = eval(formula, namespace)
            
            # Store in DataFrame
            self.df[name] = result
            
            logger.info(f"Computed custom feature: {name}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error computing custom feature '{name}': {e}")
            raise


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def load_candles_from_db(mint: str, start_time: datetime, end_time: datetime) -> pd.DataFrame:
    """
    Load candles from database for a specific mint and time range.
    
    Args:
        mint: Mint address
        start_time: Start timestamp
        end_time: End timestamp
        
    Returns:
        DataFrame with candles
    """
    from db.schemas import get_candles  # Import here to avoid circular import
    
    candles = get_candles(mint, start_time, end_time)
    
    if not candles:
        raise ValueError(f"No candles found for {mint} between {start_time} and {end_time}")
    
    df = pd.DataFrame(candles)
    
    return df


if __name__ == '__main__':
    # Test feature store
    logging.basicConfig(level=logging.INFO)
    
    print("\n" + "="*60)
    print("Feature Store Test")
    print("="*60 + "\n")
    
    # Create sample candle data
    dates = pd.date_range('2025-01-01', periods=100, freq='1min')
    sample_data = pd.DataFrame({
        'timestamp': dates,
        'open': np.random.uniform(0.9, 1.1, 100),
        'high': np.random.uniform(1.0, 1.2, 100),
        'low': np.random.uniform(0.8, 1.0, 100),
        'close': np.random.uniform(0.9, 1.1, 100),
        'volume': np.random.uniform(1000, 5000, 100),
        'buy_volume': np.random.uniform(400, 2500, 100),
        'sell_volume': np.random.uniform(400, 2500, 100),
        'liquidity_usd': np.random.uniform(10000, 50000, 100),
        'fdv': np.random.uniform(100000, 500000, 100),
    })
    
    # Initialize feature store
    fs = FeatureStore()
    fs.load_candles(sample_data)
    
    # Compute features
    fs.compute_all_features()
    
    print(f"\n✓ Computed {len(fs.df.columns)} features")
    print(f"\nFeature columns:")
    for col in sorted(fs.df.columns):
        print(f"  - {col}")
    
    # Test get_features_at_time
    test_time = dates[50]
    features = fs.get_features_at_time(test_time)
    
    print(f"\n✓ Retrieved features at {test_time}")
    print(f"  Indicators: {len(features['indicators'])}")
    print(f"  Features: {len(features['features'])}")
    print(f"  History: {len(features['history'])} candles")
