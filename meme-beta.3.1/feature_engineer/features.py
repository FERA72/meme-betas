"""
FEATURE ENGINEER - Feature Extraction Module

This module computes time-series features from raw market data.
These features are what the ML models will learn from.

FEATURE CATEGORIES:
1. Price features: returns, volatility, momentum
2. Volume features: trends, spikes, buy/sell pressure
3. Liquidity features: stability, growth rate
4. Holder features: growth, concentration
5. Time features: age, hour of day, regime
6. Technical indicators: RSI, MACD, Bollinger Bands

IMPORTANT: All features must be computed CAUSALLY!
Only use data from BEFORE the timestamp (no future data).
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import warnings
warnings.filterwarnings('ignore')  # Suppress pandas warnings


# ============================================
# PRICE FEATURES
# ============================================

def compute_returns(prices: pd.Series, periods: List[int] = [5, 15, 30]) -> Dict[str, float]:
    """
    Compute price returns over different time periods.
    
    Args:
        prices: Series of prices (oldest to newest)
        periods: List of lookback periods
        
    Returns:
        Dictionary of return features
        
    Example:
        If price was $1.00 and now is $1.20:
        return_5m = (1.20 - 1.00) / 1.00 = 0.20 = 20%
    """
    features = {}
    
    if len(prices) < 2:
        # Not enough data, return zeros
        for p in periods:
            features[f'return_{p}m'] = 0.0
        return features
    
    current_price = prices.iloc[-1]
    
    for period in periods:
        if len(prices) > period:
            # Get price from 'period' candles ago
            past_price = prices.iloc[-period-1]
            
            if past_price > 0:
                # Calculate percentage return
                ret = (current_price - past_price) / past_price
                features[f'return_{period}m'] = float(ret)
            else:
                features[f'return_{period}m'] = 0.0
        else:
            # Not enough history
            features[f'return_{period}m'] = 0.0
    
    return features


def compute_volatility(prices: pd.Series, period: int = 15) -> float:
    """
    Compute price volatility (standard deviation of returns).
    Higher volatility = more risky/unstable price
    
    Args:
        prices: Series of prices (oldest to newest)
        period: Lookback period
        
    Returns:
        Volatility as float
    """
    if len(prices) < 2:
        return 0.0
    
    # Take last 'period' prices
    recent_prices = prices.tail(period)
    
    if len(recent_prices) < 2:
        return 0.0
    
    # Calculate returns between consecutive prices
    returns = recent_prices.pct_change().dropna()
    
    if len(returns) == 0:
        return 0.0
    
    # Standard deviation of returns = volatility
    volatility = float(returns.std())
    
    return volatility


def compute_momentum(prices: pd.Series, period: int = 15) -> float:
    """
    Compute momentum score (trend strength).
    Positive = uptrend, Negative = downtrend
    
    Args:
        prices: Series of prices (oldest to newest)
        period: Lookback period
        
    Returns:
        Momentum score
    """
    if len(prices) < period:
        return 0.0
    
    recent_prices = prices.tail(period)
    
    # Linear regression slope = momentum
    # If price is trending up, slope is positive
    # If price is trending down, slope is negative
    x = np.arange(len(recent_prices))
    y = recent_prices.values
    
    # Fit line: y = mx + b, we want m (slope)
    if len(x) > 1:
        slope = np.polyfit(x, y, 1)[0]
        
        # Normalize by price (percentage per candle)
        if recent_prices.iloc[0] > 0:
            momentum = slope / recent_prices.iloc[0]
            return float(momentum)
    
    return 0.0


# ============================================
# TECHNICAL INDICATORS
# ============================================

def compute_rsi(prices: pd.Series, period: int = 14) -> float:
    """
    Compute RSI (Relative Strength Index).
    RSI > 70 = overbought (might drop)
    RSI < 30 = oversold (might rise)
    
    Args:
        prices: Series of prices
        period: RSI period (typically 14)
        
    Returns:
        RSI value (0-100)
    """
    if len(prices) < period + 1:
        return 50.0  # Neutral if not enough data
    
    # Calculate price changes
    delta = prices.diff()
    
    # Separate gains and losses
    gains = delta.where(delta > 0, 0.0)
    losses = -delta.where(delta < 0, 0.0)
    
    # Calculate average gains and losses
    avg_gain = gains.rolling(window=period).mean()
    avg_loss = losses.rolling(window=period).mean()
    
    # Calculate RS (Relative Strength)
    rs = avg_gain / avg_loss.replace(0, 1)  # Avoid division by zero
    
    # Calculate RSI
    rsi = 100 - (100 / (1 + rs))
    
    # Return the last RSI value
    return float(rsi.iloc[-1]) if not np.isnan(rsi.iloc[-1]) else 50.0


def compute_macd(prices: pd.Series) -> Dict[str, float]:
    """
    Compute MACD (Moving Average Convergence Divergence).
    MACD > 0 = bullish signal
    MACD < 0 = bearish signal
    
    Args:
        prices: Series of prices
        
    Returns:
        Dictionary with MACD value and signal
    """
    if len(prices) < 26:
        return {'macd': 0.0, 'macd_signal': 0.0, 'macd_histogram': 0.0}
    
    # Calculate EMAs (Exponential Moving Averages)
    ema_12 = prices.ewm(span=12, adjust=False).mean()
    ema_26 = prices.ewm(span=26, adjust=False).mean()
    
    # MACD line = 12-period EMA - 26-period EMA
    macd_line = ema_12 - ema_26
    
    # Signal line = 9-period EMA of MACD
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    
    # Histogram = MACD - Signal
    histogram = macd_line - signal_line
    
    return {
        'macd': float(macd_line.iloc[-1]) if not np.isnan(macd_line.iloc[-1]) else 0.0,
        'macd_signal': float(signal_line.iloc[-1]) if not np.isnan(signal_line.iloc[-1]) else 0.0,
        'macd_histogram': float(histogram.iloc[-1]) if not np.isnan(histogram.iloc[-1]) else 0.0
    }


def compute_bollinger_bands(prices: pd.Series, period: int = 20, num_std: float = 2.0) -> Dict[str, float]:
    """
    Compute Bollinger Bands.
    Price near upper band = overbought
    Price near lower band = oversold
    
    Args:
        prices: Series of prices
        period: Moving average period
        num_std: Number of standard deviations
        
    Returns:
        Dictionary with band positions
    """
    if len(prices) < period:
        return {'bb_upper': 0.0, 'bb_middle': 0.0, 'bb_lower': 0.0, 'bb_position': 0.5}
    
    # Middle band = SMA (Simple Moving Average)
    middle_band = prices.rolling(window=period).mean()
    
    # Standard deviation
    std = prices.rolling(window=period).std()
    
    # Upper and lower bands
    upper_band = middle_band + (std * num_std)
    lower_band = middle_band - (std * num_std)
    
    current_price = prices.iloc[-1]
    
    # Calculate position (0 = at lower band, 1 = at upper band, 0.5 = at middle)
    if not np.isnan(upper_band.iloc[-1]) and not np.isnan(lower_band.iloc[-1]):
        band_width = upper_band.iloc[-1] - lower_band.iloc[-1]
        if band_width > 0:
            position = (current_price - lower_band.iloc[-1]) / band_width
        else:
            position = 0.5
    else:
        position = 0.5
    
    return {
        'bb_upper': float(upper_band.iloc[-1]) if not np.isnan(upper_band.iloc[-1]) else 0.0,
        'bb_middle': float(middle_band.iloc[-1]) if not np.isnan(middle_band.iloc[-1]) else 0.0,
        'bb_lower': float(lower_band.iloc[-1]) if not np.isnan(lower_band.iloc[-1]) else 0.0,
        'bb_position': float(position)
    }


# ============================================
# VOLUME FEATURES
# ============================================

def compute_volume_features(volumes: pd.Series) -> Dict[str, float]:
    """
    Compute volume-related features.
    
    Args:
        volumes: Series of volume values
        
    Returns:
        Dictionary of volume features
    """
    features = {}
    
    if len(volumes) < 2:
        return {
            'volume_trend': 0.0,
            'volume_spike': 0.0,
            'volume_consistency': 0.0
        }
    
    # Volume trend (is volume increasing or decreasing?)
    recent_volumes = volumes.tail(10)
    if len(recent_volumes) > 1:
        x = np.arange(len(recent_volumes))
        y = recent_volumes.values
        slope = np.polyfit(x, y, 1)[0]
        
        # Normalize by average volume
        avg_vol = recent_volumes.mean()
        features['volume_trend'] = float(slope / avg_vol) if avg_vol > 0 else 0.0
    else:
        features['volume_trend'] = 0.0
    
    # Volume spike (is current volume unusually high?)
    if len(volumes) >= 15:
        current_vol = volumes.iloc[-1]
        avg_vol = volumes.tail(15).mean()
        
        if avg_vol > 0:
            features['volume_spike'] = float(current_vol / avg_vol)
        else:
            features['volume_spike'] = 1.0
    else:
        features['volume_spike'] = 1.0
    
    # Volume consistency (how stable is volume?)
    if len(volumes) >= 10:
        recent_vols = volumes.tail(10)
        std = recent_vols.std()
        mean = recent_vols.mean()
        
        # Coefficient of variation (lower = more consistent)
        if mean > 0:
            features['volume_consistency'] = 1.0 - min(float(std / mean), 1.0)
        else:
            features['volume_consistency'] = 0.0
    else:
        features['volume_consistency'] = 0.0
    
    return features


# ============================================
# LIQUIDITY FEATURES
# ============================================

def compute_liquidity_features(liquidity_series: pd.Series) -> Dict[str, float]:
    """
    Compute liquidity stability and growth features.
    
    Args:
        liquidity_series: Series of liquidity values over time
        
    Returns:
        Dictionary of liquidity features
    """
    features = {}
    
    if len(liquidity_series) < 2:
        return {
            'liq_stability': 1.0,
            'liq_growth_rate': 0.0,
            'liq_trend': 0.0
        }
    
    # Liquidity stability (coefficient of variation)
    std = liquidity_series.std()
    mean = liquidity_series.mean()
    
    if mean > 0:
        cv = std / mean
        # Stability score: 1 = very stable, 0 = very unstable
        features['liq_stability'] = float(1.0 / (1.0 + cv))
    else:
        features['liq_stability'] = 0.0
    
    # Liquidity growth rate
    if len(liquidity_series) >= 2:
        first_liq = liquidity_series.iloc[0]
        last_liq = liquidity_series.iloc[-1]
        
        if first_liq > 0:
            growth = (last_liq - first_liq) / first_liq
            features['liq_growth_rate'] = float(growth)
        else:
            features['liq_growth_rate'] = 0.0
    else:
        features['liq_growth_rate'] = 0.0
    
    # Liquidity trend (is LP increasing or decreasing?)
    if len(liquidity_series) > 1:
        x = np.arange(len(liquidity_series))
        y = liquidity_series.values
        slope = np.polyfit(x, y, 1)[0]
        
        # Normalize
        avg_liq = liquidity_series.mean()
        features['liq_trend'] = float(slope / avg_liq) if avg_liq > 0 else 0.0
    else:
        features['liq_trend'] = 0.0
    
    return features


# ============================================
# MAIN FEATURE EXTRACTION FUNCTION
# ============================================

def extract_features(
    coin_data: pd.DataFrame,
    timestamp: datetime = None
) -> Dict[str, Any]:
    """
    Extract all features for a coin at a specific time.
    
    This is the MAIN function that combines all feature categories.
    
    CRITICAL: This function only uses data BEFORE the timestamp!
    
    Args:
        coin_data: DataFrame with historical data (columns: timestamp, price, volume, liquidity, etc.)
                   MUST be sorted by timestamp (oldest first)
        timestamp: Current time (if None, uses last timestamp in data)
        
    Returns:
        Dictionary with all computed features
    """
    if coin_data.empty:
        return {}
    
    # If no timestamp provided, use the last timestamp
    if timestamp is None:
        timestamp = coin_data['timestamp'].iloc[-1]
    
    # IMPORTANT: Only use data BEFORE this timestamp
    historical_data = coin_data[coin_data['timestamp'] < timestamp].copy()
    
    if historical_data.empty:
        return {}
    
    # Initialize features dictionary
    features = {}
    
    # Add timestamp
    features['timestamp'] = timestamp
    
    # Get basic info
    if 'mint' in coin_data.columns:
        features['mint'] = coin_data['mint'].iloc[0]
    
    # 1. PRICE FEATURES
    if 'price' in historical_data.columns:
        prices = historical_data['price']
        
        # Returns
        returns = compute_returns(prices, periods=[5, 15, 30])
        features.update(returns)
        
        # Volatility
        features['volatility_5m'] = compute_volatility(prices, period=5)
        features['volatility_15m'] = compute_volatility(prices, period=15)
        
        # Momentum
        features['momentum_15m'] = compute_momentum(prices, period=15)
        
        # Technical indicators
        features['rsi_14'] = compute_rsi(prices, period=14)
        
        macd_features = compute_macd(prices)
        features.update(macd_features)
        
        bb_features = compute_bollinger_bands(prices, period=20)
        features.update(bb_features)
    
    # 2. VOLUME FEATURES
    if 'volume' in historical_data.columns:
        volumes = historical_data['volume']
        volume_features = compute_volume_features(volumes)
        features.update(volume_features)
        
        # Volume pulse (volume / liquidity)
        if 'liquidity' in historical_data.columns:
            current_volume = volumes.iloc[-1] if len(volumes) > 0 else 0
            current_liquidity = historical_data['liquidity'].iloc[-1] if len(historical_data) > 0 else 1
            
            features['vol_pulse'] = float(current_volume / current_liquidity) if current_liquidity > 0 else 0.0
    
    # 3. LIQUIDITY FEATURES
    if 'liquidity' in historical_data.columns:
        liquidity = historical_data['liquidity']
        liq_features = compute_liquidity_features(liquidity)
        features.update(liq_features)
        
        # Current liquidity
        features['liquidity_current'] = float(liquidity.iloc[-1])
    
    # 4. BUY/SELL PRESSURE
    if 'num_buys' in historical_data.columns and 'num_sells' in historical_data.columns:
        total_buys = historical_data['num_buys'].sum()
        total_sells = historical_data['num_sells'].sum()
        
        if total_sells > 0:
            features['buy_sell_ratio'] = float(total_buys / total_sells)
        else:
            features['buy_sell_ratio'] = float(total_buys) if total_buys > 0 else 1.0
    
    # 5. HOLDER FEATURES (if available)
    if 'holders' in historical_data.columns:
        holders = historical_data['holders']
        
        # Holder growth
        if len(holders) >= 2:
            first_holders = holders.iloc[0]
            last_holders = holders.iloc[-1]
            
            if first_holders > 0:
                features['holder_growth'] = float((last_holders - first_holders) / first_holders)
            else:
                features['holder_growth'] = 0.0
        
        # Current holders
        features['holders_current'] = int(holders.iloc[-1])
    
    if 'top5_holder_pct' in historical_data.columns:
        features['top5_concentration'] = float(historical_data['top5_holder_pct'].iloc[-1])
    
    # 6. TIME FEATURES
    if 'age_minutes' in historical_data.columns:
        features['age_minutes'] = float(historical_data['age_minutes'].iloc[-1])
        
        # Regime
        age = historical_data['age_minutes'].iloc[-1]
        if age <= 12:
            features['regime'] = 'FRESH'
        elif age <= 30:
            features['regime'] = 'YOUNG'
        else:
            features['regime'] = 'OLD'
    
    # Hour of day (some coins pump more at certain times)
    features['hour'] = timestamp.hour
    features['day_of_week'] = timestamp.weekday()
    features['is_weekend'] = 1 if timestamp.weekday() >= 5 else 0
    
    # 7. POOL FEATURES (if available)
    if 'pool_count' in historical_data.columns:
        features['pool_count'] = int(historical_data['pool_count'].iloc[-1])
    
    # 8. FDV/LIQ RATIO (if available)
    if 'fdv' in historical_data.columns and 'liquidity' in historical_data.columns:
        fdv = historical_data['fdv'].iloc[-1]
        liq = historical_data['liquidity'].iloc[-1]
        
        if liq > 0:
            features['fdv_liq_ratio'] = float(fdv / liq)
        else:
            features['fdv_liq_ratio'] = 0.0
    
    return features


# ============================================
# BATCH FEATURE EXTRACTION
# ============================================

def extract_features_batch(
    coin_data: pd.DataFrame,
    interval_minutes: int = 5
) -> List[Dict[str, Any]]:
    """
    Extract features at regular intervals for the entire dataset.
    
    This is useful for training - we extract features at multiple points in time.
    
    Args:
        coin_data: DataFrame with historical data
        interval_minutes: Extract features every N minutes
        
    Returns:
        List of feature dictionaries (one per timestamp)
    """
    if coin_data.empty:
        return []
    
    # Make sure data is sorted by time
    coin_data = coin_data.sort_values('timestamp').reset_index(drop=True)
    
    # Get time range
    start_time = coin_data['timestamp'].min()
    end_time = coin_data['timestamp'].max()
    
    # Generate timestamps at regular intervals
    timestamps = []
    current = start_time + timedelta(minutes=interval_minutes)
    
    while current <= end_time:
        timestamps.append(current)
        current += timedelta(minutes=interval_minutes)
    
    # Extract features at each timestamp
    all_features = []
    
    for ts in timestamps:
        features = extract_features(coin_data, timestamp=ts)
        
        if features:
            all_features.append(features)
    
    return all_features


# ============================================
# EXAMPLE USAGE
# ============================================

if __name__ == "__main__":
    """
    Test feature extraction.
    
    To run: python feature_engineer/features.py
    """
    
    # Create sample data
    print("Creating sample coin data...")
    
    dates = pd.date_range(start='2025-01-10 00:00', periods=100, freq='1min')
    
    # Simulate price that goes up
    prices = 1.0 + np.cumsum(np.random.randn(100) * 0.01)
    prices = np.abs(prices)  # Make sure positive
    
    # Sample data
    sample_data = pd.DataFrame({
        'timestamp': dates,
        'price': prices,
        'volume': np.random.rand(100) * 10000 + 5000,
        'liquidity': 50000 + np.random.rand(100) * 10000,
        'num_buys': np.random.randint(10, 50, 100),
        'num_sells': np.random.randint(10, 50, 100),
        'holders': 100 + np.arange(100),  # Growing holders
        'age_minutes': np.arange(100),
        'pool_count': 1
    })
    
    print("\n✅ Sample data created")
    print(f"   Time range: {sample_data['timestamp'].min()} to {sample_data['timestamp'].max()}")
    print(f"   Price range: ${sample_data['price'].min():.4f} to ${sample_data['price'].max():.4f}")
    
    # Extract features at the last timestamp
    print("\nExtracting features...")
    features = extract_features(sample_data)
    
    print("\n✅ Features extracted!")
    print(f"\nTotal features: {len(features)}")
    print("\nSample features:")
    for key, value in list(features.items())[:10]:
        if isinstance(value, float):
            print(f"  {key}: {value:.4f}")
        else:
            print(f"  {key}: {value}")
    
    # Test batch extraction
    print("\n\nTesting batch extraction...")
    batch_features = extract_features_batch(sample_data, interval_minutes=10)
    
    print(f"✅ Extracted features at {len(batch_features)} timestamps")
    print(f"   Every 10 minutes from start to end")
