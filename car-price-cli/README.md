# Car Price CLI

A small Python tool to scrape **Cars & Bids** listing pages with [Playwright](https://playwright.dev/python/) (Chromium). It can search by vehicle terms (for example `2004 BMW M3`) or scrape the global past-auctions feed.

## Requirements

- Python 3.10+ recommended
- Network access to [carsandbids.com](https://carsandbids.com)

## Setup

From this directory (`car-price-cli`):

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

## Running the CLI

The package expects to be run with the project root on `PYTHONPATH` so imports like `src.cli` resolve. From `car-price-cli`:

**Windows (PowerShell)**

```powershell
$env:PYTHONPATH = "."
python -m src search 2004 BMW M3
```

**macOS / Linux**

```bash
export PYTHONPATH=.
python -m src search "2004 BMW M3"
```

You can also run the module directly:

```bash
python -m src.cli search 2004 BMW M3
```

### Commands

| Command | Description |
|--------|-------------|
| `search WORD [WORD ...]` | Opens the site search (`/search?q=...`), scrolls the results list, and prints each auction row (title, subtitle, year, prices, end date, URL). |
| `past` | Scrapes the main past-auctions page (`/past-auctions/`). |

### Options (both commands)

| Option | Meaning |
|--------|---------|
| `--json` | Print results as a JSON array instead of plain text. |
| `--max-scroll-cycles N` | How many times to scroll to load more rows (default `8`). Increase if the list is long. |
| `--no-headless` | Show the Chromium window. Useful if automated access is challenged. |
| `-v`, `--verbose` | Enable debug logging for parse errors. |

### Examples

```bash
# Search and print readable listings
python -m src search 2015 Porsche 911

# Same search, machine-readable JSON
python -m src search 2015 Porsche 911 --json

# Past auctions index (all categories)
python -m src past

# More scrolling for very long result lists
python -m src search Ford F-150 --max-scroll-cycles 12
```

## Python API

You can import the scrapers from code:

```python
from src.ingestion.cars_bids import scrape_search, scrape_past_auctions

rows = scrape_search("2004 BMW M3", max_scroll_cycles=8, headless=True)
rows = scrape_past_auctions(max_scroll_cycles=8, headless=True)
```

Each item is a dict with fields such as `url`, `title`, `subtitle`, `year`, `final_price`, `sold_price`, `bid_price`, `status_text`, and `source`.

## Notes

- Scraping is polite to the site: one browser session per run, list pages only (no per-auction tab spam). Respect Cars & Bids’ terms of use.
- If a Cloudflare or similar challenge appears, try `--no-headless` or run from a normal desktop network.
