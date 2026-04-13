from playwright.sync_api import sync_playwright
import re
import time

BASE_URL = "https://carsandbids.com"


# -----------------------------
# HELPERS
# -----------------------------
def extract_year_from_url(url: str):
    match = re.search(r"/(19\d{2}|20\d{2})-", url)
    return int(match.group(1)) if match else None


def parse_quick_facts(page):
    """
    Extract structured key/value vehicle metadata from:
    .cnb-details-quick-facts
    """

    facts = {}


    try:
        page.wait_for_selector(".cnb-details-quick-facts", timeout=10000)
    except:
        return facts

    container = page.query_selector(".cnb-details-quick-facts")
    if not container:
        return facts

    dts = container.query_selector_all("dt")
    dds = container.query_selector_all("dd")

    for dt, dd in zip(dts, dds):
        key = dt.inner_text().strip().lower()
        value = dd.inner_text().strip()
        facts[key] = value

    return facts



def extract_sold_price(page):
    """

    Reliable sold price extraction from page text
    """

    text = page.inner_text("body")

    patterns = [
        r"Sold for \$([\d,]+)",
        r"Sale Price:\s*\$([\d,]+)",
        r"Winning Bid:\s*\$([\d,]+)"

    ]


    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1).replace(",", ""))

    return None


# -----------------------------

# GET LISTING LINKS (HOME PAGE)
# -----------------------------
def get_listing_links(page, limit=20):
    links = set()

    page.goto(BASE_URL, timeout=60000)
    page.wait_for_timeout(5000)

    # force lazy load
    page.mouse.wheel(0, 4000)
    page.wait_for_timeout(2000)

    anchors = page.query_selector_all("a")

    for a in anchors:
        href = a.get_attribute("href")

        if href and "/auctions/" in href:
            full_url = BASE_URL + href if href.startswith("/") else href
            links.add(full_url)

        if len(links) >= limit:
            break


    return list(links)


# -----------------------------
# SCRAPE SINGLE LISTING
# -----------------------------

def scrape_listing(page, url: str):
    page.goto(url, timeout=60000)
    page.wait_for_timeout(2000)

    facts = parse_quick_facts(page)
    sold_price = extract_sold_price(page)


    data = {

        "url": url,
        "title": page.title(),
        "year": extract_year_from_url(url),

        # structured fields
        "make": facts.get("make"),
        "model": facts.get("model"),
        "mileage": facts.get("mileage"),
        "engine": facts.get("engine"),
        "drivetrain": facts.get("drivetrain"),
        "transmission": facts.get("transmission"),
        "location": facts.get("location"),
        "seller_type": facts.get("seller type"),

        "sold_price": sold_price,
        "source": "carsandbids"
    }

    return data


# -----------------------------

# MAIN ENTRY
# -----------------------------
def scrape_cars_bids(limit=10):
    print(f"Scraping Cars & Bids (limit={limit})...")

    results = []


    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        links = get_listing_links(page, limit=limit)

        print(f"Found {len(links)} listings")


        for i, url in enumerate(links):

            print(f"[{i+1}/{len(links)}] {url}")


            try:
                data = scrape_listing(page, url)


                # keep only sold listings
                if data["sold_price"]:
                    results.append(data)

            except Exception as e:
                print(f"Failed: {url} -> {e}")


            time.sleep(1.2)  # rate limiting

        browser.close()

    return results
