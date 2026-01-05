#!/usr/bin/env python3
"""Quick test script to check API responses"""
import requests
import json

base_url = "https://tdc.thailis.or.th/tdc/"

print("=" * 60)
print("Testing TDC API Endpoints")
print("=" * 60)

# Test 1: BrowseDataTable.php
print("\n[1] Testing BrowseDataTable.php...")
url1 = f"{base_url}BrowseDataTable.php"
params1 = {
    'DocType': 0,
    'draw': 1,
    'start': 0,
    'length': 10
}
response1 = requests.get(url1, params=params1, timeout=30)
print(f"Status Code: {response1.status_code}")
print(f"Content-Type: {response1.headers.get('Content-Type')}")
print(f"Response Length: {len(response1.text)}")
print(f"First 500 chars:\n{response1.text[:500]}")

# Try to parse as JSON
try:
    data = response1.json()
    print(f"\n✓ Valid JSON!")
    print(f"Keys: {list(data.keys())}")
    if 'data' in data:
        print(f"Number of records: {len(data['data'])}")
        if len(data['data']) > 0:
            print(f"Sample record: {json.dumps(data['data'][0], ensure_ascii=False, indent=2)}")
except:
    print("\n✗ Not valid JSON - it's HTML")
    with open('datatables_response.html', 'w', encoding='utf-8') as f:
        f.write(response1.text)
    print("Saved to datatables_response.html")

# Test 2: Try with POST
print("\n[2] Testing BrowseDataTable.php with POST...")
response2 = requests.post(url1, data=params1, timeout=30)
print(f"Status Code: {response2.status_code}")
print(f"First 500 chars:\n{response2.text[:500]}")

# Test 3: Search results
print("\n[3] Testing search results page...")
url3 = f"{base_url}result.php"
params3 = {'query': 'test'}
response3 = requests.get(url3, params=params3, timeout=30)
print(f"Status Code: {response3.status_code}")
print(f"Response Length: {len(response3.text)}")

if response3.status_code == 200:
    # Look for record links
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(response3.text, 'lxml')

    # Find links to detail pages
    detail_links = []
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'fullrs' in href or 'detail' in href or 'record' in href:
            detail_links.append(href)

    if detail_links:
        print(f"\nFound {len(detail_links)} detail links!")
        print("Sample links:")
        for link in detail_links[:5]:
            print(f"  - {link}")
    else:
        print("\nNo detail links found")

print("\n" + "=" * 60)
print("Test Complete")
print("=" * 60)
