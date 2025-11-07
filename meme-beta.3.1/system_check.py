"""
SYSTEM CHECK - Verify Beta.3.1 Installation

This script checks if everything is set up correctly.

RUN THIS FIRST to verify your installation!

USAGE:
    python system_check.py
"""

import sys
from pathlib import Path
import importlib

def print_header(text):
    """Print a nice header."""
    print(f"\n{'=' * 60}")
    print(f"{text}")
    print(f"{'=' * 60}")

def check_python_version():
    """Check Python version."""
    print("\n[1/8] Checking Python version...")
    version = sys.version_info
    
    if version.major >= 3 and version.minor >= 9:
        print(f"✅ Python {version.major}.{version.minor}.{version.micro} (OK)")
        return True
    else:
        print(f"❌ Python {version.major}.{version.minor}.{version.micro} (Need 3.9+)")
        return False

def check_dependencies():
    """Check if required packages are installed."""
    print("\n[2/8] Checking dependencies...")
    
    required = [
        'numpy',
        'pandas',
        'sklearn',
        'xgboost',
        'psycopg2',
        'sqlalchemy',
        'joblib',
        'dotenv'
    ]
    
    missing = []
    
    for package in required:
        try:
            importlib.import_module(package if package != 'dotenv' else 'dotenv')
            print(f"✅ {package}")
        except ImportError:
            print(f"❌ {package} (missing)")
            missing.append(package)
    
    if missing:
        print(f"\n⚠️  Missing packages: {', '.join(missing)}")
        print("   Install with: pip install -r requirements.txt")
        return False
    
    return True

def check_env_file():
    """Check if .env file exists."""
    print("\n[3/8] Checking .env file...")
    
    env_file = Path('.env')
    
    if env_file.exists():
        print("✅ .env file exists")
        
        # Check for REPLACE_ME
        with open(env_file, 'r') as f:
            content = f.read()
            
            if 'REPLACE_ME' in content:
                print("⚠️  .env contains REPLACE_ME placeholders")
                print("   Edit .env and fill in your actual values")
                return False
        
        return True
    else:
        print("❌ .env file not found")
        print("   Copy .env.example to .env and fill in values")
        return False

def check_database_config():
    """Check database configuration."""
    print("\n[4/8] Checking database configuration...")
    
    try:
        from dotenv import load_dotenv
        import os
        
        load_dotenv()
        
        required_vars = ['DB_HOST', 'DB_PORT', 'DB_NAME', 'DB_USER', 'DB_PASSWORD']
        missing = []
        
        for var in required_vars:
            value = os.getenv(var)
            if not value or value == 'REPLACE_ME':
                missing.append(var)
                print(f"❌ {var} (not set)")
            else:
                # Mask password
                display_value = '***' if var == 'DB_PASSWORD' else value
                print(f"✅ {var} = {display_value}")
        
        if missing:
            print(f"\n⚠️  Missing variables: {', '.join(missing)}")
            print("   Edit .env and fill these in")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Error loading .env: {e}")
        return False

def check_database_connection():
    """Check database connection."""
    print("\n[5/8] Checking database connection...")
    
    try:
        from db import database as db
        
        if db.test_connection():
            print("✅ Database connection successful")
            return True
        else:
            print("❌ Database connection failed")
            print("   Check:")
            print("   1. PostgreSQL is running")
            print("   2. Credentials in .env are correct")
            print("   3. Database exists (or run: python cli.py init_db)")
            return False
            
    except Exception as e:
        print(f"❌ Error connecting to database: {e}")
        return False

def check_database_tables():
    """Check if database tables exist."""
    print("\n[6/8] Checking database tables...")
    
    try:
        from db import database as db
        
        conn = db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name
        """)
        
        tables = cursor.fetchall()
        cursor.close()
        conn.close()
        
        expected_tables = ['coins', 'candles', 'features', 'labels', 'trades', 'runs', 'models', 'evaluations']
        
        if tables:
            print(f"✅ Found {len(tables)} tables:")
            for (table_name,) in tables:
                print(f"   - {table_name}")
            return True
        else:
            print("❌ No tables found")
            print("   Run: python cli.py init_db")
            return False
            
    except Exception as e:
        print(f"⚠️  Could not check tables: {e}")
        return False

def check_beta2_path():
    """Check Beta.2 path."""
    print("\n[7/8] Checking Beta.2 path...")
    
    try:
        from dotenv import load_dotenv
        import os
        
        load_dotenv()
        
        beta2_path = os.getenv('BETA2_DATA_PATH')
        
        if not beta2_path or beta2_path == 'REPLACE_ME':
            print("❌ BETA2_DATA_PATH not set")
            print("   Edit .env and set path to Beta.2")
            return False
        
        path = Path(beta2_path)
        
        if path.exists():
            print(f"✅ Beta.2 path exists: {beta2_path}")
            return True
        else:
            print(f"⚠️  Beta.2 path not found: {beta2_path}")
            print("   Update BETA2_DATA_PATH in .env")
            return False
            
    except Exception as e:
        print(f"❌ Error checking Beta.2 path: {e}")
        return False

def check_directories():
    """Check if necessary directories exist."""
    print("\n[8/8] Checking directories...")
    
    directories = ['logs', 'models', 'checkpoints']
    all_exist = True
    
    for dir_name in directories:
        dir_path = Path(dir_name)
        
        if not dir_path.exists():
            print(f"⚠️  {dir_name}/ does not exist")
            print(f"   Creating {dir_name}/ ...")
            dir_path.mkdir(parents=True, exist_ok=True)
            print(f"   ✅ Created {dir_name}/")
        else:
            print(f"✅ {dir_name}/ exists")
    
    return True

def main():
    """Run all checks."""
    
    print_header("🔍 BETA.3.1 SYSTEM CHECK")
    print("\nThis script verifies your installation is correct.")
    
    checks = [
        ("Python version", check_python_version),
        ("Dependencies", check_dependencies),
        (".env file", check_env_file),
        ("Database config", check_database_config),
        ("Database connection", check_database_connection),
        ("Database tables", check_database_tables),
        ("Beta.2 path", check_beta2_path),
        ("Directories", check_directories)
    ]
    
    results = []
    
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ Error in {name} check: {e}")
            results.append((name, False))
    
    # Summary
    print_header("📊 SUMMARY")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    print(f"\nChecks passed: {passed}/{total}\n")
    
    for name, result in results:
        symbol = "✅" if result else "❌"
        print(f"{symbol} {name}")
    
    # Recommendations
    print("\n" + "=" * 60)
    
    if passed == total:
        print("🎉 ALL CHECKS PASSED!")
        print("\nYou're ready to use Beta.3.1!")
        print("\nNext steps:")
        print("  1. Import data: python cli.py import_beta2 --path \"YOUR_PATH\" --days 14")
        print("  2. Train model: python cli.py train --days 30")
        print("  3. Read QUICKSTART.md for full guide")
    else:
        print("⚠️  SOME CHECKS FAILED")
        print("\nPlease fix the issues above before proceeding.")
        print("\nCommon fixes:")
        print("  - Install dependencies: pip install -r requirements.txt")
        print("  - Create .env: copy .env.example .env")
        print("  - Edit .env and fill in REPLACE_ME values")
        print("  - Initialize database: python cli.py init_db")
        print("\nFor help, see QUICKSTART.md")
    
    print("=" * 60)
    
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
