"""
Browser automation client using Selenium for TDC Crawler
"""
import time
import random
from typing import Optional, Dict, Any
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

from .logger import get_logger


class BrowserClient:
    """
    Browser automation client using Selenium with rate limiting
    """

    def __init__(self, config: dict, headless: bool = True):
        """
        Initialize browser client

        Args:
            config: Configuration dictionary
            headless: Run browser in headless mode (default: True)
        """
        self.config = config
        self.logger = get_logger()
        self.headless = headless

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

        # Initialize browser
        self.driver = None
        self._init_browser()

        self.logger.info(f"Browser Client initialized (headless={headless})")

    def _init_browser(self):
        """Initialize Chrome browser with appropriate options"""
        try:
            chrome_options = Options()

            if self.headless:
                chrome_options.add_argument('--headless=new')

            # Performance and stability options
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')

            # Set user agent
            user_agent = self.config.get('http', {}).get('user_agent',
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36')
            chrome_options.add_argument(f'user-agent={user_agent}')

            # Disable automation flags
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)

            # Set page load strategy
            chrome_options.page_load_strategy = 'normal'

            # Initialize driver with webdriver-manager
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)

            # Set timeouts
            self.driver.set_page_load_timeout(self.timeout)
            self.driver.implicitly_wait(5)

            self.logger.info("Chrome browser initialized successfully")

        except Exception as e:
            self.logger.error(f"Failed to initialize browser: {e}")
            raise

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

    def get(self, url: str, wait_for_element: Optional[str] = None) -> Optional[str]:
        """
        Navigate to URL and get page source

        Args:
            url: URL to navigate to
            wait_for_element: Optional CSS selector to wait for before returning

        Returns:
            Page source HTML or None if failed
        """
        # Apply rate limiting
        self._apply_rate_limit()

        for attempt in range(1, self.max_attempts + 1):
            try:
                self.logger.debug(f"GET {url} (attempt {attempt}/{self.max_attempts})")

                # Navigate to URL
                self.driver.get(url)

                # Wait for specific element if specified
                if wait_for_element:
                    wait = WebDriverWait(self.driver, self.timeout)
                    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, wait_for_element)))

                # Give page time to fully render
                time.sleep(1)

                # Get page source
                page_source = self.driver.page_source

                self.logger.debug(f"GET {url} - Success (length: {len(page_source)})")
                return page_source

            except TimeoutException:
                self.logger.warning(f"Timeout on attempt {attempt}: {url}")
                if attempt == self.max_attempts:
                    self.logger.error(f"Failed after {self.max_attempts} attempts: {url}")
                    return None

            except WebDriverException as e:
                self.logger.warning(f"WebDriver error on attempt {attempt}: {e}")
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

    def wait_for_datatable_load(self, table_id: str = "ListOfSearchResult", timeout: int = 30) -> bool:
        """
        Wait for DataTables to finish loading

        Args:
            table_id: ID of the DataTables element
            timeout: Maximum time to wait

        Returns:
            True if loaded, False otherwise
        """
        try:
            # Wait for processing indicator to disappear
            wait = WebDriverWait(self.driver, timeout)

            # Wait for table to be present
            wait.until(EC.presence_of_element_located((By.ID, table_id)))

            # Wait for processing indicator to disappear (if present)
            try:
                processing = self.driver.find_element(By.CLASS_NAME, "dataTables_processing")
                wait.until(EC.invisibility_of_element(processing))
            except:
                pass  # No processing indicator found

            # Additional wait for rows to appear
            time.sleep(2)

            self.logger.debug(f"DataTable {table_id} loaded successfully")
            return True

        except TimeoutException:
            self.logger.warning(f"Timeout waiting for DataTable {table_id}")
            return False
        except Exception as e:
            self.logger.error(f"Error waiting for DataTable: {e}")
            return False

    def execute_script(self, script: str) -> Any:
        """
        Execute JavaScript in the browser

        Args:
            script: JavaScript code to execute

        Returns:
            Result of the script execution
        """
        try:
            return self.driver.execute_script(script)
        except Exception as e:
            self.logger.error(f"Error executing script: {e}")
            return None

    def get_datatable_data(self, table_id: str = "ListOfSearchResult") -> Optional[list]:
        """
        Extract data from DataTables using JavaScript

        Args:
            table_id: ID of the DataTables element

        Returns:
            List of row data or None
        """
        try:
            script = f"""
            var table = $('#{table_id}').DataTable();
            return table.rows().data().toArray();
            """
            data = self.execute_script(script)
            self.logger.debug(f"Extracted {len(data) if data else 0} rows from DataTable")
            return data
        except Exception as e:
            self.logger.error(f"Error getting DataTable data: {e}")
            return None

    def close(self):
        """Close the browser"""
        if self.driver:
            try:
                self.driver.quit()
                self.logger.info("Browser closed")
            except Exception as e:
                self.logger.error(f"Error closing browser: {e}")

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()
