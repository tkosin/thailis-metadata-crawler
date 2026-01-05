#!/usr/bin/env python3
"""Test search and find record detail URLs"""
import requests
from bs4 import BeautifulSoup
import json
import re

base_url = "https://tdc.thailis.or.th/tdc/"

print("Testing Search and Record Discovery")
print("=" * 60)

session = requests.Session()

# Try different search approaches
search_tests = [
    ('index.php', {}),
    ('basic.php', {'query': 'วิทยานิพนธ์'}),
    ('fullsearch.php', {'word': 'วิทยานิพนธ์'}),
]

record_urls = []

for url_path, params in search_tests:
    print(f"\n[Testing {url_path}]")
    url = f"{base_url}{url_path}"

    try:
        response = session.get(url, params=params, timeout=30)
        print(f"  Status: {response.status_code}")

        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'lxml')

            # Look for links to fullrs.php or other detail pages
            for a in soup.find_all('a', href=True):
                href = a['href']
                if 'fullrs.php' in href or 'detail.php' in href or 'showdc.php' in href:
                    # Make absolute URL
                    if href.startswith('http'):
                        full_url = href
                    elif href.startswith('/'):
                        full_url = f"https://tdc.thailis.or.th{href}"
                    else:
                        full_url = f"{base_url}{href}"

                    if full_url not in record_urls:
                        record_urls.append(full_url)
                        print(f"    Found: {full_url}")

    except Exception as e:
        print(f"  Error: {e}")

# Test if we found any record URLs
if record_urls:
    print(f"\n✓ Found {len(record_urls)} unique record URL(s)")
    print(f"\n[Testing first record URL]")

    # Fetch first record
    test_url = record_urls[0]
    print(f"URL: {test_url}")

    response = session.get(test_url, timeout=30)
    print(f"Status: {response.status_code}")

    if response.status_code == 200:
        # Save HTML for inspection
        with open('sample_record.html', 'w', encoding='utf-8') as f:
            f.write(response.text)
        print("✓ Saved to sample_record.html")

        # Try to parse metadata
        soup = BeautifulSoup(response.text, 'lxml')

        # Look for metadata
        metadata = {}

        # Method 1: Look for meta tags
        for meta in soup.find_all('meta'):
            name = meta.get('name', '').lower()
            content = meta.get('content', '')
            if name and content:
                metadata[name] = content

        # Method 2: Look for table with metadata
        for table in soup.find_all('table'):
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:
                    key = cells[0].get_text().strip()
                    value = cells[1].get_text().strip()
                    if key:
                        metadata[key] = value

        # Method 3: Look for definition lists
        for dl in soup.find_all('dl'):
            dts = dl.find_all('dt')
            dds = dl.find_all('dd')
            for dt, dd in zip(dts, dds):
                key = dt.get_text().strip()
                value = dd.get_text().strip()
                if key:
                    metadata[key] = value

        print(f"\nExtracted metadata fields:")
        for key, value in list(metadata.items())[:10]:
            print(f"  {key}: {value[:80]}")

        # Save metadata
        with open('sample_metadata.json', 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        print("\n✓ Saved metadata to sample_metadata.json")

else:
    print("\n✗ No record URLs found")
    print("\nLet's check what the index page contains...")

    response = session.get(base_url, timeout=30)
    soup = BeautifulSoup(response.text, 'lxml')

    # Look for any links that might lead to records
    print("\nAll links found:")
    for a in soup.find_all('a', href=True)[:20]:
        href = a['href']
        text = a.get_text().strip()
        print(f"  {href} - {text[:50]}")

print("\n" + "=" * 60)
