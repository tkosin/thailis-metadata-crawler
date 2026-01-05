"""
State management for TDC Crawler - handles progress tracking and resume capability
"""
import json
import os
from pathlib import Path
from typing import Set, Dict, Any, Optional
from datetime import datetime

from .logger import get_logger


class StateManager:
    """
    Manages crawler state including progress tracking and resume capability
    """

    def __init__(self, config: dict):
        """
        Initialize state manager

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.logger = get_logger()

        # Get state configuration
        state_config = config.get('state', {})
        output_config = config.get('output', {})

        self.checkpoint_interval = state_config.get('checkpoint_interval', 100)
        self.state_dir = output_config.get('state_dir', 'output/state')
        self.state_file = os.path.join(self.state_dir, state_config.get('state_file', 'crawler_state.json'))
        self.failed_file = os.path.join(output_config.get('failed_dir', 'output/failed'),
                                       state_config.get('failed_file', 'failed_records.json'))

        # Create directories
        Path(self.state_dir).mkdir(parents=True, exist_ok=True)
        Path(os.path.dirname(self.failed_file)).mkdir(parents=True, exist_ok=True)

        # State variables
        self.total_records = config.get('crawler', {}).get('total_records', 0)
        self.completed_ids: Set[str] = set()
        self.failed_ids: Set[str] = set()
        self.current_position = 0
        self.records_since_checkpoint = 0
        self.start_time = None
        self.last_checkpoint_time = None

        self.logger.info("State Manager initialized")
        self.logger.info(f"State file: {self.state_file}")
        self.logger.info(f"Checkpoint interval: {self.checkpoint_interval} records")

    def load_state(self) -> bool:
        """
        Load state from file for resuming

        Returns:
            True if state was loaded successfully, False otherwise
        """
        try:
            if not os.path.exists(self.state_file):
                self.logger.info("No existing state file found - starting fresh")
                return False

            with open(self.state_file, 'r', encoding='utf-8') as f:
                state_data = json.load(f)

            self.total_records = state_data.get('total_records', self.total_records)
            self.completed_ids = set(state_data.get('completed_ids', []))
            self.failed_ids = set(state_data.get('failed_ids', []))
            self.current_position = state_data.get('current_position', 0)
            self.last_checkpoint_time = state_data.get('last_checkpoint_time')

            completed_count = len(self.completed_ids)
            failed_count = len(self.failed_ids)

            self.logger.info(f"State loaded successfully")
            self.logger.info(f"Completed: {completed_count} records")
            self.logger.info(f"Failed: {failed_count} records")
            self.logger.info(f"Current position: {self.current_position}")
            self.logger.info(f"Last checkpoint: {self.last_checkpoint_time}")

            return True

        except Exception as e:
            self.logger.error(f"Error loading state: {e}")
            return False

    def save_state(self, force: bool = False):
        """
        Save current state to file

        Args:
            force: Force save even if checkpoint interval not reached
        """
        self.records_since_checkpoint += 1

        # Check if we should save
        if not force and self.records_since_checkpoint < self.checkpoint_interval:
            return

        try:
            state_data = {
                'total_records': self.total_records,
                'completed_ids': list(self.completed_ids),
                'failed_ids': list(self.failed_ids),
                'completed_count': len(self.completed_ids),
                'failed_count': len(self.failed_ids),
                'current_position': self.current_position,
                'progress_percentage': self.get_progress_percentage(),
                'last_checkpoint_time': datetime.now().isoformat(),
                'start_time': self.start_time
            }

            # Write to temporary file first
            temp_file = self.state_file + '.tmp'
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(state_data, f, ensure_ascii=False, indent=2)

            # Rename to actual file (atomic operation)
            os.replace(temp_file, self.state_file)

            self.records_since_checkpoint = 0
            self.last_checkpoint_time = state_data['last_checkpoint_time']

            self.logger.info(f"State saved: {len(self.completed_ids)} completed, "
                           f"{len(self.failed_ids)} failed, "
                           f"{self.get_progress_percentage():.2f}% progress")

        except Exception as e:
            self.logger.error(f"Error saving state: {e}")

    def mark_completed(self, record_id: str):
        """
        Mark a record as completed

        Args:
            record_id: Record identifier
        """
        self.completed_ids.add(record_id)
        # Remove from failed if it was there
        if record_id in self.failed_ids:
            self.failed_ids.remove(record_id)

    def mark_failed(self, record_id: str, error: Optional[str] = None):
        """
        Mark a record as failed

        Args:
            record_id: Record identifier
            error: Error message (optional)
        """
        self.failed_ids.add(record_id)
        self.logger.warning(f"Record {record_id} marked as failed: {error}")

        # Save failed records to separate file
        self._save_failed_record(record_id, error)

    def _save_failed_record(self, record_id: str, error: Optional[str] = None):
        """
        Save failed record to separate file

        Args:
            record_id: Record identifier
            error: Error message
        """
        try:
            # Load existing failed records
            failed_records = []
            if os.path.exists(self.failed_file):
                with open(self.failed_file, 'r', encoding='utf-8') as f:
                    failed_records = json.load(f)

            # Add new failed record
            failed_records.append({
                'record_id': record_id,
                'error': error,
                'timestamp': datetime.now().isoformat()
            })

            # Save back
            with open(self.failed_file, 'w', encoding='utf-8') as f:
                json.dump(failed_records, f, ensure_ascii=False, indent=2)

        except Exception as e:
            self.logger.error(f"Error saving failed record: {e}")

    def is_completed(self, record_id: str) -> bool:
        """
        Check if a record is already completed

        Args:
            record_id: Record identifier

        Returns:
            True if record is completed, False otherwise
        """
        return record_id in self.completed_ids

    def is_failed(self, record_id: str) -> bool:
        """
        Check if a record has failed

        Args:
            record_id: Record identifier

        Returns:
            True if record has failed, False otherwise
        """
        return record_id in self.failed_ids

    def get_progress_percentage(self) -> float:
        """
        Get current progress percentage

        Returns:
            Progress percentage (0-100)
        """
        if self.total_records == 0:
            return 0.0
        return (len(self.completed_ids) / self.total_records) * 100

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get current statistics

        Returns:
            Dictionary with statistics
        """
        completed = len(self.completed_ids)
        failed = len(self.failed_ids)
        remaining = self.total_records - completed
        progress = self.get_progress_percentage()

        stats = {
            'total_records': self.total_records,
            'completed': completed,
            'failed': failed,
            'remaining': remaining,
            'progress_percentage': progress,
            'current_position': self.current_position,
            'last_checkpoint': self.last_checkpoint_time
        }

        # Calculate estimated time if we have enough data
        if self.start_time and completed > 0:
            elapsed = (datetime.now() - datetime.fromisoformat(self.start_time)).total_seconds()
            avg_time_per_record = elapsed / completed
            estimated_remaining = avg_time_per_record * remaining
            stats['elapsed_seconds'] = elapsed
            stats['estimated_remaining_seconds'] = estimated_remaining
            stats['avg_time_per_record'] = avg_time_per_record

        return stats

    def set_start_time(self):
        """Set the start time for the crawler"""
        if not self.start_time:
            self.start_time = datetime.now().isoformat()
            self.logger.info(f"Crawler start time: {self.start_time}")

    def set_current_position(self, position: int):
        """
        Update current position

        Args:
            position: Current position in the dataset
        """
        self.current_position = position

    def should_skip(self, record_id: str) -> bool:
        """
        Check if a record should be skipped (already completed)

        Args:
            record_id: Record identifier

        Returns:
            True if record should be skipped, False otherwise
        """
        return self.is_completed(record_id)

    def get_failed_ids(self) -> Set[str]:
        """
        Get set of failed record IDs

        Returns:
            Set of failed record IDs
        """
        return self.failed_ids.copy()

    def reset_failed(self):
        """Reset failed records list (for retry)"""
        self.logger.info(f"Resetting {len(self.failed_ids)} failed records for retry")
        self.failed_ids.clear()
