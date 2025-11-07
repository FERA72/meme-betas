# birdeye/__init__.py
"""
Birdeye API Integration

Exports:
- BirdeyeClient: Main API client
- create_birdeye_client: Helper function to create client
"""

from .client import BirdeyeClient, create_birdeye_client

__all__ = ['BirdeyeClient', 'create_birdeye_client']
