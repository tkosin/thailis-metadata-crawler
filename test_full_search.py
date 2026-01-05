#!/usr/bin/env python3
"""Test actual search submission"""
import requests
from bs4 import BeautifulSoup
import json

base_url = "https://tdc.thailis.or.th/tdc/"

print("Testing Search Submission")
print("=" * 60)

session = requests.Session()

# First, load the search page to get session
print("\n[1] Loading search page...")
response = session.get(f"{base_url}basic.php", timeout=30)
print(f"Status: {response.status_code}")

# Parse search form
soup = BeautifulSoup(response.text, 'lxml')
form = soup.find('form')
if form:
    action = form.get('action', 'fullsearch.php')
    method = form.get('method', 'post').lower()
    print(f"Form: {method.upper()} {action}")

# Try submitting search
print("\n[2] Submitting search...")

# Try different endpoints
search_attempts = [
    ('POST', 'fullsearch.php', {'word': 'test', 'field': 'word'}),
    ('POST', 'fullsearch.php', {'query': 'test'}),
    ('GET', 'fullsearch.php', {'word': 'test'}),
    ('GET', 'fullsearch.php', {'query': 'test'}),
]

found_records = False

for method, endpoint, params in search_attempts:
    url = f"{base_url}{endpoint}"
    print(f"\n  Trying {method} {endpoint} with {params}")

    try:
        if method == 'POST':
            response = session.post(url, data=params, timeout=30)
        else:
            response = session.get(url, params=params, timeout=30)

        print(f"    Status: {response.status_code}")

        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'lxml')

            # Look for result links
            record_links = []
            for a in soup.find_all('a', href=True):
                href = a['href']
                if 'fullrs' in href or 'showdc' in href or 'detail' in href:
                    record_links.append(href)

            if record_links:
                print(f"    ✓ Found {len(record_links)} record links!")
                for link in record_links[:5]:
                    print(f"      - {link}")

                found_records = True

                # Test first link
                test_link = record_links[0]
                if not test_link.startswith('http'):
                    test_link = f"{base_url}{test_link}"

                print(f"\n[3] Fetching sample record: {test_link}")
                rec_response = session.get(test_link, timeout=30)
                print(f"  Status: {rec_response.status_code}")

                if rec_response.status_code == 200:
                    with open('sample_record.html', 'w', encoding='utf-8') as f:
                        f.write(rec_response.text)
                    print("  ✓ Saved to sample_record.html")

                    # Parse metadata
                    rec_soup = BeautifulSoup(rec_response.text, 'lxml')

                    # Extract title
                    title = None
                    for tag in rec_soup.find_all(['h1', 'h2', 'h3']):
                        if len(tag.get_text().strip()) > 10:
                            title = tag.get_text().strip()
                            break

                    print(f"\n  Sample metadata:")
                    if title:
                        print(f"    Title: {title[:100]}")

                break

    except Exception as e:
        print(f"    Error: {e}")

if not found_records:
    print("\n✗ Could not find records through search")
    print("\n[Alternative] Trying direct record ID access...")

    # Try accessing records by ID
    for record_id in [1, 10, 100, 1000]:
        test_urls = [
            f"{base_url}fullrs.php?id={record_id}",
            f"{base_url}fullrs.php?Item_Id={record_id}",
            f"{base_url}showdc.php?id={record_id}",
        ]

        for url in test_urls:
            try:
                response = session.get(url, timeout=30)
                if response.status_code == 200 and len(response.text) > 5000:
                    print(f"\n  ✓ Found valid URL pattern: {url}")
                    with open('sample_record_direct.html', 'w', encoding='utf-8') as f:
                        f.write(response.text)
                    print("    Saved to sample_record_direct.html")
                    found_records = True
                    break
            except:
                pass

        if found_records:
            break

print("\n" + "=" * 60)
