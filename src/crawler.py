"""
Main crawler logic for TDC Metadata Crawler
"""
import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
import signal
import sys

from .http_client import HTTPClient
from .parser import MetadataParser
from .state_manager import StateManager
from .logger import get_logger


class CrawlerManager:
    """
    Main crawler manager that orchestrates the crawling process
    """

    def __init__(self, config: dict):
        """
        Initialize crawler manager

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.logger = get_logger()

        # Initialize components
        self.client = HTTPClient(config)
        self.parser = MetadataParser(config)
        self.state = StateManager(config)

        # Get configuration
        self.base_url = config.get('base_url', 'https://tdc.thailis.or.th/tdc/')
        self.output_dir = config.get('output', {}).get('metadata_dir', 'output/metadata')
        self.total_records = config.get('crawler', {}).get('total_records', 630984)
        self.test_limit = config.get('crawler', {}).get('test_limit', None)

        # Create output directory
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

        # Track graceful shutdown
        self.shutdown_requested = False
        self._setup_signal_handlers()

        self.logger.info("Crawler Manager initialized")
        self.logger.info(f"Output directory: {self.output_dir}")
        self.logger.info(f"Total records to crawl: {self.total_records}")
        if self.test_limit:
            self.logger.info(f"TEST MODE: Limited to {self.test_limit} records")

    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            self.logger.warning(f"Received signal {signum}, initiating graceful shutdown...")
            self.shutdown_requested = True

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    def start(self, resume: bool = False):
        """
        Start crawling process

        Args:
            resume: Whether to resume from previous state
        """
        self.logger.info("=" * 60)
        self.logger.info("Starting TDC Metadata Crawler")
        self.logger.info("=" * 60)

        # Load state if resuming
        if resume:
            self.logger.info("Attempting to resume from previous state...")
            self.state.load_state()
        else:
            self.logger.info("Starting fresh crawl")

        # Set start time
        self.state.set_start_time()

        try:
            # Main crawl loop
            self._crawl_all_records()

        except KeyboardInterrupt:
            self.logger.warning("Interrupted by user")
        except Exception as e:
            self.logger.error(f"Fatal error: {e}", exc_info=True)
        finally:
            self._cleanup()

    def _crawl_all_records(self):
        """Main crawling loop"""
        # Determine effective total
        effective_total = self.test_limit if self.test_limit else self.total_records

        self.logger.info(f"Crawling {effective_total} records...")

        # Method 1: Using DataTables API (preferred if available)
        success = self._crawl_via_datatables(effective_total)

        if not success:
            self.logger.warning("DataTables approach failed, falling back to alternative methods")
            # TODO: Implement alternative crawling methods

    def _crawl_via_datatables(self, total_records: int) -> bool:
        """
        Crawl using DataTables pagination API

        Args:
            total_records: Total number of records to crawl

        Returns:
            True if successful, False otherwise
        """
        self.logger.info("Using DataTables API approach")

        # Pagination settings
        page_size = 100  # Records per page
        current_position = self.state.current_position

        while current_position < total_records and not self.shutdown_requested:
            # Fetch page of results
            url = f"{self.base_url}BrowseDataTable.php"
            params = {
                'DocType': 0,
                'draw': 1,
                'start': current_position,
                'length': page_size
            }

            self.logger.info(f"Fetching records {current_position} to {current_position + page_size}")

            response = self.client.get(url, params=params)

            if not response:
                self.logger.error(f"Failed to fetch page at position {current_position}")
                return False

            try:
                data = response.json()
            except Exception as e:
                self.logger.error(f"Failed to parse JSON response: {e}")
                return False

            # Extract records from response
            records = data.get('data', [])
            if not records:
                self.logger.warning("No records in response, might have reached end")
                break

            self.logger.info(f"Processing {len(records)} records from this page")

            # Process each record
            for record_data in records:
                if self.shutdown_requested:
                    break

                # Parse record to get ID and detail URL
                record_info = self._parse_record_from_datatables(record_data)
                if not record_info:
                    continue

                record_id = record_info['id']

                # Skip if already completed
                if self.state.should_skip(record_id):
                    self.logger.debug(f"Skipping already completed record: {record_id}")
                    current_position += 1
                    continue

                # Fetch and process full record
                success = self._process_record(record_info)

                if success:
                    self.state.mark_completed(record_id)
                else:
                    self.state.mark_failed(record_id, "Failed to process record")

                current_position += 1
                self.state.set_current_position(current_position)

                # Save state periodically
                self.state.save_state()

                # Print progress
                if current_position % 100 == 0:
                    stats = self.state.get_statistics()
                    self.logger.info(f"Progress: {stats['completed']}/{total_records} "
                                   f"({stats['progress_percentage']:.2f}%) - "
                                   f"Failed: {stats['failed']}")

            # Move to next page
            # current_position is already updated in the loop

        # Final state save
        self.state.save_state(force=True)

        self.logger.info("Crawling completed")
        return True

    def _parse_record_from_datatables(self, record_data: Any) -> Optional[Dict[str, str]]:
        """
        Parse record information from DataTables response

        Args:
            record_data: Record data from DataTables

        Returns:
            Dictionary with record id and detail_url, or None
        """
        try:
            # TODO: This needs to be adapted based on actual DataTables response structure
            # For now, this is a placeholder implementation

            # Assuming record_data is a list or dict
            if isinstance(record_data, dict):
                # Example: extract ID and URL from dict
                record_id = str(record_data.get('id', ''))
                detail_url = record_data.get('detail_url', '')
            elif isinstance(record_data, list) and len(record_data) > 0:
                # Example: first element is ID
                record_id = str(record_data[0])
                # Need to construct detail URL
                detail_url = f"{self.base_url}fullrs.php?id={record_id}"
            else:
                return None

            if not record_id:
                return None

            return {
                'id': record_id,
                'detail_url': detail_url
            }

        except Exception as e:
            self.logger.error(f"Error parsing record from DataTables: {e}")
            return None

    def _process_record(self, record_info: Dict[str, str]) -> bool:
        """
        Fetch and process a single record

        Args:
            record_info: Dictionary with id and detail_url

        Returns:
            True if successful, False otherwise
        """
        record_id = record_info['id']
        detail_url = record_info['detail_url']

        self.logger.debug(f"Processing record {record_id}")

        try:
            # Fetch detail page
            response = self.client.get(detail_url)

            if not response:
                self.logger.error(f"Failed to fetch record {record_id}")
                return False

            # Parse metadata
            metadata = self.parser.parse_record_detail(
                response.text,
                record_id,
                detail_url
            )

            if not metadata:
                self.logger.error(f"Failed to parse record {record_id}")
                return False

            # Validate metadata
            if not self.parser.validate_metadata(metadata):
                self.logger.warning(f"Invalid metadata for record {record_id}")
                return False

            # Save to JSON file
            success = self._save_metadata(record_id, metadata)

            if success:
                self.logger.debug(f"Successfully processed record {record_id}")
                return True
            else:
                return False

        except Exception as e:
            self.logger.error(f"Error processing record {record_id}: {e}")
            return False

    def _save_metadata(self, record_id: str, metadata: Dict[str, Any]) -> bool:
        """
        Save metadata to JSON file

        Args:
            record_id: Record identifier
            metadata: Metadata dictionary

        Returns:
            True if successful, False otherwise
        """
        try:
            # Generate filename with zero-padding
            filename = f"{record_id.zfill(6)}.json"
            filepath = os.path.join(self.output_dir, filename)

            # Write JSON file
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)

            self.logger.debug(f"Saved metadata to {filepath}")
            return True

        except Exception as e:
            self.logger.error(f"Error saving metadata for record {record_id}: {e}")
            return False

    def _cleanup(self):
        """Cleanup resources"""
        self.logger.info("Cleaning up...")

        # Save final state
        self.state.save_state(force=True)

        # Print final statistics
        stats = self.state.get_statistics()
        self.logger.info("=" * 60)
        self.logger.info("Final Statistics:")
        self.logger.info(f"  Total Records: {stats['total_records']}")
        self.logger.info(f"  Completed: {stats['completed']}")
        self.logger.info(f"  Failed: {stats['failed']}")
        self.logger.info(f"  Remaining: {stats['remaining']}")
        self.logger.info(f"  Progress: {stats['progress_percentage']:.2f}%")

        if 'elapsed_seconds' in stats:
            elapsed_hours = stats['elapsed_seconds'] / 3600
            self.logger.info(f"  Time Elapsed: {elapsed_hours:.2f} hours")

        if 'estimated_remaining_seconds' in stats:
            remaining_hours = stats['estimated_remaining_seconds'] / 3600
            self.logger.info(f"  Estimated Remaining: {remaining_hours:.2f} hours")

        self.logger.info("=" * 60)

        # Close HTTP client
        self.client.close()

        self.logger.info("Crawler shutdown complete")
