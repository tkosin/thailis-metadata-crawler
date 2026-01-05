#!/usr/bin/env python3
"""
Simple TDC Crawler using Selenium - Ready to use version
"""
import yaml
import json
import os
from pathlib import Path
import signal
import sys
from bs4 import BeautifulSoup

from src.logger import setup_logger
from src.browser_client import BrowserClient
from src.parser import MetadataParser
from src.state_manager import StateManager


class SimpleCrawler:
    """Simple crawler for TDC using browser automation"""

    def __init__(self, config_path='config.yaml'):
        """Initialize crawler"""
        # Load config
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        # Setup logger
        self.logger = setup_logger(self.config)

        # Initialize components
        self.parser = MetadataParser(self.config)
        self.state = StateManager(self.config)

        # Config
        self.base_url = self.config['base_url']
        self.output_dir = self.config['output']['metadata_dir']
        self.test_limit = self.config['crawler'].get('test_limit')
        self.headless = self.config['crawler'].get('browser_headless', True)

        # Create output directory
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

        # Track shutdown
        self.shutdown_requested = False
        self._setup_signal_handlers()

        self.logger.info("Simple Crawler initialized")

    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            self.logger.warning(f"Received signal {signum}, shutting down...")
            self.shutdown_requested = True

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    def start(self, resume=False):
        """Start crawling"""
        self.logger.info("=" * 60)
        self.logger.info("Starting TDC Simple Crawler")
        self.logger.info("=" * 60)

        # Load state if resuming
        if resume:
            self.logger.info("Resuming from previous state...")
            self.state.load_state()

        self.state.set_start_time()

        try:
            # Initialize browser
            with BrowserClient(self.config, headless=self.headless) as browser:
                self._crawl_via_browse_page(browser)

        except KeyboardInterrupt:
            self.logger.warning("Interrupted by user")
        except Exception as e:
            self.logger.error(f"Fatal error: {e}", exc_info=True)
        finally:
            self._cleanup()

    def _crawl_via_browse_page(self, browser: BrowserClient):
        """Crawl records by iterating through browse page"""
        self.logger.info("Using browse page iteration method")

        # Load browse page
        url = f"{self.base_url}BrowseDataTable.php?DocType=0"
        self.logger.info(f"Loading browse page: {url}")

        html = browser.get(url)
        if not html:
            self.logger.error("Failed to load browse page")
            return

        # Wait for DataTable to load
        if not browser.wait_for_datatable_load('browse-grid'):
            self.logger.error("DataTable did not load")
            return

        # Get page source after DataTable loads
        html = browser.driver.page_source

        # Parse to get record links
        soup = BeautifulSoup(html, 'lxml')
        record_links = self._extract_record_links(soup)

        if not record_links:
            self.logger.error("No record links found")
            return

        self.logger.info(f"Found {len(record_links)} records on first page")

        # Determine how many to process
        if self.test_limit:
            total_to_process = min(self.test_limit, len(record_links))
            self.logger.info(f"TEST MODE: Processing {total_to_process} records")
        else:
            total_to_process = len(record_links)

        # Process each record
        for idx, link in enumerate(record_links[:total_to_process]):
            if self.shutdown_requested:
                break

            # Extract titleid
            titleid = self._extract_titleid(link)
            if not titleid:
                continue

            # Skip if already completed
            if self.state.should_skip(titleid):
                self.logger.debug(f"Skipping completed record: {titleid}")
                continue

            # Process record
            self.logger.info(f"Processing record {idx+1}/{total_to_process}: {titleid}")
            success = self._process_record(browser, link, titleid)

            if success:
                self.state.mark_completed(titleid)
            else:
                self.state.mark_failed(titleid, "Failed to process")

            # Save state periodically
            self.state.set_current_position(idx + 1)
            self.state.save_state()

            # Print progress
            if (idx + 1) % 10 == 0:
                stats = self.state.get_statistics()
                self.logger.info(f"Progress: {stats['completed']}/{total_to_process} - "
                               f"Failed: {stats['failed']}")

        # Final state save
        self.state.save_state(force=True)
        self.logger.info("Crawling completed!")

    def _extract_record_links(self, soup: BeautifulSoup) -> list:
        """Extract record links from browse page"""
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
        if match:
            return match.group(1)
        return None

    def _process_record(self, browser: BrowserClient, link: str, titleid: str) -> bool:
        """Process a single record"""
        try:
            # Build full URL
            if link.startswith('http'):
                url = link
            else:
                url = f"{self.base_url}{link}"

            # Fetch page
            html = browser.get(url)
            if not html:
                self.logger.error(f"Failed to fetch record {titleid}")
                return False

            # Parse metadata
            metadata = self.parser.parse_record_detail(html, titleid, url)
            if not metadata:
                self.logger.error(f"Failed to parse record {titleid}")
                return False

            # Save to JSON
            filename = f"{titleid.zfill(6)}.json"
            filepath = os.path.join(self.output_dir, filename)

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)

            self.logger.debug(f"Saved record {titleid} to {filepath}")
            return True

        except Exception as e:
            self.logger.error(f"Error processing record {titleid}: {e}")
            return False

    def _cleanup(self):
        """Cleanup and print stats"""
        self.logger.info("Cleaning up...")

        # Final stats
        stats = self.state.get_statistics()
        self.logger.info("=" * 60)
        self.logger.info("Final Statistics:")
        self.logger.info(f"  Completed: {stats['completed']}")
        self.logger.info(f"  Failed: {stats['failed']}")
        self.logger.info(f"  Progress: {stats['progress_percentage']:.2f}%")

        if 'elapsed_seconds' in stats:
            elapsed_hours = stats['elapsed_seconds'] / 3600
            self.logger.info(f"  Time Elapsed: {elapsed_hours:.2f} hours")

        self.logger.info("=" * 60)


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description='Simple TDC Crawler with Selenium')
    parser.add_argument('--resume', action='store_true', help='Resume from previous state')
    parser.add_argument('--test', type=int, help='Test mode: crawl N records only')
    args = parser.parse_args()

    # Load config and set test limit if specified
    with open('config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    if args.test:
        config['crawler']['test_limit'] = args.test
        print(f"TEST MODE: Will crawl only {args.test} records")

    # Save modified config
    with open('config.yaml', 'w', encoding='utf-8') as f:
        yaml.dump(config, f, allow_unicode=True)

    # Start crawler
    crawler = SimpleCrawler()
    crawler.start(resume=args.resume)


if __name__ == '__main__':
    main()
