"""
Realtime Token Mint Monitor (Solana RPC WebSocket)
==================================================

This script subscribes to the Solana Token programs via the official
`wss://api.mainnet-beta.solana.com` websocket, captures brand-new mint
accounts as soon as they are created, enriches them with basic context,
and displays the latest N discoveries in a Rich dashboard before exiting.

By default it listens to both the legacy SPL Token program and the Token-2022
program. You can override the list by setting `SOLANA_PROGRAM_IDS` in `.env`
or your shell (comma-separated program IDs). You can also enforce additional
filters (e.g., mint authorities) via `SOLANA_MINT_AUTHORITIES`.

The script:
    * Connects once to the Solana websocket (no paid API required)
    * Subscribes with `programSubscribe` using `jsonParsed` encoding
    * Watches for new `mint` accounts with zero supply (fresh tokens)
    * Prints each discovery (mint, authority, slot, links) in a small dashboard
    * Stops automatically after `TOKEN_DISCOVERY_LIMIT` tokens (default: 10)
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

import aiohttp
from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.text import Text


SOLANA_WS_URL = os.getenv(
    "SOLANA_WEBSOCKET_URL", "wss://api.mainnet-beta.solana.com"
)
SOLANA_HTTP_URL = os.getenv(
    "SOLANA_HTTP_URL", "https://api.mainnet-beta.solana.com"
)

DEFAULT_PROGRAM_IDS = [
    # Token-2022 program (used by many new coins & Pump.fun)
    "TokenzQdTmvw6purM5oEJg2NKXGHS6kEv26pL7ghm6",
    # Legacy SPL token program (backup in case launches use it)
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
]

DEFAULT_LIMIT = 10

console = Console()


def load_env_file() -> None:
    """Populate environment variables from local .env if present."""
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if key and key not in os.environ:
            os.environ[key] = value


def comma_env(name: str) -> List[str]:
    value = os.getenv(name, "")
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_program_ids() -> List[str]:
    ids = comma_env("SOLANA_PROGRAM_IDS")
    return ids or DEFAULT_PROGRAM_IDS


def parse_mint_authorities() -> Set[str]:
    return set(comma_env("SOLANA_MINT_AUTHORITIES"))


def parse_limit() -> int:
    limit_env = os.getenv("TOKEN_DISCOVERY_LIMIT")
    if not limit_env:
        return DEFAULT_LIMIT
    try:
        return max(1, int(limit_env))
    except ValueError:
        return DEFAULT_LIMIT


@dataclass
class TokenDiscovery:
    mint: str
    slot: int
    timestamp: Optional[int]
    mint_authority: Optional[str]
    freeze_authority: Optional[str]

    @property
    def pumpfun_link(self) -> str:
        return f"https://pump.fun/coin/{self.mint}"

    @property
    def dexscreener_link(self) -> str:
        return f"https://dexscreener.com/solana/{self.mint}"

    @property
    def created_at(self) -> str:
        if self.timestamp is None:
            return "unknown"
        dt = datetime.fromtimestamp(self.timestamp, tz=timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


class SolanaRealtimeMonitor:
    """Maintains the websocket connection and tracks new token mints."""

    def __init__(
        self,
        program_ids: Sequence[str],
        *,
        http_session: aiohttp.ClientSession,
        mint_authorities: Optional[Set[str]] = None,
    ) -> None:
        self.program_ids = list(program_ids)
        self.http_session = http_session
        self.mint_authorities = mint_authorities or set()
        self.seen_mints: Set[str] = set()

    async def subscribe(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        """Send programSubscribe requests for each target program."""
        for idx, program_id in enumerate(self.program_ids, start=1):
            payload = {
                "jsonrpc": "2.0",
                "id": idx,
                "method": "programSubscribe",
                "params": [
                    program_id,
                    {"encoding": "jsonParsed", "commitment": "confirmed"},
                ],
            }
            await ws.send_json(payload)
            await asyncio.sleep(0)  # yield control

    async def fetch_slot_time(self, slot: int) -> Optional[int]:
        """Resolve the block time for a slot via HTTP RPC."""
        payload = {
            "jsonrpc": "2.0",
            "id": slot,
            "method": "getBlockTime",
            "params": [slot],
        }
        try:
            async with self.http_session.post(
                SOLANA_HTTP_URL, json=payload
            ) as resp:
                data = await resp.json()
        except Exception:
            return None

        return data.get("result")

    async def extract_discovery(
        self, message: Dict[str, Any]
    ) -> Optional[TokenDiscovery]:
        """Parse a `programNotification` message into a TokenDiscovery."""
        if message.get("method") != "programNotification":
            return None

        params = message.get("params") or {}
        result = params.get("result") or {}
        value = result.get("value") or {}
        account = value.get("account") or {}
        data = account.get("data") or {}

        parsed = data.get("parsed")
        if not parsed:
            return None

        if parsed.get("type") != "mint":
            return None

        info = parsed.get("info") or {}
        supply_raw = info.get("supply")
        try:
            supply = int(supply_raw)
        except (TypeError, ValueError):
            supply = None

        # We only care about fresh mints (supply == 0)
        if supply not in (None, 0):
            return None

        mint_address = value.get("pubkey")
        if not isinstance(mint_address, str):
            return None

        if mint_address in self.seen_mints:
            return None

        mint_authority = info.get("mintAuthority")
        if self.mint_authorities and mint_authority not in self.mint_authorities:
            return None

        freeze_authority = info.get("freezeAuthority")
        slot = result.get("context", {}).get("slot")
        if not isinstance(slot, int):
            slot = -1

        timestamp = await self.fetch_slot_time(slot) if slot >= 0 else None
        self.seen_mints.add(mint_address)
        return TokenDiscovery(
            mint=mint_address,
            slot=slot,
            timestamp=timestamp,
            mint_authority=mint_authority,
            freeze_authority=freeze_authority,
        )


class Dashboard:
    """Handles Rich live updates for the token table."""

    def __init__(self) -> None:
        self.table = Table(
            "Index",
            "Mint",
            "Mint Authority",
            "Freeze Authority",
            "Slot",
            "Created",
            "Pump.fun",
            "DexScreener",
            show_header=True,
            header_style="bold cyan",
        )
        self.records: List[TokenDiscovery] = []

    def add(self, record: TokenDiscovery) -> None:
        self.records.append(record)
        self.table.add_row(
            str(len(self.records)),
            record.mint,
            record.mint_authority or "-",
            record.freeze_authority or "-",
            str(record.slot),
            record.created_at,
            record.pumpfun_link,
            record.dexscreener_link,
        )

    def render(self) -> Table:
        return self.table


async def run_monitor(limit: int) -> None:
    load_env_file()
    program_ids = parse_program_ids()
    mint_authorities = parse_mint_authorities()

    if not program_ids:
        console.print(
            "[red]No program IDs provided. "
            "Set SOLANA_PROGRAM_IDS or rely on defaults.[/red]"
        )
        return

    console.print(
        Text(
            f"Connecting to {SOLANA_WS_URL} (programs: {', '.join(program_ids)})",
            style="bold green",
        )
    )

    async with aiohttp.ClientSession() as http_session:
        monitor = SolanaRealtimeMonitor(
            program_ids, http_session=http_session, mint_authorities=mint_authorities
        )
        async with http_session.ws_connect(SOLANA_WS_URL) as ws:
            await monitor.subscribe(ws)
            dashboard = Dashboard()

            with Live(
                dashboard.render(), console=console, refresh_per_second=4
            ) as live:
                while len(dashboard.records) < limit:
                    msg = await ws.receive()
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        try:
                            payload = json.loads(msg.data)
                        except json.JSONDecodeError:
                            continue

                        discovery = await monitor.extract_discovery(payload)
                        if discovery:
                            dashboard.add(discovery)
                            live.update(dashboard.render())
                    elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR):
                        raise RuntimeError("Websocket closed unexpectedly.")

    console.print(
        Text(
            f"Captured {len(dashboard.records)} new mint accounts. Exiting.",
            style="bold cyan",
        )
    )


def main() -> None:
    load_env_file()
    limit = parse_limit()
    try:
        asyncio.run(run_monitor(limit))
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")


if __name__ == "__main__":
    main()
