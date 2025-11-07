"""
COMMAND LINE INTERFACE (CLI)

This is the main entry point for running Beta.3.1 commands.

AVAILABLE COMMANDS:
    init_db         - Initialize database (create all tables)
    run             - 🔥 START LIVE SYSTEM (Scanner + Trader together!) 🔥
    scan            - Run scanner only (finds tokens)
    import_beta2    - Import historical data from Beta.2
    train           - Train a new model
    evaluate        - Evaluate a model
    simulate        - Run simulation
    list_models     - List all models
    test_db         - Test database connection
    ingest_live     - Continuously ingest Beta.2 logs

USAGE EXAMPLES:
    # Initialize database first
    python cli.py init_db
    
    # Run the complete live system (RECOMMENDED!)
    python cli.py run
    
    # Or run components separately:
    python cli.py scan                                    # Scanner only
    python cli.py import_beta2 --path "C:\\beta2\\data"   # Import historical
    python cli.py train --days 30                         # Train models
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

import argparse
import os
from dotenv import load_dotenv
from datetime import datetime

# Our modules
from db import database as db
from data_manager.etl import run_etl
from data_manager.live_ingest import start_ingestion


def cmd_init_db(args):
    """Initialize database."""
    print("🗄️  Initializing database...")
    print("=" * 60)
    
    # First, try to create the database if it doesn't exist
    try:
        import psycopg2
        from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
        
        # Connect to postgres database (default)
        conn = psycopg2.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            port=os.getenv('DB_PORT', '5432'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', ''),
            database='postgres'
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Check if database exists
        db_name = os.getenv('DB_NAME', 'beta31_ml')
        cursor.execute(f"SELECT 1 FROM pg_database WHERE datname = '{db_name}'")
        exists = cursor.fetchone()
        
        if not exists:
            print(f"\n📦 Creating database '{db_name}'...")
            cursor.execute(f"CREATE DATABASE {db_name}")
            print(f"✅ Database '{db_name}' created!")
        else:
            print(f"\n✅ Database '{db_name}' already exists")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"\n⚠️  Could not create database: {e}")
        print("\nTry manually:")
        print(f"  psql -U postgres -c \"CREATE DATABASE beta31_ml;\"")
        print("\nOr use pgAdmin to create the database.\n")
    
    # Now initialize tables
    success = db.init_database()
    
    if success:
        print("\n✅ Database initialized successfully!")
        print("\nNext step:")
        print("  python cli.py run")
        return 0
    else:
        print("\n❌ Database initialization failed!")
        print("Check your .env file and PostgreSQL connection.")
        return 1


def cmd_import_beta2(args):
    """Import data from Beta.2."""
    print("📥 Importing Beta.2 data...")
    print("=" * 60)
    
    if not args.path:
        print("❌ Error: --path is required!")
        print("\nUsage:")
        print("  python cli.py import_beta2 --path \"C:\\path\\to\\beta.2\" --days 7")
        return 1
    
    print(f"\nBeta.2 path: {args.path}")
    print(f"Days to import: {args.days}")
    
    try:
        num_coins, num_features = run_etl(args.path, days=args.days)
        
        print("\n✅ Import complete!")
        print(f"   Coins: {num_coins}")
        print(f"   Features: {num_features}")
        print("\nNext steps:")
        print("  1. Generate labels: python cli.py generate_labels --days 30")
        print("  2. Train model: python cli.py train --days 30")
        return 0
        
    except Exception as e:
        print(f"\n❌ Import failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


def cmd_train(args):
    """Train a model."""
    print("🧠 Training model...")
    print("=" * 60)
    
    # Import here to avoid circular imports
    import subprocess
    
    # Build command
    cmd = [
        sys.executable,
        "scripts/train_offline.py",
        "--days", str(args.days),
        "--test-split", str(args.test_split)
    ]
    
    if args.model_id:
        cmd.extend(["--model-id", args.model_id])
    
    if args.save_dir:
        cmd.extend(["--save-dir", args.save_dir])
    
    # Run training script
    result = subprocess.run(cmd)
    return result.returncode


def cmd_evaluate(args):
    """Evaluate a model."""
    if not args.model_id:
        print("❌ Error: --model-id is required!")
        print("\nUsage:")
        print("  python cli.py evaluate --model-id model_20250110_v1 --days 7")
        return 1
    
    print(f"📊 Evaluating model: {args.model_id}")
    print("=" * 60)
    
    # TODO: Implement evaluation
    print("\n⚠️  Evaluation not yet implemented.")
    print("   Run: python scripts/evaluate_model.py --model-id", args.model_id)
    
    return 0


def cmd_simulate(args):
    """Run live simulation."""
    if not args.model_id:
        print("❌ Error: --model-id is required!")
        print("\nUsage:")
        print("  python cli.py simulate --model-id model_20250110_v1 --bankroll 10000")
        return 1
    
    print(f"🚀 Starting simulation with model: {args.model_id}")
    print("=" * 60)
    
    # TODO: Implement simulation
    print("\n⚠️  Simulation not yet implemented.")
    print("   Run: python scripts/simulate_live.py --model-id", args.model_id)
    
    return 0


def cmd_generate_labels(args):
    """Generate training labels."""
    print("🏷️  Generating labels...")
    print("=" * 60)
    
    import subprocess
    
    # Build command
    cmd = [
        sys.executable,
        "data_manager/label_generator.py",
        "--days", str(args.days)
    ]
    
    if args.pump_threshold:
        cmd.extend(["--pump-threshold", str(args.pump_threshold)])
    
    if args.rug_threshold:
        cmd.extend(["--rug-threshold", str(args.rug_threshold)])
    
    # Run label generation script
    result = subprocess.run(cmd)
    return result.returncode


def cmd_list_models(args):
    """List all models."""
    print("📋 Listing all models...")
    print("=" * 60)
    
    try:
        models = db.get_all_models()
        
        if not models:
            print("\nNo models found in database.")
            print("\nTrain a model first:")
            print("  python cli.py train --days 30")
            return 0
        
        print(f"\nFound {len(models)} models:\n")
        
        for model in models:
            print(f"Model ID: {model['model_id']}")
            print(f"  Type: {model['model_type']}")
            print(f"  Trained: {model['trained_on']}")
            print(f"  Test Accuracy: {model.get('test_accuracy', 'N/A')}")
            print(f"  Status: {model['status']}")
            print(f"  Path: {model.get('model_path', 'N/A')}")
            print()
        
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1


def cmd_test_db(args):
    """Test database connection."""
    print("🔍 Testing database connection...")
    print("=" * 60)
    
    if db.test_connection():
        print("\n✅ Database connection successful!")
        
        # Try to list tables
        try:
            conn = db.get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name
            """)
            
            tables = cursor.fetchall()
            
            if tables:
                print("\nTables found:")
                for (table_name,) in tables:
                    print(f"  - {table_name}")
            else:
                print("\nNo tables found. Run:")
                print("  python cli.py init_db")
            
            cursor.close()
            conn.close()
            
        except Exception as e:
            print(f"\n⚠️  Connected but error querying: {e}")
        
        return 0
    else:
        print("\n❌ Database connection failed!")
        print("\nCheck:")
        print("  1. PostgreSQL is running")
        print("  2. .env file has correct credentials")
        print("  3. Database exists")
        return 1


def cmd_ingest_live(args):
    """Continuously ingest Beta.2 JSONL logs into the DB."""
    print("📥 Starting live ingestion...")
    print("=" * 60)

    # Resolve Beta.2 path from arg or .env
    try:
        load_dotenv()
        beta2_path = args.path or os.getenv('BETA2_DATA_PATH')
    except Exception:
        beta2_path = args.path

    if not beta2_path:
        print("❌ Error: Beta.2 path not provided and BETA2_DATA_PATH not set in .env")
        return 1

    print(f"\nBeta.2 path: {beta2_path}")
    print(f"Backfill days: {args.days}")
    print(f"Batch size: {args.batch_size} | Poll: {args.poll_interval}s | From start: {args.from_start}")
    print(f"Spawn Beta.2: {'YES' if args.spawn_beta2 else 'NO'}")

    try:
        start_ingestion(
            beta2_path=beta2_path,
            days=args.days,
            batch_size=args.batch_size,
            poll_interval=args.poll_interval,
            from_start=args.from_start,
            spawn_beta2=args.spawn_beta2,
        )
        return 0
    except KeyboardInterrupt:
        print("\n\nStopped live ingestion")
        return 0
    except Exception as e:
        print(f"\n❌ Live ingestion failed: {e}")
        return 1


def cmd_run(args):
    """Run complete live system (scanner + trader)"""
    print("🚀 Starting LIVE SYSTEM (Scanner + Trader)...")
    print("=" * 60)
    
    try:
        import subprocess
        
        # Run the combined system
        result = subprocess.run([
            sys.executable,
            "run_live.py"
        ])
        return result.returncode
        
    except KeyboardInterrupt:
        print("\n\n⚠️  System stopped by user")
        return 0
    except Exception as e:
        print(f"\n❌ System failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


def cmd_scan(args):
    """Run the integrated Beta.2 scanner (writes to DB)"""
    print("🔍 Starting integrated scanner...")
    print("=" * 60)
    
    try:
        import asyncio
        from scanner.runner import ScannerRunner
        from scanner.config import ScannerConfig
        
        # Validate config
        config = ScannerConfig()
        errors = config.validate()
        
        if errors:
            print("\n⚠️  Configuration Issues:")
            for error in errors:
                print(f"  {error}")
            print("\nNote: Scanner will continue but may have limited functionality.")
            print("")
        
        print("\n✅ Starting scanner...")
        print("This will continuously scan for new tokens and save them to the database.")
        print("Press Ctrl+C to stop.\n")
        
        # Run scanner
        scanner = ScannerRunner()
        asyncio.run(scanner.run())
        
        return 0
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Scanner stopped by user")
        return 0
    except Exception as e:
        print(f"\n❌ Scanner failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


def main():
    """Main CLI entry point."""
    
    # Create main parser
    parser = argparse.ArgumentParser(
        description='Beta.3.1 ML Agent CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    # Create subparsers for commands
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # init_db command
    parser_init = subparsers.add_parser('init_db', help='Initialize database')
    
    # run command (MAIN COMMAND - runs everything!)
    parser_run = subparsers.add_parser('run', help='Run complete live system (scanner + trader)')
    
    # import_beta2 command
    parser_import = subparsers.add_parser('import_beta2', help='Import Beta.2 data')
    parser_import.add_argument('--path', required=False, help='Path to Beta.2 directory (defaults to BETA2_DATA_PATH)')
    parser_import.add_argument('--days', type=int, default=7, help='Days of data to import')

    # ingest_live command
    parser_ingest = subparsers.add_parser('ingest_live', help='Continuously ingest Beta.2 logs')
    parser_ingest.add_argument('--path', required=False, help='Path to Beta.2 directory (defaults to BETA2_DATA_PATH)')
    parser_ingest.add_argument('--days', type=int, default=7, help='Days of history to backfill')
    parser_ingest.add_argument('--batch-size', type=int, default=100, help='DB insert batch size')
    parser_ingest.add_argument('--poll-interval', type=float, default=2.0, help='File polling interval (sec)')
    parser_ingest.add_argument('--from-start', action='store_true', help='Read log from beginning (ignore offset)')
    parser_ingest.add_argument('--spawn-beta2', action='store_true', help='Also launch Beta.2 runner')
    
    # train command
    parser_train = subparsers.add_parser('train', help='Train a model')
    parser_train.add_argument('--days', type=int, default=30, help='Days of training data')
    parser_train.add_argument('--test-split', type=float, default=0.2, help='Test set fraction')
    parser_train.add_argument('--model-id', type=str, help='Custom model ID')
    parser_train.add_argument('--save-dir', type=str, default='./models', help='Save directory')
    
    # evaluate command
    parser_eval = subparsers.add_parser('evaluate', help='Evaluate a model')
    parser_eval.add_argument('--model-id', required=True, help='Model to evaluate')
    parser_eval.add_argument('--days', type=int, default=7, help='Days of test data')
    parser_eval.add_argument('--bankroll', type=float, default=10000, help='Initial bankroll')
    
    # simulate command
    parser_sim = subparsers.add_parser('simulate', help='Run live simulation')
    parser_sim.add_argument('--model-id', required=True, help='Model to use')
    parser_sim.add_argument('--bankroll', type=float, default=10000, help='Initial bankroll')
    parser_sim.add_argument('--duration', type=int, default=3600, help='Duration in seconds')
    
    # generate_labels command
    parser_labels = subparsers.add_parser('generate_labels', help='Generate training labels')
    parser_labels.add_argument('--days', type=int, default=30, help='Days of data to process')
    parser_labels.add_argument('--pump-threshold', type=float, default=0.20, help='Pump threshold')
    parser_labels.add_argument('--rug-threshold', type=float, default=-0.50, help='Rug threshold')
    
    # list_models command
    parser_list = subparsers.add_parser('list_models', help='List all models')
    
    # test_db command
    parser_test = subparsers.add_parser('test_db', help='Test database connection')
    
    # scan command (NEW: integrated scanner)
    parser_scan = subparsers.add_parser('scan', help='Run integrated token scanner (saves to DB)')
    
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
        'import_beta2': cmd_import_beta2,
        'generate_labels': cmd_generate_labels,
        'train': cmd_train,
        'evaluate': cmd_evaluate,
        'simulate': cmd_simulate,
        'list_models': cmd_list_models,
        'test_db': cmd_test_db,
        'ingest_live': cmd_ingest_live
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
