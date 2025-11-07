# backtester/backtester.py
"""
Backtester - Test strategies on historical data

Responsibilities:
- Load historical candle data for a mint
- Simulate strategy execution on historical data
- Track all trades, PnL, and metrics
- Generate evaluation reports
- Support parameter sweeps
- Check for data leakage
- Compare against baseline strategies

Output:
- Trade log (all entries/exits with reasons)
- Performance metrics (Sharpe, win rate, max DD, etc.)
- Equity curve
- Trade distribution analysis
- Evaluation report (JSON + Markdown)
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import json
import logging

# Import our modules
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strategy_compiler.compiler import Policy, MarketContext
from feature_store.feature_store import FeatureStore
from risk.risk_manager import RiskManager, Position, RiskLimits

logger = logging.getLogger(__name__)


@dataclass
class BacktestConfig:
    """Configuration for backtest"""
    strategy_id: str
    mint: str
    start_time: datetime
    end_time: datetime
    initial_bankroll: float
    # Execution simulation
    assume_fills: bool = True  # Assume all orders fill (True for speed)
    slippage_model: str = 'fixed'  # 'fixed', 'adaptive'
    fixed_slippage_pct: float = 0.1  # 0.1% slippage
    # Costs
    trading_fee_pct: float = 0.25  # 0.25% fee per trade
    # Logging
    verbose: bool = True


@dataclass
class BacktestResult:
    """Results from a backtest run"""
    # Configuration
    config: BacktestConfig
    
    # Performance metrics
    total_pnl: float
    total_pnl_pct: float
    num_trades: int
    num_wins: int
    num_losses: int
    win_rate: float
    avg_win: float
    avg_loss: float
    largest_win: float
    largest_loss: float
    profit_factor: float  # gross_profit / gross_loss
    
    # Risk metrics
    max_drawdown_pct: float
    max_drawdown_duration_hours: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float  # return / max_dd
    
    # Exposure
    avg_exposure_pct: float
    max_concurrent_positions: int
    total_time_in_market_pct: float
    
    # Trade list
    trades: List[Dict]
    
    # Equity curve
    equity_curve: pd.DataFrame
    
    # Evaluation
    passed_thresholds: bool
    fail_reasons: List[str]


class Backtester:
    """
    Backtests trading strategies on historical data.
    
    Usage:
        # Initialize
        bt = Backtester(policy, config)
        
        # Load data
        bt.load_candles(candles_df)
        
        # Run backtest
        result = bt.run()
        
        # Generate report
        bt.generate_report(result, "report.md")
    """
    
    def __init__(self, policy: Policy, config: BacktestConfig):
        """
        Initialize backtester.
        
        Args:
            policy: Compiled strategy policy
            config: Backtest configuration
        """
        self.policy = policy
        self.config = config
        
        # Components
        self.feature_store = FeatureStore()
        self.risk_mgr = RiskManager(
            bankroll=config.initial_bankroll,
            start_date=config.start_time
        )
        
        # State
        self.candles_df = None
        self.current_idx = 0
        self.trades = []
        self.equity_curve = []
        
        # Open positions
        self.open_positions = {}  # position_id -> position info
        
        logger.info(f"Backtester initialized: {config.strategy_id} on {config.mint}")
    
    def load_candles(self, candles: pd.DataFrame):
        """
        Load candle data for backtesting.
        
        Args:
            candles: DataFrame with OHLCV + microstructure data
        """
        self.feature_store.load_candles(candles)
        self.feature_store.compute_all_features()
        self.candles_df = self.feature_store.df
        
        logger.info(f"Loaded {len(self.candles_df)} candles for backtest")
    
    def run(self) -> BacktestResult:
        """
        Run the backtest.
        
        Returns:
            BacktestResult with all metrics and trades
        """
        if self.candles_df is None:
            raise ValueError("No candles loaded. Call load_candles() first.")
        
        logger.info("="*60)
        logger.info(f"BACKTEST: {self.config.strategy_id}")
        logger.info(f"Mint: {self.config.mint}")
        logger.info(f"Period: {self.config.start_time} to {self.config.end_time}")
        logger.info(f"Initial bankroll: ${self.config.initial_bankroll:,.2f}")
        logger.info("="*60)
        
        # Main simulation loop
        for idx, row in self.candles_df.iterrows():
            self.current_idx = idx
            timestamp = row['timestamp']
            
            # Build market context
            ctx = self._build_context(idx)
            
            # Check exits first (if in position)
            self._check_exits(ctx, timestamp)
            
            # Check entries (if not at position limit)
            if len(self.open_positions) < self.policy.risk['max_concurrent_positions']:
                self._check_entries(ctx, timestamp)
            
            # Record equity
            equity = self.risk_mgr.current_bankroll
            self.equity_curve.append({
                'timestamp': timestamp,
                'equity': equity,
                'num_positions': len(self.open_positions)
            })
        
        # Close any remaining positions at end
        self._close_all_positions()
        
        # Compute metrics
        result = self._compute_results()
        
        logger.info("="*60)
        logger.info("BACKTEST COMPLETE")
        logger.info(f"Final bankroll: ${self.risk_mgr.current_bankroll:,.2f}")
        logger.info(f"Total PnL: ${result.total_pnl:,.2f} ({result.total_pnl_pct:.2f}%)")
        logger.info(f"Trades: {result.num_trades} (Win rate: {result.win_rate:.1%})")
        logger.info(f"Sharpe: {result.sharpe_ratio:.2f} | Max DD: {result.max_drawdown_pct:.1f}%")
        logger.info("="*60)
        
        return result
    
    def _build_context(self, idx: int) -> MarketContext:
        """Build MarketContext for a candle"""
        row = self.candles_df.iloc[idx]
        features = self.feature_store.get_features_at_time(row['timestamp'])
        
        # Check if we're in a position for this mint
        in_position = len(self.open_positions) > 0
        entry_price = None
        position_size_usd = None
        unrealized_pnl_pct = None
        hold_time_minutes = None
        
        if in_position:
            # Get first position (simplification - assumes one position per mint)
            pos_id = list(self.open_positions.keys())[0]
            pos_info = self.open_positions[pos_id]
            entry_price = pos_info['entry_price']
            position_size_usd = pos_info['size_usd']
            unrealized_pnl_pct = ((row['close'] - entry_price) / entry_price) * 100
            hold_time_minutes = (row['timestamp'] - pos_info['entry_time']).total_seconds() / 60
        
        ctx = MarketContext(
            price_close=row['close'],
            price_open=row['open'],
            price_high=row['high'],
            price_low=row['low'],
            volume_total=row['volume'],
            volume_buy=row.get('buy_volume', row['volume'] * 0.5),
            volume_sell=row.get('sell_volume', row['volume'] * 0.5),
            liquidity_usd=row.get('liquidity_usd', 10000),  # Default if missing
            liquidity_fdv=row.get('fdv', 100000),
            liquidity_age_min=row.get('liquidity_age_min', 60),
            indicators=features['indicators'],
            features=features['features'],
            in_position=in_position,
            entry_price=entry_price,
            position_size_usd=position_size_usd,
            unrealized_pnl_pct=unrealized_pnl_pct,
            hold_time_minutes=hold_time_minutes,
            rug_signals_detected=False,  # TODO: Implement rug detection
            circuit_breaker_active=self.risk_mgr.circuit_breaker_active,
            mint=self.config.mint,
            timestamp=row['timestamp']
        )
        
        return ctx
    
    def _check_entries(self, ctx: MarketContext, timestamp: datetime):
        """Check if we should enter a position"""
        # Ask policy if we should enter
        should_enter, confidence, reason = self.policy.should_enter(ctx)
        
        if not should_enter:
            return
        
        # Calculate position size
        size_usd = self.policy.size(ctx, confidence, self.risk_mgr.current_bankroll)
        
        # Get risk limits
        risk_caps = self.policy.risk_caps(ctx)
        risk_limits = RiskLimits(
            max_position_size=risk_caps.max_position_size,
            max_concurrent_positions=self.policy.risk['max_concurrent_positions'],
            max_daily_loss=self.policy.risk['max_daily_loss'],
            max_drawdown=self.policy.risk['max_drawdown'],
            max_position_exposure=self.policy.risk['max_position_exposure'],
            min_reward_risk_ratio=self.policy.risk.get('min_reward_risk_ratio', 2.0),
            max_slippage_pct=self.policy.risk.get('max_slippage_pct', 2.0),
            min_liquidity_usd=self.policy.risk.get('min_liquidity_usd', 5000),
            max_impact_pct=self.policy.risk.get('max_impact_pct', 3.0)
        )
        
        # Check with risk manager
        decision = self.risk_mgr.check_entry(
            mint=self.config.mint,
            size=size_usd,
            risk_limits=risk_limits,
            current_price=ctx.price_close,
            liquidity=ctx.liquidity_usd,
            strategy_id=self.config.strategy_id,
            current_time=timestamp
        )
        
        if not decision.allowed:
            if self.config.verbose:
                logger.debug(f"Entry rejected: {decision.reason}")
            return
        
        # Adjust size if needed
        if decision.adjusted_size:
            size_usd = decision.adjusted_size
        
        # Execute entry (simulate)
        entry_price = self._execute_entry(ctx.price_close, size_usd)
        
        # Create position
        position = Position(
            mint=self.config.mint,
            entry_time=timestamp,
            entry_price=entry_price,
            size_usd=size_usd,
            strategy_id=self.config.strategy_id,
            stop_loss_pct=risk_caps.stop_loss_pct,
            take_profit_pct=risk_caps.take_profit_pct
        )
        
        position_id = self.risk_mgr.open_position(position)
        
        # Track position
        self.open_positions[position_id] = {
            'position': position,
            'entry_price': entry_price,
            'size_usd': size_usd,
            'entry_time': timestamp,
            'confidence': confidence,
            'reason': reason
        }
        
        if self.config.verbose:
            logger.info(f"ENTRY @ {timestamp}: ${entry_price:.6f} | Size: ${size_usd:.2f} | Reason: {reason}")
    
    def _check_exits(self, ctx: MarketContext, timestamp: datetime):
        """Check if we should exit any positions"""
        if not self.open_positions:
            return
        
        for position_id in list(self.open_positions.keys()):
            pos_info = self.open_positions[position_id]
            
            # Ask policy if we should exit
            should_exit, reason = self.policy.should_exit(ctx)
            
            if not should_exit:
                continue
            
            # Execute exit
            exit_price = self._execute_exit(ctx.price_close, pos_info['size_usd'])
            
            # Calculate PnL
            pnl_usd = (exit_price - pos_info['entry_price']) / pos_info['entry_price'] * pos_info['size_usd']
            pnl_pct = ((exit_price - pos_info['entry_price']) / pos_info['entry_price']) * 100
            
            # Close with risk manager
            self.risk_mgr.close_position(
                position_id=position_id,
                exit_price=exit_price,
                pnl_usd=pnl_usd,
                current_time=timestamp
            )
            
            # Record trade
            trade = {
                'position_id': position_id,
                'mint': self.config.mint,
                'entry_time': pos_info['entry_time'],
                'exit_time': timestamp,
                'entry_price': pos_info['entry_price'],
                'exit_price': exit_price,
                'size_usd': pos_info['size_usd'],
                'pnl_usd': pnl_usd,
                'pnl_pct': pnl_pct,
                'hold_time_minutes': (timestamp - pos_info['entry_time']).total_seconds() / 60,
                'entry_reason': pos_info['reason'],
                'exit_reason': reason,
                'confidence': pos_info['confidence']
            }
            
            self.trades.append(trade)
            
            # Remove from open positions
            del self.open_positions[position_id]
            
            if self.config.verbose:
                logger.info(f"EXIT  @ {timestamp}: ${exit_price:.6f} | PnL: ${pnl_usd:.2f} ({pnl_pct:.2f}%) | Reason: {reason}")
    
    def _execute_entry(self, market_price: float, size_usd: float) -> float:
        """
        Simulate trade execution for entry.
        
        Applies slippage.
        
        Returns:
            Actual fill price
        """
        slippage_pct = self._calculate_slippage(size_usd)
        fill_price = market_price * (1 + slippage_pct / 100)  # Worse for buyer
        return fill_price
    
    def _execute_exit(self, market_price: float, size_usd: float) -> float:
        """
        Simulate trade execution for exit.
        
        Applies slippage.
        
        Returns:
            Actual fill price
        """
        slippage_pct = self._calculate_slippage(size_usd)
        fill_price = market_price * (1 - slippage_pct / 100)  # Worse for seller
        return fill_price
    
    def _calculate_slippage(self, size_usd: float) -> float:
        """Calculate slippage % based on size"""
        if self.config.slippage_model == 'fixed':
            return self.config.fixed_slippage_pct
        elif self.config.slippage_model == 'adaptive':
            # Simple model: slippage increases with size
            # TODO: Use actual liquidity
            base = 0.1
            size_factor = size_usd / 1000  # +0.1% per $1k
            return base + size_factor * 0.1
        else:
            return 0.1
    
    def _close_all_positions(self):
        """Close all open positions at end of backtest"""
        if not self.open_positions:
            return
        
        logger.info(f"Closing {len(self.open_positions)} remaining positions at end...")
        
        # Get last candle
        last_row = self.candles_df.iloc[-1]
        last_price = last_row['close']
        last_time = last_row['timestamp']
        
        for position_id in list(self.open_positions.keys()):
            pos_info = self.open_positions[position_id]
            
            exit_price = self._execute_exit(last_price, pos_info['size_usd'])
            pnl_usd = (exit_price - pos_info['entry_price']) / pos_info['entry_price'] * pos_info['size_usd']
            
            self.risk_mgr.close_position(
                position_id=position_id,
                exit_price=exit_price,
                pnl_usd=pnl_usd,
                current_time=last_time
            )
            
            trade = {
                'position_id': position_id,
                'mint': self.config.mint,
                'entry_time': pos_info['entry_time'],
                'exit_time': last_time,
                'entry_price': pos_info['entry_price'],
                'exit_price': exit_price,
                'size_usd': pos_info['size_usd'],
                'pnl_usd': pnl_usd,
                'pnl_pct': ((exit_price - pos_info['entry_price']) / pos_info['entry_price']) * 100,
                'hold_time_minutes': (last_time - pos_info['entry_time']).total_seconds() / 60,
                'entry_reason': pos_info['reason'],
                'exit_reason': 'Backtest end',
                'confidence': pos_info['confidence']
            }
            
            self.trades.append(trade)
            del self.open_positions[position_id]
    
    def _compute_results(self) -> BacktestResult:
        """Compute all performance metrics"""
        trades_df = pd.DataFrame(self.trades)
        equity_df = pd.DataFrame(self.equity_curve)
        
        # Basic stats
        total_pnl = self.risk_mgr.current_bankroll - self.config.initial_bankroll
        total_pnl_pct = (total_pnl / self.config.initial_bankroll) * 100
        
        if len(trades_df) == 0:
            # No trades executed
            return BacktestResult(
                config=self.config,
                total_pnl=total_pnl,
                total_pnl_pct=total_pnl_pct,
                num_trades=0,
                num_wins=0,
                num_losses=0,
                win_rate=0,
                avg_win=0,
                avg_loss=0,
                largest_win=0,
                largest_loss=0,
                profit_factor=0,
                max_drawdown_pct=0,
                max_drawdown_duration_hours=0,
                sharpe_ratio=0,
                sortino_ratio=0,
                calmar_ratio=0,
                avg_exposure_pct=0,
                max_concurrent_positions=0,
                total_time_in_market_pct=0,
                trades=[],
                equity_curve=equity_df,
                passed_thresholds=False,
                fail_reasons=["No trades executed"]
            )
        
        # Win/loss stats
        wins = trades_df[trades_df['pnl_usd'] > 0]
        losses = trades_df[trades_df['pnl_usd'] <= 0]
        
        num_wins = len(wins)
        num_losses = len(losses)
        win_rate = num_wins / len(trades_df) if len(trades_df) > 0 else 0
        
        avg_win = wins['pnl_usd'].mean() if len(wins) > 0 else 0
        avg_loss = losses['pnl_usd'].mean() if len(losses) > 0 else 0
        largest_win = wins['pnl_usd'].max() if len(wins) > 0 else 0
        largest_loss = losses['pnl_usd'].min() if len(losses) > 0 else 0
        
        gross_profit = wins['pnl_usd'].sum() if len(wins) > 0 else 0
        gross_loss = abs(losses['pnl_usd'].sum()) if len(losses) > 0 else 0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
        
        # Drawdown
        equity_df['peak'] = equity_df['equity'].cummax()
        equity_df['drawdown'] = (equity_df['equity'] - equity_df['peak']) / equity_df['peak'] * 100
        max_drawdown_pct = abs(equity_df['drawdown'].min())
        
        # Sharpe ratio
        returns = trades_df['pnl_pct'].values
        sharpe_ratio = (returns.mean() / returns.std() * np.sqrt(252)) if len(returns) > 1 and returns.std() > 0 else 0
        
        # Sortino ratio (uses only downside volatility)
        negative_returns = returns[returns < 0]
        downside_std = negative_returns.std() if len(negative_returns) > 1 else returns.std()
        sortino_ratio = (returns.mean() / downside_std * np.sqrt(252)) if downside_std > 0 else 0
        
        # Calmar ratio
        calmar_ratio = (total_pnl_pct / max_drawdown_pct) if max_drawdown_pct > 0 else 0
        
        # Exposure metrics
        avg_exposure_pct = equity_df['num_positions'].mean() * 10  # Rough estimate
        max_concurrent_positions = equity_df['num_positions'].max()
        total_time_in_market_pct = (equity_df['num_positions'] > 0).sum() / len(equity_df) * 100
        
        # Check thresholds
        thresholds = self.policy.spec.get('eval_metrics', {}).get('thresholds', {})
        passed = True
        fail_reasons = []
        
        if sharpe_ratio < thresholds.get('min_sharpe', 0):
            passed = False
            fail_reasons.append(f"Sharpe {sharpe_ratio:.2f} < {thresholds.get('min_sharpe')}")
        
        if max_drawdown_pct > thresholds.get('max_drawdown', 100) * 100:
            passed = False
            fail_reasons.append(f"Max DD {max_drawdown_pct:.1f}% > {thresholds.get('max_drawdown')*100:.1f}%")
        
        if win_rate < thresholds.get('min_win_rate', 0):
            passed = False
            fail_reasons.append(f"Win rate {win_rate:.1%} < {thresholds.get('min_win_rate'):.1%}")
        
        if profit_factor < thresholds.get('min_profit_factor', 0):
            passed = False
            fail_reasons.append(f"Profit factor {profit_factor:.2f} < {thresholds.get('min_profit_factor')}")
        
        return BacktestResult(
            config=self.config,
            total_pnl=total_pnl,
            total_pnl_pct=total_pnl_pct,
            num_trades=len(trades_df),
            num_wins=num_wins,
            num_losses=num_losses,
            win_rate=win_rate,
            avg_win=avg_win,
            avg_loss=avg_loss,
            largest_win=largest_win,
            largest_loss=largest_loss,
            profit_factor=profit_factor,
            max_drawdown_pct=max_drawdown_pct,
            max_drawdown_duration_hours=0,  # TODO: Calculate
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            calmar_ratio=calmar_ratio,
            avg_exposure_pct=avg_exposure_pct,
            max_concurrent_positions=int(max_concurrent_positions),
            total_time_in_market_pct=total_time_in_market_pct,
            trades=self.trades,
            equity_curve=equity_df,
            passed_thresholds=passed,
            fail_reasons=fail_reasons
        )
    
    def generate_report(self, result: BacktestResult, output_path: str):
        """
        Generate a Markdown report of backtest results.
        
        Args:
            result: BacktestResult
            output_path: Path to save report (.md file)
        """
        report = []
        report.append("# Backtest Report\n")
        report.append(f"**Strategy:** {result.config.strategy_id}\n")
        report.append(f"**Mint:** {result.config.mint}\n")
        report.append(f"**Period:** {result.config.start_time} to {result.config.end_time}\n")
        report.append(f"**Initial Bankroll:** ${result.config.initial_bankroll:,.2f}\n\n")
        
        report.append("## Performance Summary\n\n")
        report.append(f"- **Total PnL:** ${result.total_pnl:,.2f} ({result.total_pnl_pct:.2f}%)\n")
        report.append(f"- **Number of Trades:** {result.num_trades}\n")
        report.append(f"- **Win Rate:** {result.win_rate:.1%} ({result.num_wins}W / {result.num_losses}L)\n")
        report.append(f"- **Profit Factor:** {result.profit_factor:.2f}\n\n")
        
        report.append("## Risk Metrics\n\n")
        report.append(f"- **Max Drawdown:** {result.max_drawdown_pct:.2f}%\n")
        report.append(f"- **Sharpe Ratio:** {result.sharpe_ratio:.2f}\n")
        report.append(f"- **Sortino Ratio:** {result.sortino_ratio:.2f}\n")
        report.append(f"- **Calmar Ratio:** {result.calmar_ratio:.2f}\n\n")
        
        report.append("## Trade Statistics\n\n")
        report.append(f"- **Average Win:** ${result.avg_win:.2f}\n")
        report.append(f"- **Average Loss:** ${result.avg_loss:.2f}\n")
        report.append(f"- **Largest Win:** ${result.largest_win:.2f}\n")
        report.append(f"- **Largest Loss:** ${result.largest_loss:.2f}\n\n")
        
        report.append("## Threshold Check\n\n")
        if result.passed_thresholds:
            report.append("✅ **PASSED** - Strategy meets all thresholds\n\n")
        else:
            report.append("❌ **FAILED** - Strategy did not meet thresholds:\n\n")
            for reason in result.fail_reasons:
                report.append(f"- {reason}\n")
            report.append("\n")
        
        # Write to file with UTF-8 encoding (for emoji support on Windows)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(''.join(report))
        
        logger.info(f"Report saved to: {output_path}")


if __name__ == '__main__':
    # Test backtester (needs sample data)
    logging.basicConfig(level=logging.INFO)
    
    print("\n" + "="*60)
    print("Backtester Module Loaded")
    print("="*60)
    print("\nReady to backtest strategies!")
    print("\nUsage:")
    print("  1. Compile a strategy: policy = compiler.compile_strategy('strategy.yaml')")
    print("  2. Create config: config = BacktestConfig(...)")
    print("  3. Initialize: bt = Backtester(policy, config)")
    print("  4. Load data: bt.load_candles(candles_df)")
    print("  5. Run: result = bt.run()")
    print("  6. Report: bt.generate_report(result, 'report.md')")
