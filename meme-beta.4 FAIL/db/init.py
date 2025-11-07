# db/init.py
"""
DATABASE INITIALIZATION

=== WHAT THIS DOES ===
Initializes the PostgreSQL database for beta.4.

=== FEATURES ===
- Creates database if it doesn't exist
- Runs schema SQL file
- Creates tables, views, functions
- Checks database status

=== USAGE ===
python -m db.init

OR from code:
from db.init import init_database
await init_database()
"""

import asyncio
import asyncpg
import os
import logging
from pathlib import Path
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


async def check_database_exists(
    host: str,
    port: int,
    database: str,
    user: str,
    password: str
) -> bool:
    """
    Check if database exists
    
    Args:
        host: Database host
        port: Database port
        database: Database name
        user: Database user
        password: Database password
    
    Returns:
        True if database exists
    """
    try:
        # Connect to postgres database to check
        conn = await asyncpg.connect(
            host=host,
            port=port,
            database='postgres',  # Connect to default postgres db
            user=user,
            password=password
        )
        
        # Check if our database exists
        result = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1",
            database
        )
        
        await conn.close()
        
        return result is not None
        
    except Exception as e:
        logger.error(f"Error checking database: {e}")
        return False


async def create_database(
    host: str,
    port: int,
    database: str,
    user: str,
    password: str
):
    """
    Create database if it doesn't exist
    
    Args:
        host: Database host
        port: Database port
        database: Database name
        user: Database user
        password: Database password
    """
    try:
        # Connect to postgres database
        conn = await asyncpg.connect(
            host=host,
            port=port,
            database='postgres',
            user=user,
            password=password
        )
        
        # Create database
        await conn.execute(f'CREATE DATABASE {database}')
        print(f"✅ Database '{database}' created")
        
        await conn.close()
        
    except asyncpg.exceptions.DuplicateDatabaseError:
        print(f"✅ Database '{database}' already exists")
    except Exception as e:
        print(f"❌ Error creating database: {e}")
        raise


async def run_schema_file(
    host: str,
    port: int,
    database: str,
    user: str,
    password: str,
    schema_file: Path
):
    """
    Run schema SQL file
    
    Args:
        host: Database host
        port: Database port
        database: Database name
        user: Database user
        password: Database password
        schema_file: Path to schema.sql file
    """
    try:
        # Connect to our database
        conn = await asyncpg.connect(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        
        # Read schema file
        schema_sql = schema_file.read_text()
        
        # Execute schema
        await conn.execute(schema_sql)
        print(f"✅ Schema initialized from {schema_file.name}")
        
        await conn.close()
        
    except Exception as e:
        print(f"❌ Error running schema: {e}")
        raise


async def verify_tables(
    host: str,
    port: int,
    database: str,
    user: str,
    password: str
) -> bool:
    """
    Verify tables were created
    
    Returns:
        True if all tables exist
    """
    expected_tables = [
        'tokens',
        'features',
        'trades',
        'positions',
        'smart_wallets',
        'smart_wallet_trades',
        'scanner_runs',
        'risk_assessments',
        'performance_metrics'
    ]
    
    try:
        conn = await asyncpg.connect(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        
        # Check each table
        all_exist = True
        for table in expected_tables:
            result = await conn.fetchval(
                """
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = $1
                """,
                table
            )
            
            if result:
                print(f"   ✅ {table}")
            else:
                print(f"   ❌ {table} (missing)")
                all_exist = False
        
        await conn.close()
        
        return all_exist
        
    except Exception as e:
        print(f"❌ Error verifying tables: {e}")
        return False


async def init_database():
    """
    Complete database initialization
    
    Steps:
    1. Load environment variables
    2. Check if database exists
    3. Create database if needed
    4. Run schema file
    5. Verify tables
    """
    print("=" * 80)
    print("DATABASE INITIALIZATION")
    print("=" * 80)
    print()
    
    # Load environment
    load_dotenv()
    
    # Get database config
    host = os.getenv('DB_HOST', 'localhost')
    port = int(os.getenv('DB_PORT', 5432))
    database = os.getenv('DB_NAME', 'beta4_trading')
    user = os.getenv('DB_USER', 'postgres')
    password = os.getenv('DB_PASSWORD', '')
    
    if not password:
        print("❌ Error: DB_PASSWORD not set in .env")
        print()
        print("Add to .env file:")
        print("DB_PASSWORD=your_postgres_password")
        return False
    
    print(f"📊 Database Configuration:")
    print(f"   Host: {host}")
    print(f"   Port: {port}")
    print(f"   Database: {database}")
    print(f"   User: {user}")
    print()
    
    try:
        # Step 1: Check if database exists
        print("Step 1: Checking if database exists...")
        exists = await check_database_exists(host, port, database, user, password)
        
        if exists:
            print(f"✅ Database '{database}' exists")
        else:
            print(f"⚠️  Database '{database}' does not exist")
            print()
            
            # Step 2: Create database
            print("Step 2: Creating database...")
            await create_database(host, port, database, user, password)
        
        print()
        
        # Step 3: Run schema
        print("Step 3: Running schema file...")
        schema_file = Path(__file__).parent / 'schema.sql'
        
        if not schema_file.exists():
            print(f"❌ Schema file not found: {schema_file}")
            return False
        
        await run_schema_file(host, port, database, user, password, schema_file)
        print()
        
        # Step 4: Verify tables
        print("Step 4: Verifying tables...")
        all_exist = await verify_tables(host, port, database, user, password)
        print()
        
        if all_exist:
            print("=" * 80)
            print("✅ DATABASE INITIALIZED SUCCESSFULLY!")
            print("=" * 80)
            print()
            print("You can now:")
            print("  1. Run scanner: python scanner/pumpfun_scanner.py")
            print("  2. View data: psql -U postgres -d beta4_trading")
            print("  3. Run system: python cli.py run")
            print()
            return True
        else:
            print("=" * 80)
            print("⚠️  DATABASE INITIALIZED WITH WARNINGS")
            print("=" * 80)
            print()
            print("Some tables are missing. Check errors above.")
            return False
        
    except Exception as e:
        print()
        print("=" * 80)
        print("❌ DATABASE INITIALIZATION FAILED")
        print("=" * 80)
        print()
        print(f"Error: {e}")
        print()
        print("Common issues:")
        print("  1. PostgreSQL not running")
        print("  2. Wrong password in .env")
        print("  3. User doesn't have CREATE DATABASE permission")
        print("  4. Connection refused (check host/port)")
        print()
        return False


# === MAIN ENTRY POINT ===
async def main():
    """Run database initialization"""
    success = await init_database()
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
