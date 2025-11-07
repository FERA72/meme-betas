# cli.py
"""
CLI - Command-line interface for Beta.3 ML

Commands:
- ingest_strategy <path>       - Parse and validate a strategy YAML
- backtest                      - Run backtest on a strategy
- train_imitation               - Train imitation learning model
- serve_sim                     - Start API server

This is your main entry point for running the system.

Usage:
    python cli.py ingest_strategy strategies/momentum_flow_v1.yaml
    python cli.py backtest --strategy momentum_flow_v1 --mint ABC123 --days 7
    python cli.py train_imitation --strategy momentum_flow_v1
    python cli.py serve_sim --port 8765
"""

import argparse
import logging
import sys
import os
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

# Import our modules
from strategy_compiler.compiler import StrategyCompiler, CompilationError
from backtester.backtester import Backtester, BacktestConfig
from learner.learner import ImitationLearner, TrainingConfig
from feature_store.feature_store import FeatureStore
from db.schemas import init_database, get_connection

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# COMMAND: ingest_strategy
# ============================================================================

def cmd_ingest_strategy(args):
    """
    Parse and validate a strategy YAML file.
    
    This compiles the strategy and checks for errors.
    """
    print("\n" + "="*60)
    print("Strategy Ingestion")
    print("="*60 + "\n")
    
    strategy_path = args.path
    
    if not os.path.exists(strategy_path):
        print(f"❌ Error: Strategy file not found: {strategy_path}")
        return 1
    
    try:
        # Compile strategy
        compiler = StrategyCompiler()
        policy = compiler.compile_strategy(strategy_path)
        
        print(f"✅ Strategy compiled successfully!")
        print(f"\nStrategy: {policy.name} v{policy.version}")
        print(f"Entry signals: {len(policy.entry_signals)}")
        print(f"Exit signals: {len(policy.exit_signals)}")
        print(f"Filters: {len(policy.filters)}")
        print(f"\nRisk Limits:")
        print(f"  - Max position size: {policy.risk['max_position_size']*100:.1f}%")
        print(f"  - Max concurrent: {policy.risk['max_concurrent_positions']}")
        print(f"  - Stop loss: {policy.risk['stop_loss_pct']:.1f}%")
        print(f"  - Max daily loss: {policy.risk['max_daily_loss']*100:.1f}%")
        
        print("\n✅ Strategy is valid and ready to use!")
        
        return 0
        
    except CompilationError as e:
        print(f"❌ Compilation Error: {e}")
        return 1
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.error("Full error:", exc_info=True)
        return 1


# ============================================================================
# COMMAND: backtest
# ============================================================================

def cmd_backtest(args):
    """
    Run a backtest on historical data.
    
    NOTE: This uses dummy data generation for testing.
    In production, you would load real candle data from your database.
    """
    print("\n" + "="*60)
    print("Backtest")
    print("="*60 + "\n")
    
    strategy_id = args.strategy
    mint = args.mint
    days = args.days
    bankroll = args.bankroll
    
    strategy_path = f"strategies/{strategy_id}.yaml"
    
    if not os.path.exists(strategy_path):
        print(f"❌ Error: Strategy not found: {strategy_id}")
        return 1
    
    try:
        # Compile strategy
        print(f"Compiling strategy: {strategy_id}...")
        compiler = StrategyCompiler()
        policy = compiler.compile_strategy(strategy_path)
        print(f"✅ Strategy compiled: {policy.name}")
        
        # Generate dummy candle data (REPLACE WITH REAL DATA IN PRODUCTION)
        print(f"\nGenerating {days} days of test data...")
        print("⚠️  NOTE: Using dummy data. Replace with real data from DB.")
        
        num_candles = days * 24 * 60  # 1-minute candles
        start_time = datetime.now() - timedelta(days=days)
        
        # Create dummy data
        dates = pd.date_range(start_time, periods=num_candles, freq='1min')
        base_price = 1.0
        
        candles_data = {
            'timestamp': dates,
            'open': np.random.uniform(0.9, 1.1, num_candles),
            'high': np.random.uniform(1.0, 1.2, num_candles),
            'low': np.random.uniform(0.8, 1.0, num_candles),
            'close': np.random.uniform(0.9, 1.1, num_candles),
            'volume': np.random.uniform(1000, 5000, num_candles),
            'buy_volume': np.random.uniform(400, 2500, num_candles),
            'sell_volume': np.random.uniform(400, 2500, num_candles),
            'liquidity_usd': np.random.uniform(10000, 50000, num_candles),
            'fdv': np.random.uniform(100000, 500000, num_candles),
        }
        
        candles_df = pd.DataFrame(candles_data)
        
        print(f"✅ Generated {len(candles_df)} candles")
        
        # Create backtest config
        config = BacktestConfig(
            strategy_id=strategy_id,
            mint=mint,
            start_time=start_time,
            end_time=datetime.now(),
            initial_bankroll=bankroll,
            verbose=True
        )
        
        # Initialize backtester
        print(f"\nInitializing backtester...")
        backtester = Backtester(policy, config)
        
        # Load candles
        print(f"Loading candles and computing features...")
        backtester.load_candles(candles_df)
        
        # Run backtest
        print(f"\nRunning backtest...\n")
        result = backtester.run()
        
        # Print summary
        print("\n" + "="*60)
        print("BACKTEST RESULTS")
        print("="*60)
        print(f"\n📊 Performance:")
        print(f"  Total PnL: ${result.total_pnl:,.2f} ({result.total_pnl_pct:.2f}%)")
        print(f"  Trades: {result.num_trades}")
        print(f"  Win Rate: {result.win_rate:.1%} ({result.num_wins}W / {result.num_losses}L)")
        print(f"  Profit Factor: {result.profit_factor:.2f}")
        
        print(f"\n📉 Risk Metrics:")
        print(f"  Max Drawdown: {result.max_drawdown_pct:.2f}%")
        print(f"  Sharpe Ratio: {result.sharpe_ratio:.2f}")
        print(f"  Sortino Ratio: {result.sortino_ratio:.2f}")
        
        print(f"\n💰 Trade Stats:")
        print(f"  Avg Win: ${result.avg_win:.2f}")
        print(f"  Avg Loss: ${result.avg_loss:.2f}")
        print(f"  Largest Win: ${result.largest_win:.2f}")
        print(f"  Largest Loss: ${result.largest_loss:.2f}")
        
        print(f"\n⚖️  Threshold Check:")
        if result.passed_thresholds:
            print(f"  ✅ PASSED - Strategy meets all thresholds")
        else:
            print(f"  ❌ FAILED - Strategy did not meet thresholds:")
            for reason in result.fail_reasons:
                print(f"     - {reason}")
        
        # Generate report
        report_path = f"backtest_report_{strategy_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        backtester.generate_report(result, report_path)
        print(f"\n📄 Report saved: {report_path}")
        
        print("\n" + "="*60 + "\n")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.error("Full error:", exc_info=True)
        return 1


# ============================================================================
# COMMAND: train_imitation
# ============================================================================

def cmd_train_imitation(args):
    """
    Train imitation learning model from a strategy.
    
    This learns to mimic the strategy's decisions.
    """
    print("\n" + "="*60)
    print("Imitation Learning Training")
    print("="*60 + "\n")
    
    strategy_id = args.strategy
    days = args.days
    
    strategy_path = f"strategies/{strategy_id}.yaml"
    
    if not os.path.exists(strategy_path):
        print(f"❌ Error: Strategy not found: {strategy_id}")
        return 1
    
    try:
        # Compile strategy
        print(f"Compiling strategy: {strategy_id}...")
        compiler = StrategyCompiler()
        policy = compiler.compile_strategy(strategy_path)
        
        # Generate training data (dummy for now)
        print(f"\nGenerating {days} days of training data...")
        print("⚠️  NOTE: Using dummy data. Replace with real data from DB.")
        
        num_candles = days * 24 * 60
        start_time = datetime.now() - timedelta(days=days)
        dates = pd.date_range(start_time, periods=num_candles, freq='1min')
        
        candles_data = {
            'timestamp': dates,
            'open': np.random.uniform(0.9, 1.1, num_candles),
            'high': np.random.uniform(1.0, 1.2, num_candles),
            'low': np.random.uniform(0.8, 1.0, num_candles),
            'close': np.random.uniform(0.9, 1.1, num_candles),
            'volume': np.random.uniform(1000, 5000, num_candles),
            'buy_volume': np.random.uniform(400, 2500, num_candles),
            'sell_volume': np.random.uniform(400, 2500, num_candles),
            'liquidity_usd': np.random.uniform(10000, 50000, num_candles),
            'fdv': np.random.uniform(100000, 500000, num_candles),
        }
        
        candles_df = pd.DataFrame(candles_data)
        
        # Compute features
        print(f"Computing features...")
        fs = FeatureStore()
        fs.load_candles(candles_df)
        fs.compute_all_features()
        candles_with_features = fs.df
        
        # Initialize imitation learner
        print(f"\nInitializing imitation learner...")
        config = TrainingConfig(
            model_type='imitation',
            strategy_id=strategy_id,
            training_runs=[],
            model_params={'n_estimators': 100, 'max_depth': 10}
        )
        
        learner = ImitationLearner(policy, config)
        
        # Collect demonstrations
        print(f"\nCollecting demonstrations from policy...")
        X, y = learner.collect_demonstrations(candles_with_features)
        
        # Train model
        print(f"\nTraining model...")
        result = learner.train(X, y)
        
        # Print results
        print("\n" + "="*60)
        print("TRAINING RESULTS")
        print("="*60)
        print(f"\nModel ID: {result.model_id}")
        print(f"Model Path: {result.model_path}")
        print(f"Training Time: {result.training_time_seconds:.1f}s")
        print(f"Samples: {result.num_samples}")
        print(f"\nMetrics:")
        print(f"  Train Accuracy: {result.metrics['train_accuracy']:.4f}")
        print(f"  Val Accuracy: {result.metrics['val_accuracy']:.4f}")
        
        print("\n✅ Model trained successfully!")
        print(f"Model saved to: {result.model_path}")
        
        print("\n" + "="*60 + "\n")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.error("Full error:", exc_info=True)
        return 1


# ============================================================================
# COMMAND: serve_sim
# ============================================================================

def cmd_serve_sim(args):
    """
    Start the API server for live simulations.
    
    This runs the Flask server that Beta.2 Discord bot calls.
    """
    print("\n" + "="*60)
    print("Starting API Server")
    print("="*60 + "\n")
    
    # Import and run server
    from api.server import app
    
    app.run(host=args.host, port=args.port, debug=args.debug)
    
    return 0


# ============================================================================
# COMMAND: init_db
# ============================================================================

def cmd_init_db(args):
    """Initialize the database"""
    print("\n" + "="*60)
    print("Database Initialization")
    print("="*60 + "\n")
    
    print("⚠️  Make sure you've:")
    print("  1. Installed PostgreSQL")
    print("  2. Updated db/schemas.py with your credentials")
    print("")
    
    response = input("Proceed? (yes/no): ").strip().lower()
    
    if response != 'yes':
        print("Aborted.")
        return 1
    
    try:
        init_database()
        print("\n✅ Database initialized successfully!")
        return 0
    except Exception as e:
        print(f"❌ Error: {e}")
        logger.error("Full error:", exc_info=True)
        return 1


# ============================================================================
# MAIN
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='Beta.3 ML - Command Line Interface',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Command: ingest_strategy
    parser_ingest = subparsers.add_parser('ingest_strategy', help='Parse and validate a strategy YAML')
    parser_ingest.add_argument('path', help='Path to strategy YAML file')
    
    # Command: backtest
    parser_backtest = subparsers.add_parser('backtest', help='Run backtest')
    parser_backtest.add_argument('--strategy', required=True, help='Strategy ID')
    parser_backtest.add_argument('--mint', default='TEST_MINT', help='Mint address')
    parser_backtest.add_argument('--days', type=int, default=7, help='Days of history')
    parser_backtest.add_argument('--bankroll', type=float, default=10000, help='Initial bankroll')
    
    # Command: train_imitation
    parser_train = subparsers.add_parser('train_imitation', help='Train imitation learning model')
    parser_train.add_argument('--strategy', required=True, help='Strategy ID')
    parser_train.add_argument('--days', type=int, default=14, help='Days of training data')
    
    # Command: serve_sim
    parser_serve = subparsers.add_parser('serve_sim', help='Start API server')
    parser_serve.add_argument('--port', type=int, default=8765, help='Port')
    parser_serve.add_argument('--host', default='0.0.0.0', help='Host')
    parser_serve.add_argument('--debug', action='store_true', help='Debug mode')
    
    # Command: init_db
    parser_init = subparsers.add_parser('init_db', help='Initialize database')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # Route to command handlers
    if args.command == 'ingest_strategy':
        return cmd_ingest_strategy(args)
    elif args.command == 'backtest':
        return cmd_backtest(args)
    elif args.command == 'train_imitation':
        return cmd_train_imitation(args)
    elif args.command == 'serve_sim':
        return cmd_serve_sim(args)
    elif args.command == 'init_db':
        return cmd_init_db(args)
    else:
        print(f"Unknown command: {args.command}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
