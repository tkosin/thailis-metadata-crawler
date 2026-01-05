#!/usr/bin/env python3
"""Test search_result.php"""
import requests
from bs4 import BeautifulSoup
import json

base_url = "https://tdc.thailis.or.th/tdc/"

print("Testing search_result.php")
print("=" * 60)

session = requests.Session()

# Submit search
url = f"{base_url}search_result.php"
data = {
    'option': 'showresult',
    'search': '*',  # wildcard search
    's_option': 'basic',
    's_mode': 'any',
    'search_text': '',
}

print(f"\n[1] Submitting search...")
print(f"URL: {url}")
print(f"Data: {data}")

response = session.post(url, data=data, timeout=30)
print(f"Status: {response.status_code}")
print(f"Response length: {len(response.text)}")

if response.status_code == 200:
    # Save response
    with open('search_results.html', 'w', encoding='utf-8') as f:
        f.write(response.text)
    print("✓ Saved to search_results.html")

    # Parse results
    soup = BeautifulSoup(response.text, 'lxml')

    # Look for record links
    record_links = []
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'fullrs' in href or 'showdc' in href or 'detail' in href or 'item' in href.lower():
            if href not in record_links:
                record_links.append(href)

    if record_links:
        print(f"\n✓ Found {len(record_links)} record links!")
        for i, link in enumerate(record_links[:10]):
            print(f"  [{i+1}] {link}")

        # Test first link
        test_link = record_links[0]
        if not test_link.startswith('http'):
            if test_link.startswith('/'):
                test_link = f"https://tdc.thailis.or.th{test_link}"
            else:
                test_link = f"{base_url}{test_link}"

        print(f"\n[2] Fetching sample record...")
        print(f"URL: {test_link}")

        rec_response = session.get(test_link, timeout=30)
        print(f"Status: {rec_response.status_code}")

        if rec_response.status_code == 200:
            with open('sample_record.html', 'w', encoding='utf-8') as f:
                f.write(rec_response.text)
            print("✓ Saved to sample_record.html")

            # Quick parse
            rec_soup = BeautifulSoup(rec_response.text, 'lxml')

            # Try to find title
            title = None
            for tag in rec_soup.find_all(['h1', 'h2', 'h3', 'title']):
                text = tag.get_text().strip()
                if len(text) > 20 and 'thailis' not in text.lower():
                    title = text
                    break

            if title:
                print(f"\nTitle: {title[:150]}")

            # Look for metadata table
            print(f"\nLooking for metadata...")
            metadata_found = False

            # Check tables
            for table in rec_soup.find_all('table'):
                rows = table.find_all('tr')
                if len(rows) > 3:  # Has substantial content
                    print(f"  Found table with {len(rows)} rows")
                    # Print first few rows
                    for row in rows[:5]:
                        cells = row.find_all(['td', 'th'])
                        if len(cells) >= 2:
                            print(f"    {cells[0].get_text().strip()}: {cells[1].get_text().strip()[:50]}")
                            metadata_found = True

            if not metadata_found:
                # Try definition lists
                for dl in rec_soup.find_all('dl'):
                    dts = dl.find_all('dt')
                    dds = dl.find_all('dd')
                    if len(dts) > 0:
                        print(f"  Found definition list with {len(dts)} items")
                        for dt, dd in list(zip(dts, dds))[:5]:
                            print(f"    {dt.get_text().strip()}: {dd.get_text().strip()[:50]}")
                        metadata_found = True

    else:
        print("\n✗ No record links found in search results")

        # Check if there's any content
        print("\nPage content summary:")
        text = soup.get_text()
        print(f"  Text length: {len(text)}")
        print(f"  First 500 chars: {text[:500]}")

print("\n" + "=" * 60)
