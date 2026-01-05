#!/usr/bin/env python3
"""
Test browser client with TDC website
"""
import yaml
from src.logger import setup_logger
from src.browser_client import BrowserClient
from bs4 import BeautifulSoup

# Load config
with open('config.yaml', 'r', encoding='utf-8') as f:
    config = yaml.safe_load(f)

# Setup logger
logger = setup_logger(config)

print("=" * 60)
print("Testing Browser Client with Selenium")
print("=" * 60)

# Create browser client (headless=False to see what's happening)
with BrowserClient(config, headless=False) as browser:

    # Test 1: Load browse page
    print("\n[1] Loading browse page...")
    url = f"{config['base_url']}BrowseDataTable.php?DocType=0"
    html = browser.get(url)

    if html:
        print(f"✓ Page loaded (length: {len(html)})")

        # Save HTML
        with open('browse_page_selenium.html', 'w', encoding='utf-8') as f:
            f.write(html)
        print("  Saved to browse_page_selenium.html")

        # Parse to look for data
        soup = BeautifulSoup(html, 'lxml')

        # Look for DataTable
        table = soup.find('table', {'id': 'browse-grid'})
        if table:
            print(f"  ✓ Found table #browse-grid")

            # Wait for DataTable to load
            print("\n[2] Waiting for DataTable to load...")
            if browser.wait_for_datatable_load('browse-grid'):
                print("  ✓ DataTable loaded")

                # Get updated HTML after DataTable loads
                html_after = browser.driver.page_source

                # Look for data rows
                soup_after = BeautifulSoup(html_after, 'lxml')
                table_after = soup_after.find('table', {'id': 'browse-grid'})

                if table_after:
                    rows = table_after.find_all('tr')
                    print(f"  Found {len(rows)} rows")

                    # Look for record links
                    links = []
                    for row in rows:
                        for a in row.find_all('a', href=True):
                            href = a['href']
                            if 'fullrs' in href or 'detail' in href:
                                links.append(href)

                    if links:
                        print(f"\n[3] Found {len(links)} record links!")
                        for i, link in enumerate(links[:5]):
                            print(f"  [{i+1}] {link}")

                        # Test first link
                        if len(links) > 0:
                            test_link = links[0]
                            if not test_link.startswith('http'):
                                test_link = f"{config['base_url']}{test_link}"

                            print(f"\n[4] Fetching sample record...")
                            print(f"  URL: {test_link}")

                            record_html = browser.get(test_link)
                            if record_html:
                                with open('sample_record_selenium.html', 'w', encoding='utf-8') as f:
                                    f.write(record_html)
                                print("  ✓ Saved to sample_record_selenium.html")

                                # Quick parse
                                rec_soup = BeautifulSoup(record_html, 'lxml')

                                # Look for title
                                title_elem = rec_soup.find('h1') or rec_soup.find('h2')
                                if title_elem:
                                    title = title_elem.get_text().strip()
                                    print(f"\n  Title: {title[:150]}")

                                # Look for metadata table
                                tables = rec_soup.find_all('table')
                                print(f"\n  Found {len(tables)} table(s)")
                                for idx, tbl in enumerate(tables[:2]):
                                    rows = tbl.find_all('tr')
                                    print(f"\n  Table {idx+1}: {len(rows)} rows")
                                    for row in rows[:5]:
                                        cells = row.find_all(['td', 'th'])
                                        if len(cells) >= 2:
                                            label = cells[0].get_text().strip()
                                            value = cells[1].get_text().strip()
                                            print(f"    {label}: {value[:60]}")
                    else:
                        print("  ✗ No record links found in table")

            else:
                print("  ✗ DataTable did not load")
        else:
            print("  ✗ Table #browse-grid not found")
    else:
        print("✗ Failed to load page")

print("\n" + "=" * 60)
print("Test Complete")
print("=" * 60)
