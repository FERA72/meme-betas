"""
ML Logger for Beta.2

Appends ML-ready feature snapshots to a JSONL file so that Beta.3.1 can
ingest them via its ETL pipeline.
"""

import json
import time
import os
import logging
from typing import Dict, Any

from core import config as CFG

logger = logging.getLogger(__name__)


def _ensure_parent_dir(path: str) -> None:
    try:
        parent = os.path.dirname(os.path.abspath(path))
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)
    except Exception as e:
        logger.warning(f"Could not ensure directory for ML log file: {e}")


def log_ml_signal(
    features: Dict[str, Any],
    score: float,
    breakdown: Dict[str, Any],
    regime: str,
    safety_results: Dict[str, Any],
    risk_score: float,
    is_winner: bool,
    log_path: str = None,
) -> None:
    """Append a single ML record to JSONL if enabled.

    The record includes the original Beta.2 features plus a few derived fields
    that Beta.3.1 expects (e.g., `score`, `timestamp`, `regime`).
    """
    try:
        if not getattr(CFG, "ENABLE_ML_LOGGING", False):
            return

        out_file = log_path or getattr(CFG, "ML_LOG_FILE", "ml_features.jsonl")
        _ensure_parent_dir(out_file)

        # Build record
        record: Dict[str, Any] = {}
        record.update(features or {})

        # Required fields for Beta.3.1 ETL mapping
        record["timestamp"] = int(time.time())
        record["score"] = float(score or 0)
        record["regime"] = regime

        # Extra context (kept flexible)
        record["risk_score"] = float(risk_score or 0)
        record["is_winner"] = bool(is_winner)
        record["safety_results"] = safety_results or {}
        record["breakdown"] = breakdown or {}

        line = json.dumps(record, ensure_ascii=False)
        with open(out_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    except Exception as e:
        logger.warning(f"Failed to write ML log: {e}")

