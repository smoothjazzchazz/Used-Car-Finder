"""
Cars & Bids past auctions scraper — single Playwright session, list-page DOM only.
"""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import quote_plus

from bs4 import BeautifulSoup
from playwright.sync_api import Page, sync_playwright

logger = logging.getLogger(__name__)

BASE_URL = "https://carsandbids.com"
PAST_AUCTIONS_PATH = "/past-auctions/"
LIST_SELECTOR = "ul.auctions-list.past-auctions"
ITEM_SELECTOR = "ul.auctions-list.past-auctions li.auction-item"

YEAR_RE = re.compile(r"(19\d{2}|20\d{2})")

# Realistic desktop Chrome UA (Cloudflare and similar WAFs often flag default Playwright UA)
_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_NAVIGATOR_WEBDRIVER_PATCH = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
"""


def _parse_money(text: str | None) -> int | None:
    if not text:
        return None
    cleaned = re.sub(r"[$,\s]", "", text.strip())
    if not cleaned.isdigit():
        return None
    return int(cleaned)


def _extract_prices_from_bid_bar(bid_bar) -> tuple[int | None, int | None]:
    """Parse sold_price / bid_price from .bid-bar (flat or nested ul.bid-stats / span.value)."""
    sold_price: int | None = None
    bid_price: int | None = None
    span = bid_bar.select_one("span.bid-value")
    raw = span.get_text() if span else ""
    full = bid_bar.get_text(separator=" ", strip=True)
    lower = full.lower()
    # Past-auctions list + search results: "Sold for", "Sold After for", etc.
    if "sold for" in lower or "sold after" in lower:
        sold_price = _parse_money(raw)
    if "bid to" in lower:
        bid_price = _parse_money(raw)
    return sold_price, bid_price


def _parse_auction_item(li) -> dict[str, Any] | None:
    hero = li.select_one("a.hero")
    title_link = li.select_one(".auction-title a")

    href = (hero.get("href") or "").strip() if hero else ""
    if not href and title_link:
        href = (title_link.get("href") or "").strip()

    title = (hero.get("title") or "").strip() if hero else ""
    if not title and title_link:
        title = (title_link.get("title") or "").strip() or title_link.get_text(strip=True)

    if not href:
        return None

    if href:
        url = BASE_URL + href if href.startswith("/") else href
    else:
        url = ""

    sub_el = li.select_one("p.auction-subtitle")
    subtitle = sub_el.get_text(strip=True) if sub_el else ""

    loc_el = li.select_one("p.auction-loc")
    status_text = loc_el.get_text(strip=True) if loc_el else ""

    sold_price: int | None = None
    bid_price: int | None = None
    bid_bar = li.select_one(".bid-bar")
    if bid_bar:
        sold_price, bid_price = _extract_prices_from_bid_bar(bid_bar)

    final_price = sold_price if sold_price is not None else bid_price

    year_m = YEAR_RE.search(title)
    year = int(year_m.group(0)) if year_m else None

    return {
        "url": url,
        "title": title,
        "subtitle": subtitle,
        "year": year,
        "final_price": final_price,
        "sold_price": sold_price,
        "bid_price": bid_price,
        "status_text": status_text,
        "source": "carsandbids",
    }


def _parse_items_from_html(html: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "lxml")
    items: list[dict[str, Any]] = []
    for li in soup.select(ITEM_SELECTOR):
        try:
            row = _parse_auction_item(li)
            if row and row.get("url"):
                items.append(row)
        except Exception as e:
            hero = li.select_one("a.hero")
            tl = li.select_one(".auction-title a")
            href = (hero.get("href") if hero else None) or (
                tl.get("href") if tl else None
            )
            tit = (
                (hero.get("title") or "").strip()
                if hero
                else (tl.get("title") or "").strip() if tl else ""
            )
            logger.error(
                "Failed to parse auction item: %s (url=%s, title=%s)",
                e,
                href,
                tit or None,
            )
    return items


def _scroll_passes(page: Page, passes: int = 3, pause_ms: int = 1500) -> None:
    for _ in range(passes):
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(pause_ms)


def _nudge_lazy_auction_rows(page: Page) -> None:
    """Scroll each list row into view so LazyLoad can populate bid bars and heroes."""
    page.evaluate(
        """() => {
            document.querySelectorAll('li.auction-item').forEach((el) => {
                el.scrollIntoView({ block: 'nearest', behavior: 'instant' });
            });
        }"""
    )
    page.wait_for_timeout(1200)


def _load_auction_list_page(
    page: Page,
    page_url: str,
    *,
    list_selector_timeout_ms: int = 120_000,
) -> None:
    page.goto(page_url, timeout=120_000, wait_until="domcontentloaded")
    page.wait_for_timeout(5000)
    page.wait_for_selector(LIST_SELECTOR, timeout=list_selector_timeout_ms)


def _scrape_list_url(
    page_url: str,
    *,
    max_scroll_cycles: int = 8,
    scroll_passes_per_cycle: int = 3,
    scroll_pause_ms: int = 1500,
    headless: bool = True,
    list_selector_timeout_ms: int = 120_000,
) -> list[dict[str, Any]]:
    """Load a Cars & Bids page with ``ul.auctions-list.past-auctions`` and parse all rows."""
    results: list[dict[str, Any]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            user_agent=_DEFAULT_USER_AGENT,
            viewport={"width": 1280, "height": 720},
            locale="en-US",
        )
        page = context.new_page()
        page.add_init_script(_NAVIGATOR_WEBDRIVER_PATCH)
        try:
            _load_auction_list_page(
                page, page_url, list_selector_timeout_ms=list_selector_timeout_ms
            )
            _nudge_lazy_auction_rows(page)
            results = _parse_items_from_html(page.content())
            prev_count = len(results)

            for _ in range(max_scroll_cycles):
                _scroll_passes(
                    page, passes=scroll_passes_per_cycle, pause_ms=scroll_pause_ms
                )
                page.wait_for_timeout(500)
                _nudge_lazy_auction_rows(page)
                batch = _parse_items_from_html(page.content())
                if len(batch) == prev_count:
                    break
                prev_count = len(batch)
                results = batch
        finally:
            context.close()
            browser.close()

    return results


def scrape_past_auctions(
    max_scroll_cycles: int = 8,
    scroll_passes_per_cycle: int = 3,
    scroll_pause_ms: int = 1500,
    headless: bool = True,
    list_selector_timeout_ms: int = 120_000,
) -> list[dict[str, Any]]:
    """
    Scrape completed auctions from /past-auctions/ using one browser session.
    Scrolls until no new items appear or max_scroll_cycles is reached.

    If the site presents a bot challenge (e.g. Cloudflare), try ``headless=False``
    or run from an environment that can pass the check; the DOM selectors in this
    module assume the real past-auctions list has loaded.
    """
    return _scrape_list_url(
        f"{BASE_URL}{PAST_AUCTIONS_PATH}",
        max_scroll_cycles=max_scroll_cycles,
        scroll_passes_per_cycle=scroll_passes_per_cycle,
        scroll_pause_ms=scroll_pause_ms,
        headless=headless,
        list_selector_timeout_ms=list_selector_timeout_ms,
    )


def scrape_search(
    query: str,
    *,
    max_scroll_cycles: int = 8,
    scroll_passes_per_cycle: int = 3,
    scroll_pause_ms: int = 1500,
    headless: bool = True,
    list_selector_timeout_ms: int = 120_000,
) -> list[dict[str, Any]]:
    """
    Scrape auction rows from the site search page, e.g.
    ``/search?q=2004+BMW+M3`` (same list markup as past auctions, often with
    ``show-all`` on the ``ul``).
    """
    q = quote_plus(query.strip())
    return _scrape_list_url(
        f"{BASE_URL}/search?q={q}",
        max_scroll_cycles=max_scroll_cycles,
        scroll_passes_per_cycle=scroll_passes_per_cycle,
        scroll_pause_ms=scroll_pause_ms,
        headless=headless,
        list_selector_timeout_ms=list_selector_timeout_ms,
    )


def scrape_cars_bids(
    limit: int | None = None,
    max_scroll_cycles: int = 8,
    headless: bool = True,
) -> list[dict[str, Any]]:
    """
    Backwards-compatible entry: scrape past auctions (list page only).

    ``limit`` slices the result list if set; scrolling still uses max_scroll_cycles.
    """
    rows = scrape_past_auctions(max_scroll_cycles=max_scroll_cycles, headless=headless)
    if limit is not None:
        return rows[:limit]
    return rows
