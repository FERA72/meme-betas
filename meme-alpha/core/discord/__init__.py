# core/discord/__init__.py
"""
Discord notification module
Handles all Discord-related functionality
"""

from .formatter import format_number, format_usd
from .metadata import get_token_metadata
from .embed_builder import build_embed
from .notifier import post

__all__ = ['post', 'get_token_metadata', 'build_embed', 'format_number', 'format_usd']
