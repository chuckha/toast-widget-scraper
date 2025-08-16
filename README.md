# Reservation Scraper (ToastTab)

Minimal Playwright script to check reservation availability.

Requirements
- Python 3.10+
- Playwright (Chromium)

Install
- pip install playwright
- playwright install chromium

Usage
- ./scrape.py [--url URL] [--days N] [--party-size N] [--date YYYY-MM-DD] [--start-date YYYY-MM-DD] [--out FILE] [--debug] [--tz TIMEZONE]

Examples
- ./scrape.py                                   # next 7 days from today
- ./scrape.py --date 2025-09-03                 # single date
- ./scrape.py --start-date 2025-09-01 --days 14 # 14-day range starting Sep 1
- ./scrape.py --party-size 2 --tz America/Los_Angeles
- ./scrape.py --debug                           # headful (easier to see what happens)

Output
- Writes availability.csv
- Also prints per-day summary, e.g.:
  2025-09-03 * → 5:30 PM, 7:30 PM, 9:00 PM
  (* means both target times were tested; listed values are available alternatives)

