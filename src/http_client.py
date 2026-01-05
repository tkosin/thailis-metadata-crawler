"""
HTTP Client with rate limiting and retry mechanism for TDC Crawler
"""
import time
import random
import requests
from typing import Optional, Dict, Any
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry as URLLib3Retry

from .logger import get_logger


class HTTPClient:
    """
    HTTP Client with rate limiting, retry mechanism, and session management
    """

    def __init__(self, config: dict):
        """
        Initialize HTTP Client

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.logger = get_logger()

        # Rate limiting configuration
        rate_config = config.get('rate_limit', {})
        self.min_delay = rate_config.get('min_delay', 2.0)
        self.max_delay = rate_config.get('max_delay', 3.0)
        self.last_request_time = 0

        # Retry configuration
        retry_config = config.get('retry', {})
        self.max_attempts = retry_config.get('max_attempts', 3)
        self.backoff_factor = retry_config.get('backoff_factor', 2.0)
        self.timeout = retry_config.get('timeout', 30)

        # HTTP configuration
        http_config = config.get('http', {})
        self.user_agent = http_config.get('user_agent', 'TDC-Metadata-Crawler/1.0')
        self.headers = http_config.get('headers', {})
        self.headers['User-Agent'] = self.user_agent

        # Create session with retry strategy
        self.session = self._create_session()

        self.logger.info("HTTP Client initialized")
        self.logger.debug(f"Rate limit: {self.min_delay}-{self.max_delay}s")
        self.logger.debug(f"Max retry attempts: {self.max_attempts}")

    def _create_session(self) -> requests.Session:
        """
        Create requests session with retry strategy

        Returns:
            Configured requests session
        """
        session = requests.Session()

        # Configure retry strategy for connection errors
        retry_strategy = URLLib3Retry(
            total=self.max_attempts,
            backoff_factor=self.backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"]
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        # Set default headers
        session.headers.update(self.headers)

        return session

    def _apply_rate_limit(self):
        """Apply rate limiting by sleeping if necessary"""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time

        # Random delay between min and max
        delay = random.uniform(self.min_delay, self.max_delay)

        if time_since_last_request < delay:
            sleep_time = delay - time_since_last_request
            self.logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f}s")
            time.sleep(sleep_time)

        self.last_request_time = time.time()

    def get(self, url: str, params: Optional[Dict[str, Any]] = None,
            **kwargs) -> Optional[requests.Response]:
        """
        Perform GET request with rate limiting and retry

        Args:
            url: URL to fetch
            params: Query parameters
            **kwargs: Additional arguments for requests.get

        Returns:
            Response object or None if all retries failed
        """
        # Apply rate limiting
        self._apply_rate_limit()

        for attempt in range(1, self.max_attempts + 1):
            try:
                self.logger.debug(f"GET {url} (attempt {attempt}/{self.max_attempts})")

                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.timeout,
                    **kwargs
                )

                # Check if response is successful
                response.raise_for_status()

                self.logger.debug(f"GET {url} - Success (Status: {response.status_code})")
                return response

            except requests.exceptions.HTTPError as e:
                self.logger.warning(f"HTTP Error on attempt {attempt}: {e}")
                if attempt == self.max_attempts:
                    self.logger.error(f"Failed after {self.max_attempts} attempts: {url}")
                    return None

            except requests.exceptions.ConnectionError as e:
                self.logger.warning(f"Connection Error on attempt {attempt}: {e}")
                if attempt == self.max_attempts:
                    self.logger.error(f"Failed after {self.max_attempts} attempts: {url}")
                    return None

            except requests.exceptions.Timeout as e:
                self.logger.warning(f"Timeout on attempt {attempt}: {e}")
                if attempt == self.max_attempts:
                    self.logger.error(f"Failed after {self.max_attempts} attempts: {url}")
                    return None

            except Exception as e:
                self.logger.error(f"Unexpected error on attempt {attempt}: {e}")
                if attempt == self.max_attempts:
                    return None

            # Exponential backoff before retry
            if attempt < self.max_attempts:
                backoff_time = self.backoff_factor ** attempt
                self.logger.debug(f"Backing off for {backoff_time}s before retry")
                time.sleep(backoff_time)

        return None

    def post(self, url: str, data: Optional[Dict[str, Any]] = None,
             json: Optional[Dict[str, Any]] = None, **kwargs) -> Optional[requests.Response]:
        """
        Perform POST request with rate limiting and retry

        Args:
            url: URL to post to
            data: Form data
            json: JSON data
            **kwargs: Additional arguments for requests.post

        Returns:
            Response object or None if all retries failed
        """
        # Apply rate limiting
        self._apply_rate_limit()

        for attempt in range(1, self.max_attempts + 1):
            try:
                self.logger.debug(f"POST {url} (attempt {attempt}/{self.max_attempts})")

                response = self.session.post(
                    url,
                    data=data,
                    json=json,
                    timeout=self.timeout,
                    **kwargs
                )

                response.raise_for_status()

                self.logger.debug(f"POST {url} - Success (Status: {response.status_code})")
                return response

            except requests.exceptions.RequestException as e:
                self.logger.warning(f"Request error on attempt {attempt}: {e}")
                if attempt == self.max_attempts:
                    self.logger.error(f"Failed after {self.max_attempts} attempts: {url}")
                    return None

            except Exception as e:
                self.logger.error(f"Unexpected error on attempt {attempt}: {e}")
                if attempt == self.max_attempts:
                    return None

            # Exponential backoff before retry
            if attempt < self.max_attempts:
                backoff_time = self.backoff_factor ** attempt
                self.logger.debug(f"Backing off for {backoff_time}s before retry")
                time.sleep(backoff_time)

        return None

    def close(self):
        """Close the session"""
        if self.session:
            self.session.close()
            self.logger.info("HTTP Client session closed")
