#!/usr/bin/env python3
"""
Test fetching record detail page
"""
import yaml
from src.logger import setup_logger
from src.browser_client import BrowserClient
from bs4 import BeautifulSoup
import json

# Load config
with open('config.yaml', 'r', encoding='utf-8') as f:
    config = yaml.safe_load(f)

# Setup logger
logger = setup_logger(config)

print("=" * 60)
print("Testing Record Detail Fetching")
print("=" * 60)

# Test with first record ID from browse results
test_url = f"{config['base_url']}browse.php?option=show&browse_type=title&titleid=177997"

print(f"\nFetching record: {test_url}")

with BrowserClient(config, headless=True) as browser:
    html = browser.get(test_url)

    if html:
        print(f"✓ Page loaded (length: {len(html)})")

        # Save HTML
        with open('record_detail_sample.html', 'w', encoding='utf-8') as f:
            f.write(html)
        print("  Saved to record_detail_sample.html")

        # Parse metadata
        soup = BeautifulSoup(html, 'lxml')

        metadata = {}

        # Method 1: Look for title
        for tag in soup.find_all(['h1', 'h2', 'h3']):
            text = tag.get_text().strip()
            if len(text) > 20 and 'thailis' not in text.lower():
                metadata['title'] = text
                break

        # Method 2: Look for metadata in tables
        tables = soup.find_all('table')
        print(f"\n  Found {len(tables)} table(s)")

        for table in tables:
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:
                    key = cells[0].get_text().strip()
                    value = cells[1].get_text().strip()

                    # Clean key
                    key = key.replace(':', '').strip()

                    if key and value:
                        # Map Thai to English
                        field_map = {
                            'ชื่อเรื่อง': 'title',
                            'ผู้แต่ง': 'creator',
                            'ผู้สร้าง': 'creator',
                            'ผู้ร่วมสร้าง': 'contributor',
                            'ประเภทเอกสาร': 'document_type',
                            'สถาบัน': 'institute',
                            'วันที่': 'date',
                            'ปี': 'year',
                            'หัวเรื่อง': 'subject',
                            'คำสำคัญ': 'keywords',
                            'บทคัดย่อ': 'abstract',
                            'รหัส': 'identifier',
                            'ISBN': 'isbn',
                            'ISSN': 'issn',
                        }

                        eng_key = field_map.get(key, key.lower().replace(' ', '_'))
                        metadata[eng_key] = value

        # Print extracted metadata
        print(f"\n  Extracted metadata:")
        for key, value in metadata.items():
            print(f"    {key}: {value[:100]}")

        # Save as JSON
        metadata['source_url'] = test_url
        metadata['titleid'] = '177997'

        with open('sample_metadata_extracted.json', 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        print(f"\n✓ Saved metadata to sample_metadata_extracted.json")
        print(f"  Total fields: {len(metadata)}")

    else:
        print("✗ Failed to load page")

print("\n" + "=" * 60)
