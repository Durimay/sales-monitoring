# Sales Monitoring - Web Scraper

A Python web scraper for extracting tender links from verejna-soutez.cz pages.

## Features

- Transforms URLs by adding `/full-text` parameter
- Fetches web pages from verejna-soutez.cz
- Extracts tender links (TenderArena links) from the HTML
- Processes multiple URLs from a file
- Saves results to a text file

## Installation

1. Create a virtual environment (optional but recommended):
```bash
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. Add your URLs to `urls.txt` (one URL per line)

2. Run the scraper:
```bash
python scraper.py
```

3. Check the results in `results.txt`

## How it works

1. **URL Transformation**: Takes URLs like:
   ```
   https://www.verejna-soutez.cz/p/dv/ID?params
   ```
   And transforms them to:
   ```
   https://www.verejna-soutez.cz/p/dv/ID/full-text?params
   ```

2. **Page Fetching**: Downloads the HTML content from the transformed URL

3. **Link Extraction**: Finds anchor tags containing "odkaz na zakázku" and extracts the href (TenderArena link)

4. **Results**: Saves all extracted links to `results.txt`

## Example

Input URL in `urls.txt`:
```
https://www.verejna-soutez.cz/p/dv/1af42039-c009-4d47-bd18-5a70388539a8?sp=2537583&date=2026-01-30T09:17:51
```

Expected output in `results.txt`:
```
https://tenderarena.cz/#/dodavatel/seznam-profilu-zadavatelu/detail/Z0002371/zakazka/860805
```

## Notes

- The scraper includes a 2-second delay between requests to be respectful to the server
- Make sure you have permission to scrape the website
- User-Agent header is set to avoid being blocked
