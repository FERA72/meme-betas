"""
Live ingestion from Beta.2 into Beta.3.1 database.

This module tails Beta.2's JSONL ML log (ml_features.jsonl by default),
transforms new records, and loads them into the PostgreSQL database.

Usage (via CLI):
  python cli.py ingest_live --path "C:\\Users\\k\\projects\\meme-beta.2" --days 7 --spawn-beta2
"""

import os
import json
import time
import subprocess
from pathlib import Path
from typing import Iterator, List, Dict, Any, Optional

from dotenv import load_dotenv
import pandas as pd

from data_manager.etl import DataTransformer, DataLoader, run_etl


def find_log_file(beta2_root: Path) -> Optional[Path]:
    """Find Beta.2 ML JSONL log file under the given root.

    Prefers files named 'ml_features.jsonl', else any '*.jsonl'.
    Picks the most recently modified if multiple.
    """
    candidates: List[Path] = []
    try:
        preferred = list(beta2_root.rglob("ml_features.jsonl"))
        others = list(beta2_root.rglob("*.jsonl"))
        # Place preferred first
        seen = set()
        for p in preferred + others:
            sp = str(p)
            if p.exists() and sp not in seen:
                candidates.append(p)
                seen.add(sp)
    except Exception:
        # Fallback to non-recursive search
        candidates = list(beta2_root.glob("*.jsonl"))

    if not candidates:
        return None

    # Choose most recently modified
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


class LogFollower:
    """Follow a JSONL file and yield new lines as dicts."""

    def __init__(self, file_path: Path, state_dir: Path, from_start: bool = False) -> None:
        self.file_path = file_path
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        # State keyed by filename
        safe_name = file_path.name.replace(os.sep, "_")
        self.offset_file = self.state_dir / f"{safe_name}.offset"
        self.from_start = from_start
        self._last_inode = None

    def _load_offset(self) -> int:
        if self.from_start:
            return 0
        try:
            if self.offset_file.exists():
                txt = self.offset_file.read_text().strip()
                return int(txt) if txt else 0
        except Exception:
            pass
        # Default to end-of-file to avoid reprocessing entire history
        try:
            return self.file_path.stat().st_size
        except Exception:
            return 0

    def _save_offset(self, offset: int) -> None:
        try:
            self.offset_file.write_text(str(offset))
        except Exception:
            pass

    def _file_inode(self) -> Optional[int]:
        try:
            st = self.file_path.stat()
            return getattr(st, "st_ino", None)
        except Exception:
            return None

    def follow(self, poll_interval: float = 2.0) -> Iterator[Dict[str, Any]]:
        """Yield parsed records appended to the JSONL file."""
        offset = self._load_offset()
        self._last_inode = self._file_inode()

        while True:
            try:
                # Detect rotation/truncation
                inode = self._file_inode()
                size = self.file_path.stat().st_size
                if inode != self._last_inode or size < offset:
                    offset = 0
                    self._last_inode = inode

                with self.file_path.open("r", encoding="utf-8", errors="ignore") as f:
                    f.seek(offset)
                    for line in f:
                        offset = f.tell()
                        if not line.strip():
                            continue
                        try:
                            yield json.loads(line)
                        except Exception:
                            # Skip invalid lines
                            continue
                self._save_offset(offset)
            except FileNotFoundError:
                # Wait for file to appear
                pass
            except Exception:
                # Non-fatal, keep trying
                pass
            time.sleep(poll_interval)


def start_ingestion(
    beta2_path: str,
    days: int = 7,
    batch_size: int = 100,
    poll_interval: float = 2.0,
    from_start: bool = False,
    spawn_beta2: bool = False,
) -> None:
    """Bootstrap historical import then follow Beta.2 logs live."""
    load_dotenv()

    beta2_root = Path(beta2_path)
    if not beta2_root.exists():
        env_path = os.getenv("BETA2_DATA_PATH")
        if env_path and Path(env_path).exists():
            beta2_root = Path(env_path)
            print(f"⚠️  Provided path not found. Using BETA2_DATA_PATH: {env_path}")
        else:
            raise FileNotFoundError(f"Beta.2 path not found: {beta2_path}")

    # Optionally start Beta.2 runner
    beta2_proc = None
    try:
        if spawn_beta2:
            runner = beta2_root / "runner.py"
            if runner.exists():
                print(f"▶️  Launching Beta.2 runner: {runner}")
                beta2_proc = subprocess.Popen([
                    os.getenv("PYTHON", os.getenv("VIRTUAL_ENV_PY", "python")),
                    str(runner)
                ], cwd=str(beta2_root))
            else:
                print(f"⚠️  runner.py not found at {runner}; skipping spawn")

        # Historical backfill
        print("\n[Bootstrap] Running initial ETL backfill...")
        run_etl(str(beta2_root), days=days)

        # Live follow
        log_file = find_log_file(beta2_root)
        if not log_file:
            raise FileNotFoundError(
                f"No JSONL logs found under {beta2_root}. Run Beta.2 or seed logs."
            )

        print(f"[Follow] Tracking log file: {log_file}")
        follower = LogFollower(log_file, state_dir=Path("state"), from_start=from_start)
        transformer = DataTransformer()
        loader = DataLoader()

        buffer: List[Dict[str, Any]] = []
        last_flush = time.time()

        for rec in follower.follow(poll_interval=poll_interval):
            buffer.append(rec)
            now = time.time()
            if len(buffer) >= batch_size or (now - last_flush) >= poll_interval:
                try:
                    df = transformer.transform_coins(buffer)
                    df = transformer.derive_additional_features(df)
                    # Load
                    loader.load_coins(df)
                    loader.load_features(df)
                except Exception as e:
                    print(f"⚠️  Ingestion batch failed: {e}")
                finally:
                    buffer.clear()
                    last_flush = now

    finally:
        if beta2_proc is not None:
            try:
                beta2_proc.terminate()
            except Exception:
                pass

