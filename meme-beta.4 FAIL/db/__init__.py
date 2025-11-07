# db/__init__.py
"""
Database Module

Exports:
- DatabaseClient: Main database client
- create_db_client: Helper to create client from env vars
- init_database: Initialize database schema
"""

from .client import DatabaseClient, create_db_client
from .init import init_database, check_database_exists

__all__ = [
    'DatabaseClient',
    'create_db_client',
    'init_database',
    'check_database_exists'
]
