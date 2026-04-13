from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import re
import time


BASE_URL = "https://carsandbids.com"


# -----------------------------
# HELPERS
# -----------------------------
def extract_year_make_model(text):
    """
    Very simple heuristic parser.
    You will improve this later in normalization layer.
    """
    year_match = re.search(r"(19\d{2}|20\d{2})", text)
    year = int(year_match.group()) if year_match else None

    return year


# -----------------------------
# GET LISTING LINKS
# -----------------------------
def get_listing_links(limit=20):
    links = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        page.goto(f"{BASE_URL}", timeout=60000)


        # Give time for JS to render
        page.wait_for_timeout(5000)


        # Scroll to force lazy loading
        page.mouse.wheel(0, 3000)
        page.wait_for_timeout(2000)

        # Grab ALL links and filter manually
        anchors = page.query_selector_all("a")

        for a in anchors:
            href = a.get_attribute("href")

            if href and "/auctions/" in href:
                full_url = BASE_URL + href if href.startswith("/") else href

                if full_url not in links:
                    links.append(full_url)

            if len(links) >= limit:
                break

        browser.close()

    return links



# -----------------------------
# SCRAPE SINGLE LISTING
# -----------------------------
def scrape_listing(url):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        page.goto(url, timeout=60000)

        page.wait_for_timeout(3000)

        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        title = soup.title.text if soup.title else ""

        # Sold price extraction (heuristic)
        text = soup.get_text(" ", strip=True)

        sold_price = None
        price_match = re.search(r"Sold for \$([\d,]+)", text)
        if price_match:
            sold_price = int(price_match.group(1).replace(",", ""))

        # fallback: "winning bid"
        if not sold_price:
            bid_match = re.search(r"\$([\d,]+)", text)
            if bid_match:
                sold_price = int(bid_match.group(1).replace(",", ""))

        year = extract_year_make_model(title)

        data = {

            "url": url,
            "title": title,
            "year": year,
            "sold_price": sold_price,
            "source": "carsandbids"
        }

        browser.close()
        return data


# -----------------------------
# MAIN SCRAPER ENTRY

# -----------------------------
def scrape_cars_bids(limit=10):
    print(f"Scraping Cars & Bids (limit={limit})...")

    links = get_listing_links(limit=limit)

    results = []

    for i, url in enumerate(links):
        print(f"[{i+1}/{len(links)}] {url}")

        try:

            data = scrape_listing(url)
            if data["sold_price"]:
                results.append(data)

        except Exception as e:
            print(f"Failed: {url} -> {e}")

        time.sleep(1.5)  # IMPORTANT: rate limiting

    return results
