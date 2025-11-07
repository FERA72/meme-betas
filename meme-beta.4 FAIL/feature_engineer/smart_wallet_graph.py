# feature_engineer/smart_wallet_graph.py
"""
SMART-WALLET GRAPH FEATURE

=== WHAT THIS DOES ===
Tracks wallets that historically make profitable trades.
Builds a graph of wallet relationships weighted by PnL.

When "smart money" wallets enter a token early, it's a strong signal!

=== HOW IT WORKS ===
1. Track wallet performance over time (30 days lookback)
2. Calculate PnL z-score for each wallet (how much better than average)
3. Build directed graph: Wallet A → Token B (edge weight = PnL z-score)
4. For new tokens, count edges from profitable wallets in first 10 minutes
5. Calculate features: edge count, mean weight, max weight

=== EXAMPLE ===
Wallet "ABC..." has history:
- Token 1: +200% (z-score: +2.5)
- Token 2: +150% (z-score: +1.8)
- Token 3: -50% (z-score: -0.5)
- Average z-score: +1.27 (profitable wallet!)

When this wallet enters a new token at minute 3:
- We add an edge with weight 1.27
- This increases the token's "smart money score"

If 5 profitable wallets enter early:
- Edge count = 5
- Mean weight = avg of all edge weights
- Max weight = highest edge weight
- → Strong signal! Smart money is piling in!

=== KEY INSIGHT ===
Not all buyers are equal. Some wallets consistently find winners early.
By tracking these "smart wallets", we can follow their moves!

=== LIMITATIONS ===
- Requires historical wallet tracking (needs database)
- Works best with 30+ days of data
- Can be gamed if wallets are identified
- Needs regular updates to stay current
"""

import yaml  # Config loading
from pathlib import Path  # File paths
from typing import Dict, List, Tuple, Set, Optional  # Type hints
from datetime import datetime, timedelta  # Time handling
from collections import defaultdict  # For graph structure
import math  # For z-score calculations


# === LOAD CONFIG ===
def load_config() -> dict:
    """Load config.yaml"""
    config_path = Path(__file__).parent.parent / "config.yaml"
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


# === WALLET PERFORMANCE TRACKER ===
class WalletPerformance:
    """
    Tracks performance of a single wallet
    
    Stores:
    - Wallet address
    - All trades (entry time, exit time, PnL %)
    - Aggregate stats (total trades, win rate, avg PnL, z-score)
    """
    
    def __init__(self, address: str):
        """
        Initialize wallet performance tracker
        
        Args:
            address: Wallet address
        """
        self.address = address
        self.trades: List[Dict] = []  # List of all trades
        
        # Aggregate stats
        self.total_trades = 0
        self.winning_trades = 0
        self.total_pnl = 0.0
        self.avg_pnl = 0.0
        self.pnl_zscore = 0.0  # How much better than average
    
    def add_trade(self, token_mint: str, entry_time: datetime, 
                  exit_time: datetime, pnl_pct: float):
        """
        Add a trade to history
        
        Args:
            token_mint: Token address
            entry_time: When entered
            exit_time: When exited
            pnl_pct: Profit/loss percentage
        """
        trade = {
            'token_mint': token_mint,
            'entry_time': entry_time,
            'exit_time': exit_time,
            'pnl_pct': pnl_pct,
            'hold_duration_hours': (exit_time - entry_time).total_seconds() / 3600
        }
        
        self.trades.append(trade)
        
        # Update stats
        self.total_trades += 1
        if pnl_pct > 0:
            self.winning_trades += 1
        self.total_pnl += pnl_pct
        
        # Recalculate average
        self.avg_pnl = self.total_pnl / self.total_trades
    
    def calculate_zscore(self, population_mean: float, population_std: float):
        """
        Calculate z-score (how many standard deviations from mean)
        
        Args:
            population_mean: Average PnL of all wallets
            population_std: Standard deviation of all wallets
        
        What it does:
            Z-score = (wallet_avg - population_mean) / population_std
            
            Examples:
            - Z-score = 0: Average wallet
            - Z-score = +1: 1 std dev above average (better)
            - Z-score = +2: 2 std devs above average (much better!)
            - Z-score = -1: Below average
        """
        if population_std > 0:
            self.pnl_zscore = (self.avg_pnl - population_mean) / population_std
        else:
            self.pnl_zscore = 0.0
    
    def is_smart_wallet(self, min_trades: int = 10, min_zscore: float = 0.5) -> bool:
        """
        Check if this is a "smart wallet"
        
        Args:
            min_trades: Minimum number of trades required
            min_zscore: Minimum z-score required
        
        Returns:
            True if wallet qualifies as "smart"
        
        What it does:
            A wallet is "smart" if:
            1. Has at least 10 trades (enough history)
            2. Z-score ≥ 0.5 (better than average)
        """
        return (self.total_trades >= min_trades and 
                self.pnl_zscore >= min_zscore)


# === SMART-WALLET GRAPH ===
class SmartWalletGraph:
    """
    Graph of wallet → token relationships
    
    === STRUCTURE ===
    - Nodes: Wallets and Tokens
    - Edges: Wallet → Token (weighted by PnL z-score)
    
    === FEATURES EXTRACTED ===
    For each new token:
    - smart_money_edge_count: How many smart wallets entered early
    - smart_money_mean_weight: Average z-score of smart wallets
    - smart_money_max_weight: Highest z-score of smart wallets
    - smart_money_entry_speed: How fast smart wallets entered
    """
    
    def __init__(self, lookback_days: int = 30):
        """
        Initialize smart-wallet graph
        
        Args:
            lookback_days: How many days of history to track
        """
        # Load config
        self.config = load_config()
        feature_config = self.config['features']
        
        # Parameters
        self.lookback_days = feature_config.get('smart_wallet_lookback_days', lookback_days)
        self.min_trades = feature_config.get('smart_wallet_min_trades', 10)
        self.min_zscore = feature_config.get('smart_wallet_min_pnl_zscore', 0.5)
        self.edge_window_sec = feature_config.get('smart_wallet_edge_window_sec', 600)  # 10 min
        
        # Data storage
        self.wallets: Dict[str, WalletPerformance] = {}  # Address → Performance
        self.smart_wallets: Set[str] = set()  # Set of smart wallet addresses
        
        # Graph edges: (wallet, token, entry_time, weight)
        self.edges: List[Tuple[str, str, datetime, float]] = []
    
    def load_historical_data(self, trades_data: List[Dict]):
        """
        Load historical trade data to build wallet performance profiles
        
        Args:
            trades_data: List of trade dictionaries with:
                - wallet_address
                - token_mint
                - entry_time
                - exit_time
                - pnl_pct
        
        What it does:
            1. Group trades by wallet
            2. Calculate performance for each wallet
            3. Calculate z-scores
            4. Identify smart wallets
        """
        # STEP 1: Group trades by wallet
        for trade in trades_data:
            wallet_addr = trade['wallet_address']
            
            # Create wallet tracker if new
            if wallet_addr not in self.wallets:
                self.wallets[wallet_addr] = WalletPerformance(wallet_addr)
            
            # Add trade to wallet history
            self.wallets[wallet_addr].add_trade(
                token_mint=trade['token_mint'],
                entry_time=trade['entry_time'],
                exit_time=trade['exit_time'],
                pnl_pct=trade['pnl_pct']
            )
        
        # STEP 2: Calculate population statistics
        all_avg_pnls = [w.avg_pnl for w in self.wallets.values() if w.total_trades > 0]
        
        if len(all_avg_pnls) > 0:
            population_mean = sum(all_avg_pnls) / len(all_avg_pnls)
            
            # Calculate standard deviation
            variance = sum((x - population_mean) ** 2 for x in all_avg_pnls) / len(all_avg_pnls)
            population_std = math.sqrt(variance)
        else:
            population_mean = 0
            population_std = 1
        
        # STEP 3: Calculate z-scores for all wallets
        for wallet in self.wallets.values():
            wallet.calculate_zscore(population_mean, population_std)
        
        # STEP 4: Identify smart wallets
        self.smart_wallets = {
            addr for addr, wallet in self.wallets.items()
            if wallet.is_smart_wallet(self.min_trades, self.min_zscore)
        }
        
        print(f"📊 Smart Wallet Graph initialized:")
        print(f"   Total wallets tracked: {len(self.wallets)}")
        print(f"   Smart wallets identified: {len(self.smart_wallets)}")
        if len(self.smart_wallets) > 0:
            avg_zscore = sum(self.wallets[addr].pnl_zscore for addr in self.smart_wallets) / len(self.smart_wallets)
            print(f"   Average smart wallet z-score: {avg_zscore:.2f}")
    
    def record_entry(self, wallet_address: str, token_mint: str, entry_time: datetime):
        """
        Record a wallet entering a token
        
        Args:
            wallet_address: Wallet that entered
            token_mint: Token they entered
            entry_time: When they entered
        
        What it does:
            If this is a smart wallet, add an edge to the graph
        """
        # Check if this is a smart wallet
        if wallet_address in self.smart_wallets:
            # Get wallet's z-score (edge weight)
            wallet = self.wallets[wallet_address]
            weight = wallet.pnl_zscore
            
            # Add edge to graph
            self.edges.append((wallet_address, token_mint, entry_time, weight))
    
    def extract_features(self, token_mint: str, token_created_time: datetime) -> Dict:
        """
        Extract smart-money features for a token
        
        Args:
            token_mint: Token address
            token_created_time: When token was created
        
        Returns:
            Dictionary with features:
            - smart_money_edge_count: How many smart wallets entered early
            - smart_money_mean_weight: Average z-score
            - smart_money_max_weight: Highest z-score
            - smart_money_entry_speed: How fast they entered (minutes)
        
        What it does:
            1. Find all edges to this token within first 10 minutes
            2. Count edges (smart wallets that entered)
            3. Calculate statistics on edge weights (z-scores)
        """
        # Define "early entry" window (first 10 minutes)
        window_end = token_created_time + timedelta(seconds=self.edge_window_sec)
        
        # Find edges to this token within window
        early_edges = [
            (wallet, weight) for wallet, token, entry_time, weight in self.edges
            if token == token_mint and entry_time <= window_end
        ]
        
        # Calculate features
        if len(early_edges) > 0:
            edge_count = len(early_edges)
            
            # Extract weights (z-scores)
            weights = [weight for _, weight in early_edges]
            
            mean_weight = sum(weights) / len(weights)
            max_weight = max(weights)
            
            # Calculate entry speed (how fast smart wallets entered)
            # This would need entry times, for now use edge count as proxy
            entry_speed_score = min(edge_count / 5.0, 1.0)  # Normalize to 0-1
        else:
            # No smart wallets entered early
            edge_count = 0
            mean_weight = 0.0
            max_weight = 0.0
            entry_speed_score = 0.0
        
        return {
            'smart_money_edge_count': edge_count,
            'smart_money_mean_weight': mean_weight,
            'smart_money_max_weight': max_weight,
            'smart_money_entry_speed': entry_speed_score,
            'smart_money_score': edge_count * mean_weight  # Combined score
        }
    
    def get_wallet_info(self, wallet_address: str) -> Optional[Dict]:
        """
        Get information about a wallet
        
        Args:
            wallet_address: Wallet address
        
        Returns:
            Dictionary with wallet info or None if not tracked
        """
        if wallet_address not in self.wallets:
            return None
        
        wallet = self.wallets[wallet_address]
        
        return {
            'address': wallet.address,
            'total_trades': wallet.total_trades,
            'winning_trades': wallet.winning_trades,
            'win_rate': wallet.winning_trades / wallet.total_trades if wallet.total_trades > 0 else 0,
            'avg_pnl': wallet.avg_pnl,
            'pnl_zscore': wallet.pnl_zscore,
            'is_smart': wallet_address in self.smart_wallets
        }


# === HELPER FUNCTION ===
def create_smart_wallet_graph(lookback_days: int = 30) -> SmartWalletGraph:
    """
    Create a smart-wallet graph instance
    
    Args:
        lookback_days: Days of history to track
    
    Returns:
        SmartWalletGraph instance
    
    Example:
        # Create graph
        graph = create_smart_wallet_graph(30)
        
        # Load historical data (from database)
        trades = [...]  # List of past trades
        graph.load_historical_data(trades)
        
        # For a new token, extract features
        features = graph.extract_features("TOKEN_MINT", token_created_time)
        
        print(f"Smart money score: {features['smart_money_score']}")
    """
    return SmartWalletGraph(lookback_days)


# === EXAMPLE USAGE (FOR REFERENCE) ===
"""
# Example: Using smart-wallet graph

# 1. Create graph
graph = create_smart_wallet_graph(30)

# 2. Load historical data (from database)
historical_trades = [
    {
        'wallet_address': 'ABC123...',
        'token_mint': 'TOKEN1...',
        'entry_time': datetime(2025, 1, 1, 10, 0),
        'exit_time': datetime(2025, 1, 1, 12, 0),
        'pnl_pct': 150.0  # +150% profit
    },
    {
        'wallet_address': 'ABC123...',
        'token_mint': 'TOKEN2...',
        'entry_time': datetime(2025, 1, 2, 10, 0),
        'exit_time': datetime(2025, 1, 2, 11, 0),
        'pnl_pct': 200.0  # +200% profit
    },
    # ... more trades
]

graph.load_historical_data(historical_trades)

# 3. When new token appears, track entries
graph.record_entry('ABC123...', 'NEW_TOKEN', datetime.now())

# 4. Extract features after 10 minutes
features = graph.extract_features('NEW_TOKEN', token_created_time)

print(f"Smart wallets that entered early: {features['smart_money_edge_count']}")
print(f"Average z-score: {features['smart_money_mean_weight']:.2f}")
print(f"Smart money score: {features['smart_money_score']:.2f}")

# High smart money score = Strong signal!
if features['smart_money_score'] > 5.0:
    print("🚨 STRONG SIGNAL: Multiple profitable wallets entered early!")
"""
