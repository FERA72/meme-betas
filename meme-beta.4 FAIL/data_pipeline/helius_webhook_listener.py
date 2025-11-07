# data_pipeline/helius_webhook_listener.py
"""
Helius Webhook Listener - Real-time Mint Detection

This listens for TOKEN_MINT events from Helius webhooks.
When a new token is created on Solana, Helius sends us a webhook immediately.

How Helius Webhooks Work:
1. You configure webhooks in Helius dashboard
2. Subscribe to TOKEN_MINT events
3. Helius sends POST requests to your endpoint when events occur
4. We parse the event and extract mint address + metadata
"""

import logging
import asyncio
from aiohttp import web
from typing import Callable, Dict, Optional
from datetime import datetime, timezone

# Setup logging with comments explaining what we're logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class HeliusWebhookListener:
    """
    Listens for Helius webhook events about new token mints.
    
    This is how we catch tokens IMMEDIATELY when they're created,
    instead of waiting for them to show up on trending lists (which is too late!)
    """
    
    def __init__(
        self,
        port: int = 8080,  # Port to listen on - REPLACE_ME if you want different port
        webhook_path: str = "/webhook/mint",  # URL path - REPLACE_ME if needed
        on_mint_callback: Optional[Callable] = None  # Function to call when mint detected
    ):
        """
        Initialize the webhook listener.
        
        Args:
            port: Port number to listen on (default 8080)
            webhook_path: URL path to listen on (default "/webhook/mint")
            on_mint_callback: Async function to call when mint detected
                             Should accept: (mint_address, metadata_dict)
        """
        self.port = port
        self.webhook_path = webhook_path
        self.on_mint_callback = on_mint_callback
        
        # Create web application (aiohttp web server)
        self.app = web.Application()
        
        # Register webhook endpoint
        # When Helius POSTs to this path, call our handler
        self.app.router.add_post(webhook_path, self._handle_webhook)
        
        # Track stats
        self.total_webhooks_received = 0
        self.total_mints_processed = 0
        self.start_time = None
        
        logger.info(f"🎣 Webhook listener initialized on port {port}{webhook_path}")
    
    async def _handle_webhook(self, request: web.Request) -> web.Response:
        """
        Handle incoming webhook from Helius.
        
        This function is called every time Helius sends us a webhook.
        
        Args:
            request: HTTP request from Helius containing event data
            
        Returns:
            HTTP response (200 OK or error)
        """
        self.total_webhooks_received += 1
        
        try:
            # Parse JSON payload from Helius
            payload = await request.json()
            
            # IMPORTANT: Log the FULL payload to see what we're getting
            logger.info(f"📥 WEBHOOK RECEIVED!")
            logger.info(f"   Payload keys: {list(payload.keys())}")
            logger.info(f"   Full payload: {payload}")
            
            # Extract mint events from payload
            # Helius can send multiple events in one webhook
            events = payload.get('events', [])
            
            for event in events:
                # Check if this is a TOKEN_MINT event
                event_type = event.get('type', '')
                
                if event_type == 'TOKEN_MINT':
                    # Extract mint address and metadata
                    await self._process_mint_event(event)
            
            # Return success response to Helius
            return web.Response(
                status=200,
                text='OK'
            )
        
        except Exception as e:
            # Log error but don't crash
            logger.error(f"❌ Error handling webhook: {e}")
            
            # Return error response
            return web.Response(
                status=500,
                text=f'Error: {str(e)}'
            )
    
    async def _process_mint_event(self, event: Dict):
        """
        Process a single TOKEN_MINT event.
        
        This extracts the mint address and token metadata,
        then calls your callback function to handle it.
        
        Args:
            event: Event dictionary from Helius webhook
        """
        try:
            # Extract mint address
            # This is the unique address of the newly created token
            mint_address = event.get('mint', '')
            
            if not mint_address:
                logger.warning("⚠️  Mint event missing mint address")
                return
            
            # Extract token metadata
            metadata = {
                'mint': mint_address,
                'timestamp': event.get('timestamp', datetime.now(timezone.utc).isoformat()),
                'signature': event.get('signature', ''),  # Transaction signature
                'slot': event.get('slot', 0),  # Block slot
                
                # Token details (if available in webhook)
                'decimals': event.get('decimals'),
                'supply': event.get('supply'),
                'symbol': event.get('symbol'),
                'name': event.get('name'),
                
                # Authority info
                'mint_authority': event.get('mintAuthority'),
                'freeze_authority': event.get('freezeAuthority'),
                
                # Deployer wallet
                'deployer': event.get('payer'),
            }
            
            logger.info(f"🪙 New mint detected: {mint_address[:8]}...")
            
            # Call the callback function if provided
            if self.on_mint_callback:
                # Run callback asynchronously
                await self.on_mint_callback(mint_address, metadata)
            
            self.total_mints_processed += 1
        
        except Exception as e:
            logger.error(f"❌ Error processing mint event: {e}")
    
    async def start(self):
        """
        Start the webhook listener.
        
        This starts the HTTP server and begins listening for webhooks.
        Runs forever until stopped.
        """
        self.start_time = datetime.now(timezone.utc)
        
        logger.info(f"🚀 Starting webhook listener on port {self.port}")
        logger.info(f"📍 Listening for webhooks at: http://localhost:{self.port}{self.webhook_path}")
        logger.info("⏳ Waiting for Helius webhooks...")
        
        # Create and run web server
        runner = web.AppRunner(self.app)
        await runner.setup()
        
        site = web.TCPSite(runner, '0.0.0.0', self.port)
        await site.start()
        
        # Log info message
        logger.info("✅ Webhook listener started successfully!")
        logger.info("💡 Make sure to configure Helius webhooks to point to this URL")
        
        # Run forever
        # The server will keep running and handle webhooks as they come in
        try:
            while True:
                await asyncio.sleep(3600)  # Sleep 1 hour, wake up, repeat
                
                # Log stats every hour
                self._log_stats()
        
        except asyncio.CancelledError:
            logger.info("🛑 Webhook listener stopped")
        finally:
            await runner.cleanup()
    
    def _log_stats(self):
        """
        Log statistics about webhooks received.
        
        This helps you monitor if the system is working correctly.
        """
        if self.start_time:
            uptime = datetime.now(timezone.utc) - self.start_time
            hours = uptime.total_seconds() / 3600
            
            logger.info("=" * 60)
            logger.info("📊 WEBHOOK LISTENER STATS")
            logger.info(f"   Uptime: {hours:.1f} hours")
            logger.info(f"   Webhooks received: {self.total_webhooks_received}")
            logger.info(f"   Mints processed: {self.total_mints_processed}")
            logger.info(f"   Rate: {self.total_mints_processed / hours:.1f} mints/hour")
            logger.info("=" * 60)
    
    def stop(self):
        """
        Stop the webhook listener gracefully.
        """
        logger.info("🛑 Stopping webhook listener...")
        # Log final stats
        self._log_stats()


# Example usage
async def example_mint_callback(mint_address: str, metadata: Dict):
    """
    Example callback function that gets called when a mint is detected.
    
    REPLACE_ME with your actual handler function that:
    - Saves mint to database
    - Starts monitoring for liquidity pool
    - Whatever else you need to do
    
    Args:
        mint_address: The new token's mint address
        metadata: Dictionary of token metadata
    """
    print(f"🪙 Mint detected: {mint_address}")
    print(f"   Deployer: {metadata.get('deployer', 'unknown')}")
    print(f"   Symbol: {metadata.get('symbol', 'unknown')}")
    print(f"   Timestamp: {metadata.get('timestamp')}")


async def main():
    """
    Example of how to run the webhook listener.
    
    In your actual system, you'll integrate this with TokenMonitor.
    """
    # Create listener with callback
    listener = HeliusWebhookListener(
        port=8080,  # REPLACE_ME with your desired port
        webhook_path="/webhook/mint",  # REPLACE_ME if needed
        on_mint_callback=example_mint_callback  # REPLACE_ME with your callback
    )
    
    # Start listening
    await listener.start()


if __name__ == "__main__":
    # Run the listener
    asyncio.run(main())
