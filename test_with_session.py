#!/usr/bin/env python3
"""Test Ajax with proper session and token"""
import requests
from bs4 import BeautifulSoup
import json
import re

base_url = "https://tdc.thailis.or.th/tdc/"

print("Testing with Session and Token")
print("=" * 60)

# Create a session to maintain cookies
session = requests.Session()

# Step 1: Load the browse page to get session/token
print("\n[1] Loading browse page to get session...")
browse_url = f"{base_url}BrowseDataTable.php?DocType=0"
response = session.get(browse_url, timeout=30)
print(f"Status: {response.status_code}")

# Try to extract token from HTML
soup = BeautifulSoup(response.text, 'lxml')

# Look for token in various places
token = None
# Check for hidden input fields
for input_tag in soup.find_all('input', type='hidden'):
    if 'token' in input_tag.get('name', '').lower():
        token = input_tag.get('value')
        print(f"Found token in hidden input: {token}")
        break

# Check in script tags
if not token:
    for script in soup.find_all('script'):
        if script.string:
            token_match = re.search(r'token[\'"\s:=]+([a-f0-9]{32,})', script.string, re.I)
            if token_match:
                token = token_match.group(1)
                print(f"Found token in script: {token}")
                break

# Step 2: Now try Ajax call with session
print("\n[2] Calling Ajax endpoint with session...")
ajax_url = f"{base_url}AjaxServerSideBrowse.php"
params = {
    'draw': 1,
    'start': 0,
    'length': 10
}

if token:
    params['token'] = token

response2 = session.get(ajax_url, params=params, timeout=30)
print(f"Status: {response2.status_code}")
print(f"Response length: {len(response2.text)}")

try:
    data = response2.json()

    if isinstance(data, str):
        print(f"Response: {data}")
    else:
        print(f"✓ Got valid data!")
        print(f"Keys: {list(data.keys())}")

        if 'recordsTotal' in data:
            print(f"Total Records: {data['recordsTotal']}")

        if 'data' in data and len(data['data']) > 0:
            print(f"Records: {len(data['data'])}")
            print(f"\nSample record:")
            print(json.dumps(data['data'][0], ensure_ascii=False, indent=2))

            with open('ajax_response_with_session.json', 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print("\n✓ Saved to ajax_response_with_session.json")

except Exception as e:
    print(f"Error: {e}")
    print(f"Response: {response2.text[:500]}")

# Step 3: Alternative - try to parse data directly from browse page HTML
print("\n[3] Trying to parse data from browse page HTML...")
# Look for table with data
tables = soup.find_all('table', {'id': re.compile('browse|grid', re.I)})
print(f"Found {len(tables)} tables")

for table in tables:
    rows = table.find_all('tr')
    print(f"  Table has {len(rows)} rows")
    if len(rows) > 1:
        # Get headers
        headers = []
        header_row = rows[0]
        for th in header_row.find_all(['th', 'td']):
            headers.append(th.get_text().strip())
        print(f"  Headers: {headers}")

        # Get first data row
        if len(rows) > 1:
            first_data = rows[1]
            cells = [td.get_text().strip() for td in first_data.find_all('td')]
            print(f"  First row: {cells[:5]}")

print("\n" + "=" * 60)
