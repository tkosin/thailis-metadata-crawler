"""
API Analyzer for TDC - discovers and tests API endpoints and URL patterns
"""
import yaml
import json
from typing import Dict, List, Any, Optional
from bs4 import BeautifulSoup

from .http_client import HTTPClient
from .logger import setup_logger


class APIAnalyzer:
    """
    Analyzes TDC website to discover API endpoints and data access patterns
    """

    def __init__(self, config_path: str = 'config.yaml'):
        """
        Initialize API analyzer

        Args:
            config_path: Path to configuration file
        """
        # Load configuration
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)

        # Setup logger
        self.logger = setup_logger(self.config)

        # Initialize HTTP client
        self.client = HTTPClient(self.config)

        self.base_url = self.config.get('base_url', 'https://tdc.thailis.or.th/tdc/')

        self.logger.info("API Analyzer initialized")

    def test_basic_search(self, query: str = "*") -> Optional[str]:
        """
        Test basic search functionality

        Args:
            query: Search query

        Returns:
            HTML response or None
        """
        self.logger.info(f"Testing basic search with query: {query}")

        url = f"{self.base_url}basic.php"
        params = {'query': query}

        response = self.client.get(url, params=params)

        if response:
            self.logger.info(f"Basic search response received (length: {len(response.text)})")
            return response.text
        else:
            self.logger.error("Basic search failed")
            return None

    def test_browse_datatables(self, doc_type: int = 0, start: int = 0, length: int = 10) -> Optional[Dict]:
        """
        Test DataTables browse endpoint

        Args:
            doc_type: Document type code
            start: Start index for pagination
            length: Number of records to fetch

        Returns:
            JSON response as dictionary or None
        """
        self.logger.info(f"Testing DataTables browse (DocType: {doc_type}, Start: {start}, Length: {length})")

        url = f"{self.base_url}BrowseDataTable.php"
        params = {
            'DocType': doc_type,
            'draw': 1,
            'start': start,
            'length': length
        }

        response = self.client.get(url, params=params)

        if response:
            try:
                data = response.json()
                self.logger.info(f"DataTables response received: {data.get('recordsTotal', 'unknown')} total records")
                return data
            except Exception as e:
                self.logger.error(f"Error parsing DataTables JSON: {e}")
                self.logger.debug(f"Response text: {response.text[:500]}")
                return None
        else:
            self.logger.error("DataTables browse failed")
            return None

    def discover_record_urls(self, sample_html: str) -> List[str]:
        """
        Discover URL patterns for individual records from sample HTML

        Args:
            sample_html: Sample HTML containing record links

        Returns:
            List of discovered URLs
        """
        self.logger.info("Discovering record URL patterns")

        urls = []
        try:
            soup = BeautifulSoup(sample_html, 'lxml')

            # Look for links that might lead to record details
            patterns = [
                {'name': 'fullrs.php', 'pattern': 'fullrs.php'},
                {'name': 'detail.php', 'pattern': 'detail.php'},
                {'name': 'record.php', 'pattern': 'record.php'},
            ]

            for pattern in patterns:
                links = soup.find_all('a', href=lambda x: x and pattern['pattern'] in x)
                for link in links:
                    href = link.get('href')
                    if href:
                        # Make absolute URL
                        if href.startswith('http'):
                            full_url = href
                        else:
                            full_url = f"{self.base_url}{href}"
                        urls.append(full_url)
                        self.logger.info(f"Found record URL: {full_url}")

        except Exception as e:
            self.logger.error(f"Error discovering URLs: {e}")

        return urls

    def test_record_detail(self, record_url: str) -> Optional[str]:
        """
        Test fetching a record detail page

        Args:
            record_url: URL of the record

        Returns:
            HTML response or None
        """
        self.logger.info(f"Testing record detail: {record_url}")

        response = self.client.get(record_url)

        if response:
            self.logger.info(f"Record detail response received (length: {len(response.text)})")
            return response.text
        else:
            self.logger.error("Record detail fetch failed")
            return None

    def analyze_search_results_structure(self, html: str) -> Dict[str, Any]:
        """
        Analyze the structure of search results page

        Args:
            html: HTML content

        Returns:
            Dictionary with structure analysis
        """
        self.logger.info("Analyzing search results structure")

        analysis = {
            'has_table': False,
            'has_list': False,
            'has_pagination': False,
            'link_patterns': [],
            'metadata_fields': []
        }

        try:
            soup = BeautifulSoup(html, 'lxml')

            # Check for tables
            tables = soup.find_all('table')
            analysis['has_table'] = len(tables) > 0
            self.logger.info(f"Found {len(tables)} table(s)")

            # Check for lists
            lists = soup.find_all(['ul', 'ol'])
            analysis['has_list'] = len(lists) > 0
            self.logger.info(f"Found {len(lists)} list(s)")

            # Check for pagination
            pagination_keywords = ['next', 'prev', 'page', 'pagination', 'หน้า']
            for keyword in pagination_keywords:
                if keyword.lower() in html.lower():
                    analysis['has_pagination'] = True
                    break

            # Extract link patterns
            links = soup.find_all('a', href=True)
            for link in links[:10]:  # Sample first 10 links
                href = link.get('href')
                if href and not href.startswith('#'):
                    analysis['link_patterns'].append(href)

            self.logger.info(f"Analysis complete: {analysis}")

        except Exception as e:
            self.logger.error(f"Error analyzing structure: {e}")

        return analysis

    def run_full_analysis(self):
        """
        Run full API analysis and discovery

        Prints out findings and recommendations
        """
        self.logger.info("=" * 60)
        self.logger.info("Starting Full API Analysis")
        self.logger.info("=" * 60)

        # Test 1: Basic Search
        self.logger.info("\n[1] Testing Basic Search...")
        search_html = self.test_basic_search("*")
        if search_html:
            search_structure = self.analyze_search_results_structure(search_html)
            self.logger.info(f"Search structure: {json.dumps(search_structure, indent=2, ensure_ascii=False)}")

        # Test 2: DataTables Browse
        self.logger.info("\n[2] Testing DataTables Browse...")
        datatables_response = self.test_browse_datatables(doc_type=0, start=0, length=10)
        if datatables_response:
            self.logger.info(f"DataTables response keys: {list(datatables_response.keys())}")
            self.logger.info(f"Total records: {datatables_response.get('recordsTotal', 'N/A')}")
            if 'data' in datatables_response:
                self.logger.info(f"Sample data: {json.dumps(datatables_response['data'][:2], indent=2, ensure_ascii=False)}")

        # Test 3: Discover Record URLs
        if search_html:
            self.logger.info("\n[3] Discovering Record URLs...")
            record_urls = self.discover_record_urls(search_html)
            if record_urls:
                self.logger.info(f"Found {len(record_urls)} record URL(s)")
                # Test first record URL
                if len(record_urls) > 0:
                    self.logger.info("\n[4] Testing Record Detail...")
                    detail_html = self.test_record_detail(record_urls[0])
                    if detail_html:
                        self.logger.info("Record detail fetched successfully")
                        # Save sample for inspection
                        with open('sample_record.html', 'w', encoding='utf-8') as f:
                            f.write(detail_html)
                        self.logger.info("Sample saved to sample_record.html")

        self.logger.info("\n" + "=" * 60)
        self.logger.info("API Analysis Complete")
        self.logger.info("=" * 60)

        # Recommendations
        self.logger.info("\nRecommendations:")
        self.logger.info("1. Review sample_record.html to understand metadata structure")
        self.logger.info("2. Update parser.py based on actual HTML structure")
        self.logger.info("3. Determine the best approach for crawling:")
        self.logger.info("   - Option A: Use DataTables API if available")
        self.logger.info("   - Option B: Iterate through search results")
        self.logger.info("   - Option C: Use browse by document type")

        # Cleanup
        self.client.close()


def main():
    """Main function for running API analyzer"""
    analyzer = APIAnalyzer()
    analyzer.run_full_analysis()


if __name__ == '__main__':
    main()
