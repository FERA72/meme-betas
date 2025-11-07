# db/client.py
"""
DATABASE CLIENT - PostgreSQL Connection & Operations

=== WHAT THIS DOES ===
Manages PostgreSQL database connections and provides
CRUD operations for all beta.4 data.

=== FEATURES ===
- Connection pooling
- Async operations
- Prepared statements
- Transaction support
- Error handling

=== USAGE ===
db = await create_db_client()

# Insert token
token_id = await db.insert_token(mint="ABC123...", ...)

# Get token
token = await db.get_token(mint="ABC123...")

# Insert trade
trade_id = await db.insert_trade(token_id=1, ...)

# Get active positions
positions = await db.get_active_positions()

# Always close
await db.close()
"""

import asyncpg  # Async PostgreSQL driver
import logging  # Logging
from typing import Dict, List, Optional, Any  # Type hints
from datetime import datetime, timezone  # Time handling
import json  # JSON encoding
import os  # Environment variables

logger = logging.getLogger(__name__)


class DatabaseClient:
    """
    PostgreSQL database client for beta.4
    
    === HOW TO USE ===
    # Create client
    db = DatabaseClient(
        host="localhost",
        port=5432,
        database="beta4_trading",
        user="postgres",
        password="your_password"
    )
    
    # Connect
    await db.connect()
    
    # Use it
    token_id = await db.insert_token(mint="ABC", symbol="TEST")
    
    # Close
    await db.close()
    """
    
    def __init__(
        self,
        host: str = "localhost",
        port: int = 5432,
        database: str = "beta4_trading",
        user: str = "postgres",
        password: str = "",
        min_connections: int = 2,
        max_connections: int = 10
    ):
        """
        Initialize database client
        
        Args:
            host: Database host
            port: Database port
            database: Database name
            user: Database user
            password: Database password
            min_connections: Minimum pool connections
            max_connections: Maximum pool connections
        """
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.min_connections = min_connections
        self.max_connections = max_connections
        
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self):
        """Create connection pool"""
        if self.pool:
            return  # Already connected
        
        try:
            self.pool = await asyncpg.create_pool(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                min_size=self.min_connections,
                max_size=self.max_connections,
                command_timeout=60
            )
            
            logger.info(f"Connected to database: {self.database}")
            
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            raise
    
    async def close(self):
        """Close connection pool"""
        if self.pool:
            await self.pool.close()
            self.pool = None
            logger.info("Database connection closed")
    
    async def execute(self, query: str, *args):
        """
        Execute a query that doesn't return data
        
        Args:
            query: SQL query
            *args: Query parameters
        
        Returns:
            Status string (e.g., "INSERT 0 1")
        """
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            return await conn.execute(query, *args)
    
    async def fetch_one(self, query: str, *args) -> Optional[Dict]:
        """
        Fetch single row
        
        Args:
            query: SQL query
            *args: Query parameters
        
        Returns:
            Row as dictionary or None
        """
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(query, *args)
            return dict(row) if row else None
    
    async def fetch_all(self, query: str, *args) -> List[Dict]:
        """
        Fetch multiple rows
        
        Args:
            query: SQL query
            *args: Query parameters
        
        Returns:
            List of rows as dictionaries
        """
        if not self.pool:
            await self.connect()
        
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query, *args)
            return [dict(row) for row in rows]
    
    # ========================================================================
    # TOKENS
    # ========================================================================
    
    async def insert_token(
        self,
        mint: str,
        symbol: Optional[str] = None,
        name: Optional[str] = None,
        source: str = "pumpfun",
        **kwargs
    ) -> int:
        """
        Insert new token
        
        Args:
            mint: Token mint address
            symbol: Token symbol
            name: Token name
            source: Token source (pumpfun, raydium, etc.)
            **kwargs: Additional fields
        
        Returns:
            Token ID
        
        Example:
            token_id = await db.insert_token(
                mint="ABC123...",
                symbol="PEPE",
                source="pumpfun",
                deployer="WALLET123...",
                price_usd=0.001
            )
        """
        query = """
            INSERT INTO tokens (mint, symbol, name, source, created_at, discovered_at)
            VALUES ($1, $2, $3, $4, $5, NOW())
            RETURNING id
        """
        
        created_at = kwargs.get('created_at', datetime.now(timezone.utc))
        
        result = await self.fetch_one(query, mint, symbol, name, source, created_at)
        return result['id']
    
    async def get_token(self, mint: str) -> Optional[Dict]:
        """
        Get token by mint address
        
        Args:
            mint: Token mint address
        
        Returns:
            Token data or None
        """
        query = "SELECT * FROM tokens WHERE mint = $1"
        return await self.fetch_one(query, mint)
    
    async def get_token_by_id(self, token_id: int) -> Optional[Dict]:
        """Get token by ID"""
        query = "SELECT * FROM tokens WHERE id = $1"
        return await self.fetch_one(query, token_id)
    
    async def update_token(self, mint: str, **kwargs):
        """
        Update token fields
        
        Args:
            mint: Token mint address
            **kwargs: Fields to update
        
        Example:
            await db.update_token(
                mint="ABC123...",
                price_usd=0.002,
                market_cap_usd=50000
            )
        """
        if not kwargs:
            return
        
        # Build SET clause
        set_parts = []
        values = []
        param_num = 1
        
        for key, value in kwargs.items():
            set_parts.append(f"{key} = ${param_num}")
            values.append(value)
            param_num += 1
        
        # Add mint as last parameter
        values.append(mint)
        
        query = f"""
            UPDATE tokens
            SET {', '.join(set_parts)}, last_updated = NOW()
            WHERE mint = ${param_num}
        """
        
        await self.execute(query, *values)
    
    async def get_recent_tokens(
        self,
        source: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict]:
        """
        Get recent tokens
        
        Args:
            source: Filter by source (optional)
            limit: Maximum results
        
        Returns:
            List of tokens
        """
        if source:
            query = """
                SELECT * FROM tokens
                WHERE source = $1 AND is_active = TRUE
                ORDER BY discovered_at DESC
                LIMIT $2
            """
            return await self.fetch_all(query, source, limit)
        else:
            query = """
                SELECT * FROM tokens
                WHERE is_active = TRUE
                ORDER BY discovered_at DESC
                LIMIT $1
            """
            return await self.fetch_all(query, limit)
    
    # ========================================================================
    # FEATURES
    # ========================================================================
    
    async def insert_features(self, token_id: int, features: Dict) -> int:
        """
        Insert feature set for a token
        
        Args:
            token_id: Token ID
            features: Feature dictionary
        
        Returns:
            Feature ID
        
        Example:
            feature_id = await db.insert_features(
                token_id=1,
                features={
                    'price_usd': 0.001,
                    'market_cap_usd': 50000,
                    'liquidity_usd': 10000,
                    ...
                }
            )
        """
        query = """
            INSERT INTO features (
                token_id, price_usd, market_cap_usd, fdv_usd, liquidity_usd,
                volume_24h_usd, fdv_to_liq_ratio, vol_to_liq_ratio,
                buys_24h, sells_24h, buy_sell_ratio, unique_buyers, unique_sellers,
                buyer_momentum, total_holders, top5_holder_pct, top10_holder_pct,
                smart_wallet_count, smart_money_score, is_honeypot, is_mintable,
                is_freezable, sell_fee, buy_fee, bonding_curve_progress,
                bonding_curve_sol_collected, age_seconds, age_minutes,
                risk_level, risk_score, warning_count
            ) VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                $11, $12, $13, $14, $15, $16, $17, $18, $19, $20,
                $21, $22, $23, $24, $25, $26, $27, $28, $29, $30, $31
            )
            RETURNING id
        """
        
        result = await self.fetch_one(
            query,
            token_id,
            features.get('price_usd'),
            features.get('market_cap_usd'),
            features.get('fdv', features.get('market_cap_usd')),
            features.get('liq_usd'),
            features.get('volume_24h', 0),
            features.get('fdv_to_liq'),
            features.get('vol_to_liq'),
            features.get('buys_24h', 0),
            features.get('sells_24h', 0),
            features.get('buy_sell_ratio', 1.0),
            features.get('unique_buyers', 0),
            features.get('unique_sellers', 0),
            features.get('buyer_momentum', 1.0),
            features.get('holders', 0),
            features.get('top5_pct', 0),
            features.get('top10_pct', 0),
            features.get('smart_wallet_count', 0),
            features.get('smart_money_score', 0),
            features.get('is_honeypot', False),
            features.get('is_mintable', False),
            features.get('is_freezable', False),
            features.get('sell_fee', 0),
            features.get('buy_fee', 0),
            features.get('bonding_curve_progress_pct', 0),
            features.get('bonding_curve_sol_collected', 0),
            features.get('age_seconds', 0),
            features.get('age_minutes', 0),
            features.get('risk_level', 'LOW'),
            features.get('risk_score', 0),
            features.get('warning_count', 0)
        )
        
        return result['id']
    
    async def get_token_features(self, token_id: int, limit: int = 10) -> List[Dict]:
        """
        Get feature history for a token
        
        Args:
            token_id: Token ID
            limit: Maximum results
        
        Returns:
            List of feature sets
        """
        query = """
            SELECT * FROM features
            WHERE token_id = $1
            ORDER BY extracted_at DESC
            LIMIT $2
        """
        return await self.fetch_all(query, token_id, limit)
    
    # ========================================================================
    # POSITIONS
    # ========================================================================
    
    async def insert_position(
        self,
        token_id: int,
        entry_price: float,
        entry_amount_usd: float,
        entry_amount_tokens: float,
        entry_risk_level: str
    ) -> int:
        """
        Create new position
        
        Args:
            token_id: Token ID
            entry_price: Entry price
            entry_amount_usd: USD amount invested
            entry_amount_tokens: Tokens received
            entry_risk_level: Risk level (LOW/MEDIUM/HIGH)
        
        Returns:
            Position ID
        """
        query = """
            INSERT INTO positions (
                token_id, entry_price, entry_amount_usd, entry_amount_tokens,
                entry_risk_level, remaining_tokens, total_invested_usd
            ) VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING id
        """
        
        result = await self.fetch_one(
            query,
            token_id,
            entry_price,
            entry_amount_usd,
            entry_amount_tokens,
            entry_risk_level,
            entry_amount_tokens,  # Initially all tokens remain
            entry_amount_usd      # Initially total invested = entry amount
        )
        
        return result['id']
    
    async def get_active_positions(self) -> List[Dict]:
        """Get all active positions"""
        query = """
            SELECT * FROM v_active_positions
            ORDER BY opened_at DESC
        """
        return await self.fetch_all(query)
    
    async def update_position(self, position_id: int, **kwargs):
        """Update position fields"""
        if not kwargs:
            return
        
        set_parts = []
        values = []
        param_num = 1
        
        for key, value in kwargs.items():
            set_parts.append(f"{key} = ${param_num}")
            values.append(value)
            param_num += 1
        
        values.append(position_id)
        
        query = f"""
            UPDATE positions
            SET {', '.join(set_parts)}
            WHERE id = ${param_num}
        """
        
        await self.execute(query, *values)
    
    async def close_position(
        self,
        position_id: int,
        close_reason: str,
        final_pnl_usd: float,
        final_pnl_pct: float
    ):
        """Close a position"""
        query = """
            UPDATE positions
            SET status = 'CLOSED',
                closed_at = NOW(),
                close_reason = $2,
                total_pnl_usd = $3,
                pnl_pct = $4,
                hold_duration_sec = EXTRACT(EPOCH FROM (NOW() - opened_at))::INTEGER
            WHERE id = $1
        """
        
        await self.execute(query, position_id, close_reason, final_pnl_usd, final_pnl_pct)
    
    # ========================================================================
    # TRADES
    # ========================================================================
    
    async def insert_trade(
        self,
        token_id: int,
        action: str,
        amount_usd: float,
        expected_price: float,
        position_id: Optional[int] = None,
        **kwargs
    ) -> int:
        """
        Insert trade
        
        Args:
            token_id: Token ID
            action: BUY or SELL
            amount_usd: USD amount
            expected_price: Expected price
            position_id: Position ID (optional)
            **kwargs: Additional fields
        
        Returns:
            Trade ID
        """
        query = """
            INSERT INTO trades (
                token_id, position_id, action, status,
                amount_usd, expected_price, entry_reason, risk_level
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            RETURNING id
        """
        
        result = await self.fetch_one(
            query,
            token_id,
            position_id,
            action,
            kwargs.get('status', 'PENDING'),
            amount_usd,
            expected_price,
            kwargs.get('entry_reason', ''),
            kwargs.get('risk_level', 'LOW')
        )
        
        return result['id']
    
    async def update_trade_executed(
        self,
        trade_id: int,
        actual_price: float,
        amount_tokens: float,
        signature: str,
        **kwargs
    ):
        """Mark trade as executed"""
        query = """
            UPDATE trades
            SET status = 'EXECUTED',
                executed_at = NOW(),
                actual_price = $2,
                amount_tokens = $3,
                signature = $4,
                slippage_pct = $5,
                total_fees_usd = $6
            WHERE id = $1
        """
        
        await self.execute(
            query,
            trade_id,
            actual_price,
            amount_tokens,
            signature,
            kwargs.get('slippage_pct', 0),
            kwargs.get('total_fees_usd', 0)
        )
    
    async def get_position_trades(self, position_id: int) -> List[Dict]:
        """Get all trades for a position"""
        query = """
            SELECT * FROM trades
            WHERE position_id = $1
            ORDER BY executed_at ASC
        """
        return await self.fetch_all(query, position_id)
    
    # ========================================================================
    # SMART WALLETS
    # ========================================================================
    
    async def upsert_smart_wallet(
        self,
        wallet_address: str,
        **kwargs
    ) -> int:
        """
        Insert or update smart wallet
        
        Args:
            wallet_address: Wallet address
            **kwargs: Wallet metrics
        
        Returns:
            Wallet ID
        """
        query = """
            INSERT INTO smart_wallets (
                wallet_address, total_trades, winning_trades, win_rate,
                total_pnl_usd, avg_pnl_usd, pnl_zscore, smart_money_score
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (wallet_address)
            DO UPDATE SET
                total_trades = EXCLUDED.total_trades,
                winning_trades = EXCLUDED.winning_trades,
                win_rate = EXCLUDED.win_rate,
                total_pnl_usd = EXCLUDED.total_pnl_usd,
                avg_pnl_usd = EXCLUDED.avg_pnl_usd,
                pnl_zscore = EXCLUDED.pnl_zscore,
                smart_money_score = EXCLUDED.smart_money_score,
                last_updated = NOW()
            RETURNING id
        """
        
        result = await self.fetch_one(
            query,
            wallet_address,
            kwargs.get('total_trades', 0),
            kwargs.get('winning_trades', 0),
            kwargs.get('win_rate', 0),
            kwargs.get('total_pnl_usd', 0),
            kwargs.get('avg_pnl_usd', 0),
            kwargs.get('pnl_zscore', 0),
            kwargs.get('smart_money_score', 0)
        )
        
        return result['id']
    
    async def get_top_smart_wallets(self, limit: int = 100) -> List[Dict]:
        """Get top smart wallets by score"""
        query = """
            SELECT * FROM smart_wallets
            WHERE is_active = TRUE
            ORDER BY smart_money_score DESC
            LIMIT $1
        """
        return await self.fetch_all(query, limit)
    
    # ========================================================================
    # SCANNER RUNS
    # ========================================================================
    
    async def start_scanner_run(self, scanner_type: str) -> int:
        """Start new scanner run"""
        query = """
            INSERT INTO scanner_runs (scanner_type, status)
            VALUES ($1, 'running')
            RETURNING id
        """
        result = await self.fetch_one(query, scanner_type)
        return result['id']
    
    async def complete_scanner_run(
        self,
        run_id: int,
        tokens_discovered: int,
        tokens_analyzed: int,
        tokens_forwarded: int,
        tokens_rejected: int
    ):
        """Mark scanner run as complete"""
        query = """
            UPDATE scanner_runs
            SET status = 'completed',
                completed_at = NOW(),
                tokens_discovered = $2,
                tokens_analyzed = $3,
                tokens_forwarded = $4,
                tokens_rejected = $5,
                duration_sec = EXTRACT(EPOCH FROM (NOW() - started_at))::INTEGER
            WHERE id = $1
        """
        
        await self.execute(
            query,
            run_id,
            tokens_discovered,
            tokens_analyzed,
            tokens_forwarded,
            tokens_rejected
        )
    
    # ========================================================================
    # PERFORMANCE
    # ========================================================================
    
    async def get_daily_performance(self, days: int = 30) -> List[Dict]:
        """Get daily performance metrics"""
        query = """
            SELECT * FROM v_daily_performance
            ORDER BY trade_date DESC
            LIMIT $1
        """
        return await self.fetch_all(query, days)
    
    async def get_top_tokens(self, limit: int = 20) -> List[Dict]:
        """Get top performing tokens"""
        query = """
            SELECT * FROM v_top_tokens
            LIMIT $1
        """
        return await self.fetch_all(query, limit)


# === HELPER FUNCTION ===
async def create_db_client(
    host: Optional[str] = None,
    port: Optional[int] = None,
    database: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None
) -> DatabaseClient:
    """
    Create database client from environment variables
    
    Reads from .env:
    - DB_HOST (default: localhost)
    - DB_PORT (default: 5432)
    - DB_NAME (default: beta4_trading)
    - DB_USER (default: postgres)
    - DB_PASSWORD (required!)
    
    Returns:
        Connected DatabaseClient
    
    Example:
        db = await create_db_client()
        token_id = await db.insert_token(mint="ABC", symbol="TEST")
        await db.close()
    """
    # Get from environment or use defaults
    host = host or os.getenv('DB_HOST', 'localhost')
    port = port or int(os.getenv('DB_PORT', 5432))
    database = database or os.getenv('DB_NAME', 'beta4_trading')
    user = user or os.getenv('DB_USER', 'postgres')
    password = password or os.getenv('DB_PASSWORD', '')
    
    # Create and connect
    client = DatabaseClient(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password
    )
    
    await client.connect()
    
    return client


# === EXAMPLE USAGE ===
"""
Example: Using the database client

import asyncio
import os
from dotenv import load_dotenv
from db.client import create_db_client

async def main():
    load_dotenv()
    
    # Create client
    db = await create_db_client()
    
    try:
        # Insert token
        token_id = await db.insert_token(
            mint="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            symbol="USDC",
            name="USD Coin",
            source="raydium",
            price_usd=1.0
        )
        print(f"Token created: {token_id}")
        
        # Get token
        token = await db.get_token("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v")
        print(f"Token: {token['symbol']}")
        
        # Create position
        position_id = await db.insert_position(
            token_id=token_id,
            entry_price=1.0,
            entry_amount_usd=50.0,
            entry_amount_tokens=50.0,
            entry_risk_level="LOW"
        )
        print(f"Position created: {position_id}")
        
        # Get active positions
        positions = await db.get_active_positions()
        print(f"Active positions: {len(positions)}")
        
        # Get performance
        daily = await db.get_daily_performance(days=7)
        print(f"Last 7 days: {len(daily)} days")
        
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
"""
