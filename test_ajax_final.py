#!/usr/bin/env python3
"""Test the real Ajax endpoint with token"""
import requests
from bs4 import BeautifulSoup
import json
import re

base_url = "https://tdc.thailis.or.th/tdc/"

print("Testing Real Ajax Endpoint")
print("=" * 60)

session = requests.Session()

# Step 1: Get a fresh xtoken from search submission
print("\n[1] Getting xtoken from search page...")
url = f"{base_url}search_result.php"
data = {
    'option': 'showresult',
    'search': 'test',
    's_option': 'basic',
    's_mode': 'any',
}

response = session.post(url, data=data, timeout=30)
print(f"Status: {response.status_code}")

# Extract xtoken
xtoken = None
if 'xtoken' in response.text:
    match = re.search(r'"xtoken"\s*:\s*"([^"]+)"', response.text)
    if match:
        xtoken = match.group(1)
        print(f"✓ Found xtoken: {xtoken}")

if not xtoken:
    print("✗ Could not find xtoken, trying without it...")

# Step 2: Call Ajax endpoint
print(f"\n[2] Calling Ajax endpoint...")

ajax_url = f"{base_url}AjaxServerSideListOfRelatedContributor.php"
ajax_data = {
    'draw': 1,
    'start': 0,
    'length': 10,
    'SelectInstitute_code': '0',
    'SelectDocType': '0',
    'SelectLevel': '',
    'Contributor': ''
}

if xtoken:
    ajax_data['xtoken'] = xtoken

response2 = session.post(ajax_url, data=ajax_data, timeout=30)
print(f"Status: {response2.status_code}")
print(f"Response length: {len(response2.text)}")

try:
    data = response2.json()
    print(f"✓ Valid JSON!")

    if isinstance(data, dict):
        print(f"\nKeys: {list(data.keys())}")

        if 'recordsTotal' in data:
            print(f"Total Records: {data['recordsTotal']}")

        if 'data' in data:
            print(f"Records in response: {len(data['data'])}")

            if len(data['data']) > 0:
                print(f"\nSample record:")
                sample = data['data'][0]
                print(json.dumps(sample, ensure_ascii=False, indent=2))

                # Save full response
                with open('ajax_final_response.json', 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                print(f"\n✓ Saved to ajax_final_response.json")

                # Try to extract record detail URL
                if isinstance(sample, list):
                    print(f"\nRecord structure: Array with {len(sample)} elements")
                    for i, elem in enumerate(sample[:8]):
                        print(f"  [{i}]: {str(elem)[:200]}")
                        # Look for links
                        if 'fullrs' in str(elem) or 'Item_Id' in str(elem):
                            print(f"    ^ Might contain record link!")
    else:
        print(f"Response: {data}")

except Exception as e:
    print(f"✗ Error: {e}")
    print(f"Response: {response2.text[:500]}")

print("\n" + "=" * 60)
