# DELETED_SCANNER_FILES.md

# Old Scanner Files - DELETED

The following files have been deleted as they are replaced by the new real-time pipeline:

## Deleted from scanner/
- ❌ active_scanner.py
- ❌ birdeye_scanner.py  
- ❌ integrated_scanner.py
- ❌ pumpfun_scanner.py
- ❌ unified_scanner.py

## Why Deleted?

These old scanners had a fundamental flaw:
- They polled TRENDING LISTS (Birdeye/Dexscreener)
- By the time tokens appeared on trending lists, they were already pumping
- This meant we were ALWAYS LATE to the party

## What Replaced Them?

**data_pipeline/** - A complete real-time system:

1. **helius_webhook_listener.py** - Catches tokens at MINT TIME (seconds after creation)
2. **token_monitor.py** - Monitors for first liquidity pool  
3. **safety_pregate.py** - Fast pre-checks to filter rugs
4. **feature_extractor.py** - Extracts 30+ features
5. **realtime_pipeline.py** - Orchestrates everything

## Speed Comparison

| Metric | Old Scanners | New Pipeline |
|--------|-------------|--------------|
| Detection Time | 5-30 minutes | 5-30 seconds |
| Entry Point | Already trending | Fresh mint |
| Price Quality | Late (worse) | Early (best) |
| Real-time | No (polling) | Yes (webhooks) |

## To Use New System

Run:
```bash
python run_realtime_pipeline.py
```

See **NEW_PIPELINE_README.md** for complete documentation.
