# db/integration.py
import asyncpg
from typing import List, Dict, Optional
import os
from datetime import datetime, timedelta
import logging
import json
from pathlib import Path

logger = logging.getLogger(__name__)


class DatabaseIntegration:
    def __init__(self):
        self.host = os.getenv('DB_HOST', 'localhost')
        self.port = int(os.getenv('DB_PORT', 5432))
        self.database = os.getenv('DB_NAME', 'beta4_trading')
        self.user = os.getenv('DB_USER', 'postgres')
        self.password = os.getenv('DB_PASSWORD', '')
        self.conn = None
        
        # Fallback file storage
        self.use_file_storage = False
        self.storage_file = Path("simulation_trades.jsonl")
        
    async def connect(self):
        try:
            self.conn = await asyncpg.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                timeout=10
            )
            logger.info("✅ Database connected")
            self.use_file_storage = False
        except Exception as e:
            logger.warning(f"Database connection failed, using file storage: {e}")
            self.use_file_storage = True
            # Create storage file if doesn't exist
            if not self.storage_file.exists():
                self.storage_file.write_text("")
    
    async def close(self):
        if self.conn:
            await self.conn.close()
    
    async def save_trade(self, trade_data: Dict):
        if self.use_file_storage:
            # Save to file
            try:
                with open(self.storage_file, 'a') as f:
                    trade_data['saved_at'] = datetime.now().isoformat()
                    f.write(json.dumps(trade_data, default=str) + "\n")
                logger.debug(f"Saved trade to file: {trade_data['action']}")
            except Exception as e:
                logger.error(f"Failed to save to file: {e}")
        else:
            # Save to database
            try:
                token_id = await self._get_or_create_token(trade_data['mint'])
                
                await self.conn.execute("""
                    INSERT INTO trades (
                        token_id, action, executed_at, amount_usd,
                        actual_price, pnl_usd, pnl_pct, status
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, 'EXECUTED')
                """,
                    token_id,
                    trade_data['action'],
                    trade_data['executed_at'],
                    trade_data['amount_usd'],
                    trade_data.get('price', 0),
                    trade_data.get('pnl_usd'),
                    trade_data.get('pnl_pct')
                )
                
            except Exception as e:
                logger.error(f"Failed to save trade: {e}")
    
    async def _get_or_create_token(self, mint: str) -> int:
        row = await self.conn.fetchrow(
            "SELECT id FROM tokens WHERE mint = $1",
            mint
        )
        
        if row:
            return row['id']
        
        row = await self.conn.fetchrow("""
            INSERT INTO tokens (mint, discovered_at, source)
            VALUES ($1, $2, 'pumpfun')
            RETURNING id
        """, mint, datetime.now())
        
        return row['id']
    
    async def load_simulation_data(self, days: int = 7) -> List[Dict]:
        if self.use_file_storage:
            # Load from file
            try:
                if not self.storage_file.exists():
                    return []
                
                cutoff = datetime.now() - timedelta(days=days)
                trades = []
                
                with open(self.storage_file, 'r') as f:
                    for line in f:
                        if line.strip():
                            trade = json.loads(line)
                            # Check if within time range
                            executed_at = datetime.fromisoformat(trade['executed_at'].replace('Z', '+00:00'))
                            if executed_at >= cutoff:
                                trades.append(trade)
                
                logger.info(f"✅ Loaded {len(trades)} trades from file")
                return trades
                
            except Exception as e:
                logger.error(f"Failed to load from file: {e}")
                return []
        else:
            # Load from database
            try:
                cutoff = datetime.now() - timedelta(days=days)
                
                rows = await self.conn.fetch("""
                    SELECT 
                        t.mint,
                        t.symbol,
                        tr.action,
                        tr.executed_at,
                        tr.amount_usd,
                        tr.actual_price,
                        tr.pnl_usd,
                        tr.pnl_pct
                    FROM trades tr
                    JOIN tokens t ON t.id = tr.token_id
                    WHERE tr.executed_at >= $1
                    ORDER BY tr.executed_at
                """, cutoff)
                
                return [dict(row) for row in rows]
                
            except Exception as e:
                logger.error(f"Failed to load simulation data: {e}")
                return []
