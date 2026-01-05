#!/usr/bin/env python3
"""
Test updated parser with Dublin Core meta tags
"""
import yaml
from src.logger import setup_logger
from src.parser import MetadataParser
import json

# Load config
with open('config.yaml', 'r', encoding='utf-8') as f:
    config = yaml.safe_load(f)

# Setup logger
logger = setup_logger(config)

print("=" * 60)
print("Testing Updated Parser")
print("=" * 60)

# Load sample HTML
with open('record_detail_sample.html', 'r', encoding='utf-8') as f:
    html = f.read()

print(f"\nParsing sample record HTML...")

# Initialize parser
parser = MetadataParser(config)

# Parse record
metadata = parser.parse_record_detail(html, '177997',
    'https://tdc.thailis.or.th/tdc/browse.php?option=show&browse_type=title&titleid=177997')

if metadata:
    print(f"✓ Successfully parsed metadata!")
    print(f"\nExtracted {len(metadata)} fields:")
    print("=" * 60)

    for key, value in metadata.items():
        if isinstance(value, list):
            print(f"{key}:")
            for item in value:
                print(f"  - {item}")
        else:
            print(f"{key}: {value}")

    print("=" * 60)

    # Save to JSON
    with open('parsed_metadata.json', 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    print(f"\n✓ Saved to parsed_metadata.json")

else:
    print("✗ Failed to parse metadata")

print("\n" + "=" * 60)
