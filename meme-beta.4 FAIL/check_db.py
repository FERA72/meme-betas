import asyncio
from db.integration import DatabaseIntegration

async def main():
    db = DatabaseIntegration()
    await db.connect()
    trades = await db.load_simulation_data(days=7)
    print('use_file_storage', db.use_file_storage)
    print('trade_count', len(trades))
    if trades:
        print('sample', trades[0])
    await db.close()

asyncio.run(main())
