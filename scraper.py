#!/usr/bin/env python3
"""
Web scraper for extracting tender links from verejna-soutez.cz
"""

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urlunparse
import time
import sys


def transform_url(url):
    """
    Transform URL by adding /full-text before query parameters
    
    Example:
        Input:  https://www.verejna-soutez.cz/p/dv/ID?sp=123
        Output: https://www.verejna-soutez.cz/p/dv/ID/full-text?sp=123
    """
    parsed = urlparse(url)
    path = parsed.path
    
    # Add /full-text to the path if not already present
    if not path.endswith('/full-text'):
        path = path.rstrip('/') + '/full-text'
    
    # Reconstruct the URL
    new_url = urlunparse((
        parsed.scheme,
        parsed.netloc,
        path,
        parsed.params,
        parsed.query,
        parsed.fragment
    ))
    
    return new_url


def extract_tender_link(html_content):
    """
    Extract the tender link (href) from the HTML content
    
    Looks for <a> tags with text containing "odkaz na zakázku"
    """
    soup = BeautifulSoup(html_content, 'lxml')
    
    # Find all anchor tags
    links = soup.find_all('a', href=True)
    
    for link in links:
        # Check if the link text contains "odkaz na zakázku"
        if 'odkaz na zakázku' in link.get_text().lower():
            return link['href']
    
    return None


def create_driver():
    """
    Create and configure a Selenium WebDriver
    """
    chrome_options = Options()
    chrome_options.add_argument('--headless')  # Run in background
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver


def fetch_page(driver, url, timeout=30):
    """
    Fetch the web page content using Selenium (executes JavaScript)
    """
    try:
        driver.get(url)
        
        # Wait for the page to load - wait for anchor tags to appear
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.TAG_NAME, "a"))
        )
        
        # Give extra time for JavaScript to render
        time.sleep(3)
        
        return driver.page_source
    except Exception as e:
        print(f"Error fetching {url}: {e}", file=sys.stderr)
        return None


def process_url(driver, original_url):
    """
    Process a single URL: transform it, fetch the page, and extract the tender link
    """
    print(f"\n{'='*80}")
    print(f"Processing: {original_url}")
    print(f"{'='*80}")
    
    # Transform the URL
    full_text_url = transform_url(original_url)
    print(f"Transformed URL: {full_text_url}")
    
    # Fetch the page
    print("Fetching page (executing JavaScript)...")
    html_content = fetch_page(driver, full_text_url)
    
    if not html_content:
        print("❌ Failed to fetch the page")
        return None
    
    print("✓ Page fetched successfully")
    
    # Extract the tender link
    print("Extracting tender link...")
    tender_link = extract_tender_link(html_content)
    
    if tender_link:
        print(f"✓ Tender link found: {tender_link}")
        return tender_link
    else:
        print("❌ No tender link found")
        return None


def main():
    """
    Main function to process all URLs from urls.txt
    """
    print("Starting web scraper for verejna-soutez.cz")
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
    
    # Create browser driver
    print("Initializing browser...")
    driver = create_driver()
    
    try:
        # Process each URL
        results = []
        for i, url in enumerate(urls, 1):
            print(f"\n[{i}/{len(urls)}]")
            tender_link = process_url(driver, url)
            
            results.append({
                'original_url': url,
                'tender_link': tender_link
            })
            
            # Be polite: add a small delay between requests
            if i < len(urls):
                time.sleep(2)
        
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
        
    finally:
        # Always close the browser
        print("\nClosing browser...")
        driver.quit()


if __name__ == '__main__':
    main()
