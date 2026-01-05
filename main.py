#!/usr/bin/env python3
"""
TDC Metadata Crawler - Main Entry Point

This script crawls metadata from Thailand Digital Collection (TDC)
and saves each record as a separate JSON file.
"""
import argparse
import sys
import yaml
from pathlib import Path

from src.logger import setup_logger
from src.crawler import CrawlerManager


def load_config(config_path: str) -> dict:
    """
    Load configuration from YAML file

    Args:
        config_path: Path to configuration file

    Returns:
        Configuration dictionary
    """
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except Exception as e:
        print(f"Error loading configuration: {e}")
        sys.exit(1)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='TDC Metadata Crawler - Crawl and save metadata from Thailand Digital Collection',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Start fresh crawl
  python main.py --start

  # Resume from previous state
  python main.py --resume

  # Test mode with 100 records
  python main.py --start --test-limit 100

  # Use custom config file
  python main.py --start --config my_config.yaml
        '''
    )

    parser.add_argument(
        '--start',
        action='store_true',
        help='Start a fresh crawl (will not load previous state)'
    )

    parser.add_argument(
        '--resume',
        action='store_true',
        help='Resume crawling from previous state'
    )

    parser.add_argument(
        '--config',
        type=str,
        default='config.yaml',
        help='Path to configuration file (default: config.yaml)'
    )

    parser.add_argument(
        '--test-limit',
        type=int,
        default=None,
        help='Limit number of records for testing (e.g., 100)'
    )

    parser.add_argument(
        '--analyze',
        action='store_true',
        help='Run API analyzer to discover endpoints and data structure'
    )

    args = parser.parse_args()

    # Validate arguments
    if not (args.start or args.resume or args.analyze):
        parser.error('Must specify either --start, --resume, or --analyze')

    if args.start and args.resume:
        parser.error('Cannot specify both --start and --resume')

    # Load configuration
    config = load_config(args.config)

    # Override test limit if specified
    if args.test_limit:
        if 'crawler' not in config:
            config['crawler'] = {}
        config['crawler']['test_limit'] = args.test_limit

    # Setup logger
    logger = setup_logger(config)

    # Run API analyzer if requested
    if args.analyze:
        logger.info("Running API Analyzer...")
        from src.api_analyzer import APIAnalyzer
        analyzer = APIAnalyzer(args.config)
        analyzer.run_full_analysis()
        return

    # Initialize crawler
    try:
        crawler = CrawlerManager(config)

        # Start crawling
        if args.start:
            logger.info("Starting fresh crawl...")
            crawler.start(resume=False)
        elif args.resume:
            logger.info("Resuming crawl from previous state...")
            crawler.start(resume=True)

    except KeyboardInterrupt:
        logger.warning("Interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)

    logger.info("Crawler finished successfully")


if __name__ == '__main__':
    main()
