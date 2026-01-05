"""
Metadata parser for TDC Crawler
"""
from typing import Dict, Any, Optional, List
from bs4 import BeautifulSoup
from datetime import datetime
import json
import re

from .logger import get_logger


class MetadataParser:
    """
    Parser for extracting metadata from TDC web pages
    """

    def __init__(self, config: dict):
        """
        Initialize parser

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.logger = get_logger()
        self.logger.info("Metadata Parser initialized")

    def parse_search_results(self, html: str) -> List[Dict[str, Any]]:
        """
        Parse search results page to extract list of records

        Args:
            html: HTML content of search results page

        Returns:
            List of record dictionaries with basic info
        """
        try:
            soup = BeautifulSoup(html, 'lxml')
            records = []

            # TODO: Implement actual parsing based on TDC structure
            # This is a placeholder that needs to be adapted based on actual HTML structure
            self.logger.debug("Parsing search results page")

            return records

        except Exception as e:
            self.logger.error(f"Error parsing search results: {e}")
            return []

    def parse_record_detail(self, html: str, record_id: str, source_url: str) -> Optional[Dict[str, Any]]:
        """
        Parse detailed record page to extract complete metadata

        Args:
            html: HTML content of record detail page
            record_id: Record identifier
            source_url: Source URL of the record

        Returns:
            Dictionary containing metadata or None if parsing fails
        """
        try:
            soup = BeautifulSoup(html, 'lxml')
            self.logger.debug(f"Parsing record detail: {record_id}")

            metadata = {
                'id': record_id,
                'source_url': source_url,
                'crawled_at': datetime.now().isoformat()
            }

            # Method 1: Extract from Dublin Core meta tags (primary method for TDC)
            dc_metadata = self._extract_dublin_core_metadata(soup)
            metadata.update(dc_metadata)

            # Method 2: Extract from page content (fallback)
            if not metadata.get('title'):
                content_metadata = self._extract_metadata_fields(soup)
                metadata.update(content_metadata)

            # Validate that we have at least some essential fields
            if not metadata.get('title'):
                self.logger.warning(f"No title found for record {record_id}")
                return None

            self.logger.debug(f"Successfully parsed record {record_id}")
            return metadata

        except Exception as e:
            self.logger.error(f"Error parsing record {record_id}: {e}")
            return None

    def _extract_dublin_core_metadata(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """
        Extract metadata from Dublin Core meta tags

        Args:
            soup: BeautifulSoup object

        Returns:
            Dictionary of metadata fields
        """
        metadata = {}

        # Dublin Core field mappings
        dc_mappings = {
            'DC.Title': 'title',
            'DC.Creator': 'creator',
            'DC.CreatorAddress': 'creator_address',
            'DC.Contributor': 'contributor',
            'DC.Subject': 'subject',
            'DC.SubjectControl': 'subject_controlled',
            'DC.Description': 'description',
            'DC.Abstract': 'abstract',
            'DC.Publisher': 'publisher',
            'DC.PublisherAddress': 'publisher_address',
            'DC.PublisherEmail': 'publisher_email',
            'DC.DateCreated': 'date_created',
            'DC.DateModified': 'date_modified',
            'DC.DateIssued': 'date_issued',
            'DC.Type': 'document_type',
            'DC.Format': 'format',
            'DC.FormatExtent': 'format_extent',
            'DC.Identifier': 'identifier',
            'DC.IdentifierURL': 'identifier_url',
            'DC.IdentifierBibliograpyCitation': 'citation',
            'DC.Language': 'language',
            'DC.Rights': 'rights',
            'DC.RightsAccess': 'rights_access',
        }

        # Extract from meta tags
        for meta in soup.find_all('meta'):
            name = meta.get('name', '')
            content = meta.get('content', '')

            if name in dc_mappings and content:
                field_name = dc_mappings[name]
                # Clean content
                content = self._clean_text(content)

                # Handle multiple subjects
                if 'subject' in field_name.lower():
                    if field_name not in metadata:
                        metadata[field_name] = []
                    if isinstance(metadata[field_name], list):
                        metadata[field_name].append(content)
                    else:
                        metadata[field_name] = [metadata[field_name], content]
                else:
                    metadata[field_name] = content

        return metadata

    def _extract_metadata_fields(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """
        Extract metadata fields from HTML soup

        Args:
            soup: BeautifulSoup object

        Returns:
            Dictionary of metadata fields
        """
        fields = {}

        try:
            # Common field mappings (Thai to English)
            field_mappings = {
                'ชื่อเรื่อง': 'title',
                'ผู้แต่ง': 'creator',
                'ผู้สร้าง': 'creator',
                'ผู้ร่วมสร้าง': 'contributor',
                'ผู้ร่วมงาน': 'contributor',
                'ประเภทเอกสาร': 'document_type',
                'ประเภท': 'document_type',
                'สถาบัน': 'institute',
                'หน่วยงาน': 'institute',
                'วันที่ออก': 'date_of_issue',
                'วันที่': 'date_of_issue',
                'ปีที่พิมพ์': 'date_of_issue',
                'หัวเรื่อง': 'subject',
                'คำอธิบาย': 'description',
                'บทคัดย่อ': 'abstract',
                'รหัส': 'identifier',
                'ISBN': 'isbn',
                'ISSN': 'issn',
                'สำนักพิมพ์': 'publisher',
                'ภาษา': 'language',
                'จำนวนหน้า': 'pages',
                'หมายเหตุ': 'notes'
            }

            # Try to find metadata table
            tables = soup.find_all('table')
            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    if len(cells) >= 2:
                        field_name = self._clean_text(cells[0].get_text())
                        field_value = self._clean_text(cells[1].get_text())

                        # Map Thai field name to English
                        for thai_name, eng_name in field_mappings.items():
                            if thai_name in field_name:
                                fields[eng_name] = field_value
                                break

            # Try to find definition list
            dls = soup.find_all('dl')
            for dl in dls:
                dts = dl.find_all('dt')
                dds = dl.find_all('dd')
                for dt, dd in zip(dts, dds):
                    field_name = self._clean_text(dt.get_text())
                    field_value = self._clean_text(dd.get_text())

                    for thai_name, eng_name in field_mappings.items():
                        if thai_name in field_name:
                            fields[eng_name] = field_value
                            break

        except Exception as e:
            self.logger.error(f"Error extracting metadata fields: {e}")

        return fields

    def _clean_text(self, text: str) -> str:
        """
        Clean and normalize text

        Args:
            text: Raw text

        Returns:
            Cleaned text
        """
        if not text:
            return ""

        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()

        return text

    def validate_metadata(self, metadata: Dict[str, Any]) -> bool:
        """
        Validate metadata completeness

        Args:
            metadata: Metadata dictionary

        Returns:
            True if metadata is valid, False otherwise
        """
        # Required fields
        required_fields = ['id', 'title']

        for field in required_fields:
            if field not in metadata or not metadata[field]:
                self.logger.warning(f"Missing required field: {field}")
                return False

        return True

    def parse_datatables_json(self, json_data: str) -> List[Dict[str, Any]]:
        """
        Parse DataTables JSON response

        Args:
            json_data: JSON string from DataTables Ajax response

        Returns:
            List of record dictionaries
        """
        try:
            data = json.loads(json_data)
            records = []

            # DataTables typically returns data in 'data' or 'aaData' field
            if 'data' in data:
                records_data = data['data']
            elif 'aaData' in data:
                records_data = data['aaData']
            else:
                self.logger.warning("Unknown DataTables response format")
                return []

            for record_data in records_data:
                # Parse each record
                # Structure depends on actual API response
                # This is a placeholder
                record = self._parse_datatables_record(record_data)
                if record:
                    records.append(record)

            self.logger.debug(f"Parsed {len(records)} records from DataTables JSON")
            return records

        except json.JSONDecodeError as e:
            self.logger.error(f"Error decoding JSON: {e}")
            return []
        except Exception as e:
            self.logger.error(f"Error parsing DataTables JSON: {e}")
            return []

    def _parse_datatables_record(self, record_data: Any) -> Optional[Dict[str, Any]]:
        """
        Parse a single record from DataTables response

        Args:
            record_data: Record data (could be list or dict)

        Returns:
            Parsed record dictionary or None
        """
        try:
            # This needs to be adapted based on actual API response structure
            record = {}

            if isinstance(record_data, dict):
                record = record_data
            elif isinstance(record_data, list):
                # Map array indices to field names
                # This mapping needs to be determined from actual API
                pass

            return record

        except Exception as e:
            self.logger.error(f"Error parsing DataTables record: {e}")
            return None
