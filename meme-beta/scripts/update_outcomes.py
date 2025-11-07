# scripts/update_outcomes.py
# Update paper trading outcomes for recent signals
from core import analytics

def main():
    """
    Update outcomes (paper trading results) for signals from the last 12 hours.
    This calculates 5m, 15m, and 60m returns for each posted token.
    """
    print("Updating outcomes for signals from last 12 hours...")
    analytics.update_recent_outcomes(hours_back=12)
    print("✓ Outcomes updated.")
    print("Check the 'outcomes' table in freshbot.sqlite3 to see results.")

if __name__ == "__main__":
    main()
