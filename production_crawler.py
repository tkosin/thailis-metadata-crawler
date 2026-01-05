#!/usr/bin/env python3
"""
Production TDC Crawler - Full scale with pagination support
Supports resume capability and detailed logging
"""
import yaml
import json
import os
from pathlib import Path
import signal
import sys
from bs4 import BeautifulSoup
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from src.logger import setup_logger
from src.browser_client import BrowserClient
from src.parser import MetadataParser
from src.state_manager import StateManager


class ProductionCrawler:
    """Full-scale production crawler with pagination support"""

    def __init__(self, config_path='config.yaml'):
        """Initialize crawler"""
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        self.logger = setup_logger(self.config)
        self.parser = MetadataParser(self.config)
        self.state = StateManager(self.config)

        self.base_url = self.config['base_url']
        self.output_dir = self.config['output']['metadata_dir']
        self.headless = self.config['crawler'].get('browser_headless', True)
        self.total_records = self.config['crawler'].get('total_records', 688479)

        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

        self.shutdown_requested = False
        self._setup_signal_handlers()

        self.logger.info("Production Crawler initialized")
        self.logger.info(f"Target: {self.total_records} records")

    def _setup_signal_handlers(self):
        """Setup signal handlers"""
        def signal_handler(signum, frame):
            self.logger.warning(f"Shutdown signal received, saving state...")
            self.shutdown_requested = True

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    def start(self, resume=False):
        """Start crawling"""
        self.logger.info("=" * 60)
        self.logger.info("Starting Production TDC Crawler")
        self.logger.info("=" * 60)

        if resume:
            self.logger.info("Resuming from previous state...")
            self.state.load_state()

        self.state.set_start_time()

        try:
            with BrowserClient(self.config, headless=self.headless) as browser:
                self._crawl_all_records(browser)

        except KeyboardInterrupt:
            self.logger.warning("Interrupted by user")
        except Exception as e:
            self.logger.error(f"Fatal error: {e}", exc_info=True)
        finally:
            self._cleanup()

    def _crawl_all_records(self, browser: BrowserClient):
        """Crawl all records using pagination"""
        self.logger.info("Starting full crawl with pagination...")

        # Load initial page ONCE
        base_browse_url = f"{self.base_url}BrowseDataTable.php?DocType=0"

        self.logger.info(f"Loading browse page: {base_browse_url}")
        html = browser.get(base_browse_url)
        if not html:
            self.logger.error("Failed to load initial page")
            return

        # Wait for DataTable to load
        if not browser.wait_for_datatable_load('browse-grid'):
            self.logger.error("DataTable did not load")
            return

        records_per_page = 10
        total_pages = (self.total_records + records_per_page - 1) // records_per_page

        self.logger.info(f"Estimated {total_pages} pages to crawl")

        current_page = 0
        records_processed = 0

        while records_processed < self.total_records and not self.shutdown_requested:
            current_page += 1

            self.logger.info(f"Processing page {current_page}/{total_pages}")

            # Get current page source
            html = browser.driver.page_source
            soup = BeautifulSoup(html, 'lxml')

            # Extract records from current page
            record_links = self._extract_record_links(soup)

            if not record_links:
                self.logger.warning(f"No records found on page {current_page}")
                break

            self.logger.info(f"Found {len(record_links)} records on page {current_page}")

            # Process each record on this page
            for idx, link in enumerate(record_links):
                if self.shutdown_requested:
                    break

                titleid = self._extract_titleid(link)
                if not titleid:
                    continue

                # Skip if already completed
                if self.state.should_skip(titleid):
                    self.logger.debug(f"Skipping completed: {titleid}")
                    records_processed += 1
                    continue

                # Process record
                self.logger.info(f"Processing {records_processed+1}/{self.total_records}: {titleid}")
                success = self._process_record(browser, link, titleid)

                if success:
                    self.state.mark_completed(titleid)
                else:
                    self.state.mark_failed(titleid, "Processing failed")

                records_processed += 1
                self.state.set_current_position(records_processed)

                # Save state periodically
                if records_processed % 100 == 0:
                    self.state.save_state()
                    stats = self.state.get_statistics()
                    self.logger.info(f"Progress: {stats['completed']}/{self.total_records} "
                                   f"({stats['progress_percentage']:.2f}%) - "
                                   f"Failed: {stats['failed']}")

                    if 'avg_time_per_record' in stats:
                        remaining_hours = (stats['estimated_remaining_seconds'] / 3600)
                        self.logger.info(f"Estimated time remaining: {remaining_hours:.1f} hours")

            # Navigate to next page (we're already back on browse page from browser.back())
            if records_processed < self.total_records and not self.shutdown_requested:
                self.logger.debug("Moving to next page")
                if not self._go_to_next_page(browser):
                    self.logger.error("Failed to navigate to next page")
                    break

        # Final save
        self.state.save_state(force=True)
        self.logger.info("Crawling completed or stopped!")

    def _extract_record_links(self, soup: BeautifulSoup) -> list:
        """Extract record links from page"""
        links = []
        for a in soup.find_all('a', href=True):
            href = a['href']
            if 'browse.php?option=show' in href and 'titleid=' in href:
                if href not in links:
                    links.append(href)
        return links

    def _extract_titleid(self, link: str) -> str:
        """Extract titleid from link"""
        import re
        match = re.search(r'titleid=(\d+)', link)
        return match.group(1) if match else None

    def _process_record(self, browser: BrowserClient, link: str, titleid: str, return_to_list: bool = True) -> bool:
        """Process a single record"""
        try:
            url = f"{self.base_url}{link}" if not link.startswith('http') else link

            html = browser.get(url)
            if not html:
                self.logger.error(f"Failed to fetch: {titleid}")
                return False

            metadata = self.parser.parse_record_detail(html, titleid, url)
            if not metadata:
                self.logger.error(f"Failed to parse: {titleid}")
                return False

            # Save JSON
            filename = f"{titleid.zfill(7)}.json"
            filepath = os.path.join(self.output_dir, filename)

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)

            # Go back to browse page to preserve DataTable state
            if return_to_list:
                browser.driver.back()
                time.sleep(1)

            return True

        except Exception as e:
            self.logger.error(f"Error processing {titleid}: {e}")
            return False

    def _go_to_next_page(self, browser: BrowserClient) -> bool:
        """Navigate to next page in DataTable"""
        try:
            # Wait a bit for the page to settle after coming back
            time.sleep(1)

            # Wait for DataTable pagination to be present
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC

            wait = WebDriverWait(browser.driver, 10)
            next_button_li = wait.until(
                EC.presence_of_element_located((By.ID, "browse-grid_next"))
            )

            # Check if disabled
            if "disabled" in next_button_li.get_attribute("class"):
                self.logger.info("Reached last page")
                return False

            # Find the <a> tag inside and click it
            next_link = next_button_li.find_element(By.TAG_NAME, "a")

            # Use JavaScript click to avoid any interception issues
            browser.driver.execute_script("arguments[0].click();", next_link)

            # Wait for Ajax to complete and DataTable to reload
            time.sleep(2)
            browser.wait_for_datatable_load('browse-grid')

            # Additional delay for rendering
            time.sleep(1)

            self.logger.info("Successfully moved to next page")
            return True

        except Exception as e:
            self.logger.error(f"Error navigating to next page: {e}")
            return False

    def _cleanup(self):
        """Cleanup and show stats"""
        self.logger.info("Cleaning up...")

        stats = self.state.get_statistics()
        self.logger.info("=" * 60)
        self.logger.info("Final Statistics:")
        self.logger.info(f"  Total Target: {self.total_records}")
        self.logger.info(f"  Completed: {stats['completed']}")
        self.logger.info(f"  Failed: {stats['failed']}")
        self.logger.info(f"  Remaining: {stats['remaining']}")
        self.logger.info(f"  Progress: {stats['progress_percentage']:.2f}%")

        if 'elapsed_seconds' in stats:
            elapsed_hours = stats['elapsed_seconds'] / 3600
            self.logger.info(f"  Time Elapsed: {elapsed_hours:.2f} hours")

        self.logger.info("=" * 60)
        self.logger.info("Crawler stopped. Resume with: python production_crawler.py --resume")


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description='Production TDC Crawler')
    parser.add_argument('--resume', action='store_true',
                       help='Resume from previous state')
    args = parser.parse_args()

    crawler = ProductionCrawler()
    crawler.start(resume=args.resume)


if __name__ == '__main__':
    main()
