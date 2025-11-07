"""
Solscan Token Dashboard
=======================

Fetches the latest tokens from the Solscan Pro API and renders them in a
one-shot Rich dashboard. The program exits after printing up to the requested
number of tokens to avoid burning through the API rate limits.
"""

import asyncio
import json
import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import aiohttp
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


console = Console()

DEFAULT_BASE_URL = "https://pro-api.solscan.io/v2.0"
DEFAULT_PAGE_SIZE = 10


def load_env_file() -> None:
    """Populate os.environ with values from a local .env file if present."""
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
        if key and value and key not in os.environ:
            os.environ[key] = value


class SolscanClient:
    """Minimal async client for the Solscan Pro API."""

    def __init__(
        self,
        api_token: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout_seconds: int = 20,
    ) -> None:
        if not api_token:
            raise ValueError("Solscan API token is required.")

        self._base_url = base_url.rstrip("/")
        self._session: Optional[aiohttp.ClientSession] = None
        self._token = api_token
        self._timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    async def __aenter__(self) -> "SolscanClient":
        headers = {
            "token": self._token,
            "Accept": "application/json",
            # Set a UA so Cloudflare is less likely to block us.
            "User-Agent": "meme-beta-solscan/1.0 (+https://github.com)",
        }
        self._session = aiohttp.ClientSession(headers=headers, timeout=self._timeout)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # type: ignore[override]
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def fetch_latest_tokens(
        self, *, page: int = 1, page_size: int = DEFAULT_PAGE_SIZE
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Fetch the latest tokens from /token/list."""
        data = await self._request(
            "GET", "/token/list", params={"page": page, "page_size": page_size}
        )

        tokens: Any = (
            data.get("data")
            or data.get("content")
            or data.get("items")
            or data.get("result")
            or data.get("rows")
        )

        if not isinstance(tokens, list):
            raise RuntimeError(
                "Unexpected token/list response structure: unable to locate token array."
            )

        return tokens, data

    async def _request(
        self, method: str, endpoint: str, **kwargs: Any
    ) -> Dict[str, Any]:
        if self._session is None:
            raise RuntimeError("SolscanClient session is not initialised.")

        url = f"{self._base_url}{endpoint}"
        async with self._session.request(method, url, **kwargs) as resp:
            text = await resp.text()
            if resp.status == 401:
                raise PermissionError(
                    "Solscan API returned 401 Unauthorized. "
                    "Ensure the provided token has access to the Pro endpoints."
                )
            if resp.status == 429:
                raise RuntimeError(
                    "Solscan API rate limit hit (429). Try reducing page_size or waiting."
                )
            if resp.status >= 400:
                raise RuntimeError(
                    f"Solscan API error {resp.status} for {endpoint}: {text[:200]}"
                )

            try:
                return await resp.json()
            except aiohttp.ContentTypeError:
                try:
                    return json.loads(text)
                except json.JSONDecodeError as json_err:
                    raise RuntimeError(
                        f"Unable to parse Solscan response as JSON: {text[:200]}"
                    ) from json_err


def render_overview(metadata: Dict[str, Any]) -> None:
    """Render metadata about the fetch (page info, totals, etc.)."""
    table = Table(show_header=False, box=None, expand=False)
    for key in ("page", "page_size", "total", "total_page", "total_count"):
        if key in metadata:
            table.add_row(Text(key, style="bold cyan"), Text(str(metadata[key])))
    if table.row_count:
        console.print(Panel(table, title="Solscan Token List Metadata", border_style="cyan"))


def serialize_value(value: Any) -> str:
    """Convert nested values to a JSON string; primitives to str."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
    if value is None:
        return "null"
    return str(value)


def render_token(title: str, token_data: Dict[str, Any]) -> None:
    """Render a single token entry as a Rich Panel."""
    table = Table("Field", "Value", show_header=True, header_style="bold magenta")
    for key, value in token_data.items():
        table.add_row(key, serialize_value(value))

    panel_title = Text(title, style="bold green")
    console.print(Panel(table, title=panel_title, border_style="green"))


async def run_dashboard(limit: int) -> None:
    load_env_file()

    api_token = (
        os.getenv("SOLSCAN_API_TOKEN")
        or os.getenv("SOLSCAN_API_KEY")
        or os.getenv("SOLSCAN_TOKEN")
    )
    if not api_token:
        console.print(
            "[red]Missing SOLSCAN_API_TOKEN. Set it in your environment or .env file.[/red]"
        )
        return

    base_url = os.getenv("SOLSCAN_API_BASE_URL", DEFAULT_BASE_URL)

    try:
        async with SolscanClient(api_token, base_url=base_url) as client:
            tokens, raw_response = await client.fetch_latest_tokens(page_size=limit)
    except PermissionError as auth_error:
        console.print(f"[bold red]Authorization error:[/bold red] {auth_error}")
        return
    except Exception as exc:  # pylint: disable=broad-except
        console.print(f"[bold red]Failed to fetch tokens:[/bold red] {exc}")
        return

    metadata = {
        key: raw_response[key]
        for key in ("page", "page_size", "total", "total_page", "total_count")
        if key in raw_response
    }
    render_overview(metadata)

    if not tokens:
        console.print("[yellow]No tokens returned by Solscan.[/yellow]")
        return

    for index, token_data in enumerate(tokens, start=1):
        title_parts: List[str] = [f"Token #{index}"]
        for possible_key in ("symbol", "name", "token_name", "tokenSymbol", "tokenName"):
            if possible_key in token_data:
                title_parts.append(str(token_data[possible_key]))
                break
        render_token(" - ".join(title_parts), token_data)

    console.print(
        Text(
            f"Displayed {min(len(tokens), limit)} tokens from Solscan. Exiting.",
            style="bold cyan",
        )
    )


def main() -> None:
    limit_env = os.getenv("SOLSCAN_TOKEN_LIMIT")
    limit = DEFAULT_PAGE_SIZE
    if limit_env:
        try:
            limit = max(1, min(int(limit_env), 100))
        except ValueError:
            pass

    try:
        asyncio.run(run_dashboard(limit))
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")


if __name__ == "__main__":
    main()
