# cli.py
"""
COMMAND LINE INTERFACE (CLI) FOR BETA.4

=== AVAILABLE COMMANDS ===
    init_db         - Initialize database (create all tables)
    run             - 🔥 START COMPLETE SYSTEM (Scanner + Trader + Ranker) 🔥
    scan            - Run scanner only (finds tokens)
    trade           - Run trader only (simulates trades)
    train_ranker    - Train ML ranker model
    evaluate        - Evaluate system performance
    backtest        - Run backtest on historical data
    test_db         - Test database connection

=== USAGE EXAMPLES ===
    # Initialize database first
    python cli.py init_db
    
    # Run the complete system (RECOMMENDED!)
    python cli.py run
    
    # Or run components separately:
    python cli.py scan                    # Scanner only
    python cli.py trade                   # Trader only
    python cli.py train_ranker --days 14  # Train ranker
    
    # Backtest
    python cli.py backtest --days 30 --bankroll 50
    
=== WHAT'S NEW IN BETA.4 ===
✅ Risk-aware safety gates (graded scoring)
✅ Micro-entry strategy (3 staged entries)
✅ Execution simulator (realistic fills)
✅ Smart-wallet graph tracking
✅ ATR trailing stops
✅ Scale-out exits
✅ Pre-sell testing
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

import argparse
import os
from dotenv import load_dotenv
from datetime import datetime


def cmd_init_db(args):
    """Initialize database tables"""
    print("🗄️  Initializing database...")
    print("=" * 80)
    print()
    
    try:
        import asyncio
        from db.init import init_database
        
        # Run database initialization
        success = asyncio.run(init_database())
        
        return 0 if success else 1
        
    except ImportError as e:
        print(f"❌ Error: Missing database module")
        print(f"   {e}")
        print()
        print("Install required package:")
        print("  pip install asyncpg")
        return 1
    
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


def cmd_run(args):
    """Run complete system (scanner + trader + ranker)"""
    print("🚀 Starting COMPLETE BETA.4 SYSTEM...")
    print("=" * 80)
    print()
    print("This will run:")
    print("  1. 🔍 Scanner - Discovers new tokens from blockchain")
    print("  2. 🧮 Ranker - Scores tokens using ML model")
    print("  3. 🤖 Trader - Simulates trades with risk-aware policy")
    print()
    print("=" * 80)
    print()
    
    # Load environment
    load_dotenv()
    bankroll = float(os.getenv('DEFAULT_BANKROLL', '50'))
    
    print(f"💰 Bankroll: ${bankroll:,.2f}")
    print(f"📊 System: Beta.4 (MEV-Aware with Risk Grading)")
    print()
    print("⏸️  Press Ctrl+C to stop")
    print("=" * 80)
    print()
    
    # TODO: Import and run main system
    # try:
    #     from runner import run_complete_system
    #     run_complete_system(bankroll=bankroll)
    # except KeyboardInterrupt:
    #     print("\n\n⏸️  System stopped by user")
    # except Exception as e:
    #     print(f"\n❌ Error: {e}")
    #     import traceback
    #     traceback.print_exc()
    
    print("⚠️  Main system runner not yet implemented.")
    print("   See beta.3.1 for reference implementation.")
    print("\nSystem will include:")
    print("  ✅ Integrated scanner (from beta.3.1)")
    print("  ✅ Risk-aware safety gates (NEW!)")
    print("  ✅ Micro-entry strategy (NEW!)")
    print("  ✅ Execution simulator (NEW!)")
    print("  ✅ Smart-wallet tracking (NEW!)")
    
    return 0


def cmd_scan(args):
    """Run scanner only"""
    print("🔍 Starting Token Scanner...")
    print("=" * 80)
    
    # TODO: Import and run scanner
    # try:
    #     import asyncio
    #     from scanner.runner import ScannerRunner
    #     
    #     scanner = ScannerRunner()
    #     asyncio.run(scanner.run())
    # except KeyboardInterrupt:
    #     print("\n\n⏸️  Scanner stopped")
    # except Exception as e:
    #     print(f"\n❌ Error: {e}")
    
    print("⚠️  Scanner can be copied from beta.3.1/scanner/")
    print("   Or integrated directly from that directory.")
    
    return 0


def cmd_trade(args):
    """Run trader only"""
    print("🤖 Starting Trading Simulator...")
    print("=" * 80)
    
    load_dotenv()
    bankroll = float(os.getenv('DEFAULT_BANKROLL', '50'))
    
    print(f"\n💰 Bankroll: ${bankroll:,.2f}")
    print("📊 Features:")
    print("  ✅ Risk-graded position sizing")
    print("  ✅ 3 micro-entries ($12/$18/$20)")
    print("  ✅ Scale-out exits (+45%, +100%)")
    print("  ✅ ATR trailing stops")
    print("  ✅ Execution simulator (realistic fills)")
    print()
    
    # TODO: Import and run trader
    # try:
    #     import asyncio
    #     from live_trader.engine import LiveTradingEngine
    #     
    #     trader = LiveTradingEngine(initial_bankroll=bankroll)
    #     asyncio.run(trader.run_trading_loop())
    # except KeyboardInterrupt:
    #     print("\n\n⏸️  Trader stopped")
    
    print("⚠️  Trader engine pending implementation.")
    print("   Will be upgraded from beta.3.1 with new features.")
    
    return 0


def cmd_train_ranker(args):
    """Train ML ranker model"""
    print("🧠 Training ML Ranker...")
    print("=" * 80)
    
    print(f"\nTraining parameters:")
    print(f"  Days of data: {args.days}")
    print(f"  Model type: {args.model_type}")
    print(f"  Test split: {args.test_split * 100:.0f}%")
    print()
    
    # TODO: Import and run training
    # from ranker.model_training import train_ranker
    # 
    # model_id = train_ranker(
    #     days=args.days,
    #     model_type=args.model_type,
    #     test_split=args.test_split
    # )
    # 
    # print(f"\n✅ Training complete!")
    # print(f"   Model ID: {model_id}")
    
    print("⚠️  Ranker training not yet implemented.")
    print("\nRanker will include:")
    print("  ✅ XGBoost/LightGBM models")
    print("  ✅ Top-K ranking optimization")
    print("  ✅ SHAP explainability")
    print("  ✅ Isotonic calibration")
    print("  ✅ Prediction horizons (2h / 6h / 24h)")
    
    return 0


def cmd_evaluate(args):
    """Evaluate system performance"""
    print("📊 Evaluating System Performance...")
    print("=" * 80)
    
    print(f"\nEvaluation parameters:")
    print(f"  Days: {args.days}")
    print(f"  Bankroll: ${args.bankroll:,.2f}")
    print()
    
    # TODO: Import and run evaluation
    # from evaluator.eval import evaluate_system
    # 
    # metrics = evaluate_system(
    #     days=args.days,
    #     bankroll=args.bankroll
    # )
    # 
    # print("\n✅ Evaluation complete!")
    # print(f"   Total PnL: ${metrics['total_pnl']:+,.2f}")
    # print(f"   Win Rate: {metrics['win_rate']:.1f}%")
    # print(f"   Sharpe Ratio: {metrics['sharpe']:.2f}")
    
    print("⚠️  Evaluation system pending implementation.")
    
    return 0


def cmd_backtest(args):
    """Run backtest on historical data"""
    print("📈 Running Backtest...")
    print("=" * 80)
    
    print(f"\nBacktest parameters:")
    print(f"  Days: {args.days}")
    print(f"  Bankroll: ${args.bankroll:,.2f}")
    print(f"  Use execution simulator: {args.realistic}")
    print()
    
    # TODO: Import and run backtest
    # from evaluator.backtest import run_backtest
    # 
    # results = run_backtest(
    #     days=args.days,
    #     bankroll=args.bankroll,
    #     use_realistic_fills=args.realistic
    # )
    # 
    # print("\n✅ Backtest complete!")
    # print(f"   Trades: {results['total_trades']}")
    # print(f"   Final bankroll: ${results['final_bankroll']:,.2f}")
    # print(f"   Return: {results['return_pct']:+.2f}%")
    
    print("⚠️  Backtest engine pending implementation.")
    print("\nBacktest will include:")
    print("  ✅ Realistic execution simulator")
    print("  ✅ Failed exit modeling")
    print("  ✅ Latency & slippage")
    print("  ✅ Risk-aware position sizing")
    
    return 0


def cmd_test_db(args):
    """Test database connection"""
    print("🔍 Testing Database Connection...")
    print("=" * 80)
    
    load_dotenv()
    
    print("\nDatabase configuration:")
    print(f"  Host: {os.getenv('DB_HOST', 'localhost')}")
    print(f"  Port: {os.getenv('DB_PORT', '5432')}")
    print(f"  Name: {os.getenv('DB_NAME', 'beta4_trading')}")
    print(f"  User: {os.getenv('DB_USER', 'postgres')}")
    print()
    
    try:
        import asyncio
        from db.client import create_db_client
        
        async def test():
            db = await create_db_client()
            # Try a simple query
            result = await db.fetch_one("SELECT 1 as test")
            await db.close()
            return result is not None
        
        if asyncio.run(test()):
            print("✅ Database connection successful!")
            print()
            print("Next steps:")
            print("  1. Run: python cli.py init_db (if not done yet)")
            print("  2. Run: python scanner/pumpfun_scanner.py")
            return 0
        else:
            print("❌ Connection failed (no result)")
            return 1
            
    except ImportError as e:
        print(f"❌ Error: {e}")
        print("\nInstall: pip install asyncpg")
        return 1
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        print("\nCheck:")
        print("  1. PostgreSQL is running")
        print("  2. DB_PASSWORD in .env is correct")
        print("  3. Database 'beta4_trading' exists")
        return 1


def main():
    """Main CLI entry point"""
    
    # Create main parser
    parser = argparse.ArgumentParser(
        description='Beta.4 ML Agent CLI - MEV-Aware Trading System',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    # Create subparsers for commands
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # init_db command
    parser_init = subparsers.add_parser('init_db', help='Initialize database')
    
    # run command (MAIN COMMAND)
    parser_run = subparsers.add_parser('run', help='Run complete system')
    
    # scan command
    parser_scan = subparsers.add_parser('scan', help='Run scanner only')
    
    # trade command
    parser_trade = subparsers.add_parser('trade', help='Run trader only')
    
    # train_ranker command
    parser_train = subparsers.add_parser('train_ranker', help='Train ML ranker')
    parser_train.add_argument('--days', type=int, default=14, help='Days of training data')
    parser_train.add_argument('--model-type', type=str, default='xgboost', 
                             choices=['xgboost', 'lightgbm'], help='Model type')
    parser_train.add_argument('--test-split', type=float, default=0.2, help='Test set fraction')
    
    # evaluate command
    parser_eval = subparsers.add_parser('evaluate', help='Evaluate system performance')
    parser_eval.add_argument('--days', type=int, default=7, help='Days to evaluate')
    parser_eval.add_argument('--bankroll', type=float, default=50, help='Initial bankroll')
    
    # backtest command
    parser_backtest = subparsers.add_parser('backtest', help='Run backtest')
    parser_backtest.add_argument('--days', type=int, default=30, help='Days to backtest')
    parser_backtest.add_argument('--bankroll', type=float, default=50, help='Initial bankroll')
    parser_backtest.add_argument('--realistic', action='store_true', 
                                help='Use realistic execution simulator')
    
    # test_db command
    parser_test = subparsers.add_parser('test_db', help='Test database connection')
    
    # Parse arguments
    args = parser.parse_args()
    
    # If no command specified, show help
    if not args.command:
        parser.print_help()
        return 1
    
    # Route to appropriate command handler
    commands = {
        'init_db': cmd_init_db,
        'run': cmd_run,
        'scan': cmd_scan,
        'trade': cmd_trade,
        'train_ranker': cmd_train_ranker,
        'evaluate': cmd_evaluate,
        'backtest': cmd_backtest,
        'test_db': cmd_test_db,
    }
    
    handler = commands.get(args.command)
    if handler:
        return handler(args)
    else:
        print(f"❌ Unknown command: {args.command}")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
