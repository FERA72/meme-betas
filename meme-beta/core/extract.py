# core/extract.py
# Helper to extract all token mints from a transaction
def mints_from_tx(tx):
    """
    Return *all* SPL mint addresses seen in postTokenBalances for a transaction.
    This is broader than extract_new_mints - it gets every token mentioned in the tx.
    We use this to catch pools that reference recently created tokens.
    """
    out = set()
    if not tx:
        return out
    
    # Get all token balances after the transaction
    post = tx.get("meta", {}).get("postTokenBalances") or []
    
    # Collect all unique mint addresses
    for b in post:
        mint = b.get("mint")
        if mint:
            out.add(mint)
    
    return out
