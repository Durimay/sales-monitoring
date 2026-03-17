#!/usr/bin/env python3
"""
Web scraper for verejna-soutez.cz using API calls (no browser needed)
Perfect for Power Automate pipelines - no Selenium/Docker required
"""

import requests
import sys
from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
import json


def extract_tender_id(url):
    """
    Extract the tender UUID from the URL
    Example: https://www.verejna-soutez.cz/p/dv/1af42039-c009-4d47-bd18-5a70388539a8?...
    Returns: 1af42039-c009-4d47-bd18-5a70388539a8
    """
    parsed = urlparse(url)
    path_parts = parsed.path.strip('/').split('/')
    
    # The UUID is the last part of the path (before /full-text if present)
    for part in reversed(path_parts):
        if part and part != 'full-text':
            return part
    
    return None


def extract_customer_profile_id(url):
    """
    Extract the sp (customer search profile ID) from URL query parameters
    Example: ?sp=2537583 -> 2537583
    """
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    
    if 'sp' in params and params['sp']:
        return params['sp'][0]
    
    return None


def get_tender_details_via_api(tender_id, customer_profile_id=None, exclude_full_text=False):
    """
    Fetch tender details using the official API endpoint.
    When exclude_full_text=True, uses excludeFields:["fullText"] instead of restrictToFields.
    """
    api_url = f"https://www.verejna-soutez.cz/api/tender/{tender_id}"
    
    # Construct the payload as seen in the network request
    payload = {
        "tenderSearchApiDto": {
            "searchContext": "cs",
            "sourceContext": "STANDARD",
            "filters": {
                "currencyAmountRanges": {},
                "dateRanges": {},
                "excludingQueries": {},
                "fixedSearchFilterValues": {
                    "TENDER_STATUS": "ONLY_ACTIVE_TENDERS"
                },
                "flags": {},
                "matchingQueries": {},
                "regions": [],
                "selectedValues": {
                    "typeOfDocument": {
                        "selectedValues": [
                            "TENDER",
                            "PRIOR_INFORMATION",
                            "CORRECTION_CANCELLATION",
                            "RESULT",
                            "OTHER_INFORMATION",
                            "CORRECTION",
                            "CANCELLATION"
                        ],
                        "negate": False
                    }
                },
                "singleSelectExcludeNulls": {}
            },
            "languageId": "cs"
        },
        "fieldVisibilityRange": "NORMAL",
        **({
            "excludeFields": ["fullText"]
        } if exclude_full_text else {
            "restrictToFields": [
                "fullText",
                "inconsistentSourceData"
            ]
        })
    }
    
    # Add customer profile ID if available
    if customer_profile_id:
        payload["tenderSearchApiDto"]["customerSearchProfileIds"] = [customer_profile_id]
    
    try:
        # Create a session to handle cookies
        session = requests.Session()
        
        # First, visit the main site to get initial cookies
        print(f"  Getting cookies from main site...")
        session.get('https://www.verejna-soutez.cz/', headers={
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36'
        }, timeout=10)
        
        # Then visit the specific tender page
        page_url = f'https://www.verejna-soutez.cz/p/dv/{tender_id}/full-text'
        print(f"  Getting XSRF token from: {page_url}")
        
        page_response = session.get(page_url, headers={
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
        }, timeout=10)
        
        # Debug: print all cookies
        print(f"  Cookies received: {list(session.cookies.keys())}")
        
        # Extract XSRF-TOKEN from cookies
        xsrf_token = session.cookies.get('XSRF-TOKEN')
        
        # If not in cookies, try to extract from page HTML
        if not xsrf_token:
            print(f"  XSRF-TOKEN not in cookies, searching in HTML...")
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(page_response.text, 'lxml')
            
            # Look for XSRF token in meta tags or scripts
            meta_csrf = soup.find('meta', {'name': 'csrf-token'})
            if meta_csrf:
                xsrf_token = meta_csrf.get('content')
                print(f"  ✓ Found XSRF token in meta tag")
            else:
                # Generate a UUID-like token (as fallback)
                import uuid
                xsrf_token = str(uuid.uuid4())
                print(f"  Using generated token (may not work): {xsrf_token[:20]}...")
                
                # Set it as a cookie manually
                session.cookies.set('XSRF-TOKEN', xsrf_token, domain='www.verejna-soutez.cz', path='/')
        else:
            print(f"  ✓ XSRF-TOKEN obtained: {xsrf_token[:20]}...")
        
        # Now make the API request with XSRF token
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'cs-CZ,cs;q=0.9,en;q=0.8',
            'Content-Type': 'application/json',
            'Origin': 'https://www.verejna-soutez.cz',
            'Referer': page_url,
            'X-Xsrf-Token': xsrf_token,  # CRITICAL: CSRF token in header
            'sec-ch-ua': '"Not(A:Brand";v="8", "Chromium";v="144", "Google Chrome";v="144"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"macOS"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-origin'
        }
        
        print(f"  API URL: {api_url}")
        response = session.post(api_url, json=payload, headers=headers, timeout=15)
        
        if response.status_code == 200:
            print(f"  ✓ API response received")
            return response.json()
        else:
            print(f"  ✗ API returned status {response.status_code}")
            return None
            
    except Exception as e:
        print(f"  ✗ API error: {e}")
        return None


def extract_tender_link_from_response(data):
    """
    Extract the TenderArena link from the API response
    The link is in the 'fullText' field as HTML
    """
    if not data:
        return None
    
    # Get the fullText field which contains HTML
    full_text = data.get('fullText', '')
    
    if not full_text:
        return None
    
    # Parse HTML and find the link with "odkaz na zakázku"
    soup = BeautifulSoup(full_text, 'lxml')
    links = soup.find_all('a', href=True)
    
    for link in links:
        link_text = link.get_text().lower()
        href = link['href']
        
        # Look for TenderArena links or links with "odkaz na zakázku" text
        if 'odkaz na zakázku' in link_text or 'tenderarena.cz' in href:
            return href
    
    return None


def extract_zakazka_id(tender_link):
    """
    Extract the zakazka ID from a TenderArena URL
    Example: https://tenderarena.cz/#/dodavatel/seznam-profilu-zadavatelu/detail/Z0001207/zakazka/860999
    Returns: 860999
    """
    parts = tender_link.rstrip('/').split('/')
    try:
        zakazka_index = parts.index('zakazka')
        return parts[zakazka_index + 1]
    except (ValueError, IndexError):
        return None


def get_zakazka_dokumenty(zakazka_id):
    """
    Fetch zakazka details from TenderArena API and return the dokumenty array
    """
    api_url = f"https://api.tenderarena.cz/ta/profil/detail-zakazky/{zakazka_id}"
    print(f"  Calling TenderArena API: {api_url}")
    try:
        response = requests.get(api_url, headers={
            'Accept': 'application/json',
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36'
        }, timeout=15)
        if response.status_code == 200:
            data = response.json()
            return data.get('dokumenty')
        else:
            print(f"  ✗ TenderArena API returned status {response.status_code}")
            return None
    except Exception as e:
        print(f"  ✗ TenderArena API error: {e}")
        return None


def process_url_api(url):
    """
    Process URL using API approach
    """
    print(f"\n{'='*80}")
    print(f"Processing: {url}")
    print(f"{'='*80}")
    
    # Extract tender UUID
    tender_id = extract_tender_id(url)
    if not tender_id:
        print("❌ Could not extract tender ID from URL")
        return None
    
    print(f"Tender ID: {tender_id}")
    
    # Extract customer profile ID (optional)
    customer_profile_id = extract_customer_profile_id(url)
    if customer_profile_id:
        print(f"Customer Profile ID: {customer_profile_id}")
    
    # Get data via API
    print("Fetching tender data via API...")
    data = get_tender_details_via_api(tender_id, customer_profile_id)
    
    if not data:
        print("❌ Failed to fetch data from API")
        return None
    
    # Extract TenderArena link
    print("Extracting tender link...")
    tender_link = extract_tender_link_from_response(data)
    
    if tender_link:
        print(f"✓ Tender link found: {tender_link}")
    else:
        print("❌ No TenderArena link found in response")

    # Second API call: fetch full tender data (excluding fullText)
    print("Fetching full tender data (excluding fullText)...")
    attachmentsData = get_tender_details_via_api(tender_id, customer_profile_id, exclude_full_text=True)

    if attachmentsData:
        attachments_obj = attachmentsData.get('attachments')
        if attachments_obj and attachments_obj.get('attachments'):
            attachments = attachments_obj['attachments']
            print(f"\n✓ Attachments ({len(attachments)} item(s)):")
            print(json.dumps(attachments, ensure_ascii=False, indent=2))
        else:
            print("  No attachments found")

        source_url = attachmentsData.get('sourceUrl')
        if source_url and not tender_link:
            tender_link = source_url
            print(f"✓ Source URL from data: {tender_link}")
    else:
        print("❌ Failed to fetch full tender data")

    return tender_link


def main():
    """
    Main function
    """
    print("Starting API-based web scraper for verejna-soutez.cz")
    print("=" * 80)
    
    # Read URLs from file
    try:
        with open('urls.txt', 'r') as f:
            urls = [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print("Error: urls.txt file not found")
        sys.exit(1)
    
    if not urls:
        print("No URLs found in urls.txt")
        sys.exit(1)
    
    print(f"Found {len(urls)} URL(s) to process\n")
    
    # Process each URL
    results = []
    for i, url in enumerate(urls, 1):
        print(f"\n[{i}/{len(urls)}]")
        tender_link = process_url_api(url)
        
        results.append({
            'original_url': url,
            'tender_link': tender_link
        })
    
    # Print summary
    print(f"\n\n{'='*80}")
    print("SUMMARY")
    print(f"{'='*80}")
    
    for i, result in enumerate(results, 1):
        print(f"\n{i}. Original URL: {result['original_url']}")
        if result['tender_link']:
            print(f"   Tender Link: {result['tender_link']}")
        else:
            print(f"   Tender Link: Not found")
    
    # Save results to a file
    with open('results.txt', 'w') as f:
        for result in results:
            if result['tender_link']:
                f.write(f"{result['tender_link']}\n")
    
    print(f"\n✓ Results saved to results.txt")


if __name__ == '__main__':
    main()
