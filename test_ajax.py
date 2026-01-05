#!/usr/bin/env python3
"""Test the real Ajax endpoint"""
import requests
import json

base_url = "https://tdc.thailis.or.th/tdc/"

print("Testing AjaxServerSideBrowse.php")
print("=" * 60)

# Test with DataTables parameters
url = f"{base_url}AjaxServerSideBrowse.php"
params = {
    'draw': 1,
    'start': 0,
    'length': 10,
    'search[value]': '',
    'search[regex]': 'false'
}

response = requests.get(url, params=params, timeout=30)
print(f"Status Code: {response.status_code}")
print(f"Content-Type: {response.headers.get('Content-Type')}")
print(f"Response Length: {len(response.text)}")

try:
    data = response.json()
    print(f"\n✓ Valid JSON!")
    print(f"\nKeys: {list(data.keys())}")

    if 'recordsTotal' in data:
        print(f"Total Records: {data['recordsTotal']}")

    if 'data' in data:
        print(f"Records in response: {len(data['data'])}")
        if len(data['data']) > 0:
            print(f"\nSample record:")
            print(json.dumps(data['data'][0], ensure_ascii=False, indent=2))

            # Save all data
            with open('ajax_response.json', 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print("\n✓ Saved full response to ajax_response.json")

            # Try to extract a detail URL from sample record
            sample = data['data'][0]
            print(f"\nSample record structure:")
            if isinstance(sample, list):
                print(f"  Type: Array with {len(sample)} elements")
                for i, item in enumerate(sample[:5]):
                    print(f"  [{i}]: {str(item)[:100]}")
            elif isinstance(sample, dict):
                print(f"  Type: Dictionary")
                for key, value in list(sample.items())[:5]:
                    print(f"  {key}: {str(value)[:100]}")

except Exception as e:
    print(f"\n✗ Error: {e}")
    print(f"Response text (first 500 chars):")
    print(response.text[:500])

print("\n" + "=" * 60)
