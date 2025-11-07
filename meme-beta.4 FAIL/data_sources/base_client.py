# data_sources/base_client.py
"""
BASE API CLIENT - FIXED FOR CLOUDFLARE
Now includes proper headers to avoid Cloudflare blocks
"""

import aiohttp
import asyncio
import logging
from typing import Dict, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class BaseAPIClient:
    """
    Base class for all API clients - WITH CLOUDFLARE BYPASS
    
    What changed:
    - Better user agent (looks like real browser)
    - More realistic headers
    - Handles Cloudflare better
    """
    
    def __init__(
        self,
        base_url: str,
        headers: Optional[Dict[str, str]] = None,
        requests_per_minute: int = 60
    ):
        """
        Initialize the base client
        
        Args:
            base_url: The base URL for all API requests
            headers: Optional headers to include in all requests
            requests_per_minute: Max requests per minute (default 60)
        """
        self.base_url = base_url
        
        # Default headers that look like a real browser (IMPORTANT FOR CLOUDFLARE)
        default_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "cross-site",
        }
        
        # Merge with provided headers (provided headers override defaults)
        if headers:
            default_headers.update(headers)
        
        self.headers = default_headers
        self.requests_per_minute = requests_per_minute
        
        # This will hold our HTTP session
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Track request times for rate limiting
        self.request_times = []
        
        logger.info(f"Initialized {self.__class__.__name__} with base_url={base_url}")
    
    async def get_session(self) -> aiohttp.ClientSession:
        """Get or create the HTTP session"""
        if self.session is None or self.session.closed:
            # Create session with timeout and headers
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(
                headers=self.headers,
                timeout=timeout
            )
            logger.debug("Created new HTTP session")
        
        return self.session
    
    async def close(self):
        """Close the HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed HTTP session")
    
    async def _check_rate_limit(self):
        """Check if we're within rate limits"""
        now = datetime.now().timestamp()
        
        # Remove requests older than 60 seconds
        self.request_times = [t for t in self.request_times if now - t < 60]
        
        # Check if we're at the limit
        if len(self.request_times) >= self.requests_per_minute:
            # Calculate how long to wait
            oldest_request = self.request_times[0]
            wait_time = 60 - (now - oldest_request) + 0.5  # Add buffer
            
            if wait_time > 0:
                logger.warning(f"Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
                now = datetime.now().timestamp()
        
        # Add this request to tracking
        self.request_times.append(now)
    
    async def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None,
        timeout: int = 15  # Increased timeout
    ) -> Optional[Dict]:
        """Make an HTTP request with error handling"""
        # Check rate limit before making request
        await self._check_rate_limit()
        
        # Get session
        session = await self.get_session()
        
        # Build full URL
        url = f"{self.base_url}{endpoint}"
        
        try:
            # Make the request
            if method.upper() == "GET":
                async with session.get(url, params=params, timeout=timeout) as response:
                    return await self._handle_response(response)
            
            elif method.upper() == "POST":
                async with session.post(url, json=json_data, timeout=timeout) as response:
                    return await self._handle_response(response)
            
            else:
                logger.error(f"Unsupported HTTP method: {method}")
                return None
        
        except asyncio.TimeoutError:
            logger.warning(f"Request timeout: {url}")
            return None
        
        except Exception as e:
            logger.warning(f"Request failed: {url} - {str(e)[:100]}")
            return None
    
    async def _handle_response(self, response: aiohttp.ClientResponse) -> Optional[Dict]:
        """Handle HTTP response"""
        # Check status code
        if response.status == 200:
            # Success! Parse JSON
            try:
                data = await response.json()
                return data
            except Exception as e:
                logger.warning(f"Failed to parse JSON: {e}")
                return None
        
        elif response.status == 403:
            # Cloudflare block
            logger.warning(f"Cloudflare blocked request to {response.url.host}")
            return None
        
        elif response.status == 429:
            # Rate limit error
            logger.warning("Rate limit exceeded (HTTP 429)")
            return None
        
        elif response.status == 404:
            # Not found
            logger.debug(f"Resource not found (HTTP 404): {response.url}")
            return None
        
        elif response.status >= 500:
            # Server error
            logger.warning(f"Server error {response.status}: {response.url.host}")
            return None
        
        else:
            # Other error
            logger.warning(f"HTTP {response.status}: {response.url}")
            return None
    
    async def get(
        self,
        endpoint: str,
        params: Optional[Dict] = None,
        timeout: int = 15
    ) -> Optional[Dict]:
        """Make a GET request (shortcut method)"""
        return await self._request("GET", endpoint, params=params, timeout=timeout)
    
    async def post(
        self,
        endpoint: str,
        json_data: Optional[Dict] = None,
        timeout: int = 15
    ) -> Optional[Dict]:
        """Make a POST request (shortcut method)"""
        return await self._request("POST", endpoint, json_data=json_data, timeout=timeout)
