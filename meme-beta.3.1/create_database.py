# create_database.py
# Simple script to create the database

import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv

load_dotenv()

print("Creating beta31_ml database...")
print("=" * 60)

try:
    # Connect to postgres (default database)
    conn = psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', '!Morris2004'),
        database='postgres'
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cursor = conn.cursor()
    
    # Check if database exists
    cursor.execute("SELECT 1 FROM pg_database WHERE datname = 'beta31_ml'")
    exists = cursor.fetchone()
    
    if exists:
        print("\n✅ Database 'beta31_ml' already exists!")
    else:
        print("\n📦 Creating database 'beta31_ml'...")
        cursor.execute("CREATE DATABASE beta31_ml")
        print("✅ Database created successfully!")
    
    cursor.close()
    conn.close()
    
    print("\n" + "=" * 60)
    print("✅ Done! Now run:")
    print("  python cli.py init_db")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    print("\nPlease use pgAdmin to create the database manually:")
    print("  1. Open pgAdmin")
    print("  2. Right-click 'Databases'")
    print("  3. Create → Database")
    print("  4. Name: beta31_ml")
    print("  5. Save")
