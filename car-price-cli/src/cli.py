"""Command-line interface for Cars & Bids scraping."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from src.ingestion.cars_bids import scrape_past_auctions, scrape_search


def _money(v: int | None) -> str:
    if v is None:
        return "n/a"
    return f"${v:,}"


def _print_listings(rows: list[dict]) -> None:
    for i, row in enumerate(rows, start=1):
        print(f"{i}. {row.get('title', '')}")
        sub = row.get("subtitle") or ""
        if sub:
            print(f"   {sub}")
        print(
            f"   Year: {row.get('year')} | "
            f"Final: {_money(row.get('final_price'))} | "
            f"Sold: {_money(row.get('sold_price'))} | "
            f"Bid: {_money(row.get('bid_price'))}"
        )
        st = row.get("status_text") or ""
        if st:
            print(f"   {st}")
        print(f"   {row.get('url', '')}")
        print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scrape Cars & Bids listing pages (search or past auctions)."
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Log parse errors and debug info.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_search = sub.add_parser(
        "search",
        help="Search by car terms (e.g. 2004 BMW M3).",
    )
    p_search.add_argument(
        "query",
        nargs="+",
        metavar="WORD",
        help='Search words, e.g. 2004 BMW M3 (builds /search?q=...)',
    )
    p_search.add_argument(
        "--json",
        action="store_true",
        help="Print JSON array instead of text.",
    )
    p_search.add_argument(
        "--max-scroll-cycles",
        type=int,
        default=8,
        help="Max infinite-scroll rounds (default: 8).",
    )
    p_search.add_argument(
        "--no-headless",
        action="store_true",
        help="Run Chromium with a visible window (helps some bot checks).",
    )

    p_past = sub.add_parser(
        "past",
        help="Scrape the global past-auctions page.",
    )
    p_past.add_argument(
        "--json",
        action="store_true",
        help="Print JSON array instead of text.",
    )
    p_past.add_argument(
        "--max-scroll-cycles",
        type=int,
        default=8,
        help="Max infinite-scroll rounds (default: 8).",
    )
    p_past.add_argument(
        "--no-headless",
        action="store_true",
        help="Run Chromium with a visible window.",
    )

    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING)

    headless = not getattr(args, "no_headless", False)
    max_scroll = args.max_scroll_cycles

    if args.command == "search":
        query = " ".join(args.query)
        rows = scrape_search(
            query,
            max_scroll_cycles=max_scroll,
            headless=headless,
        )
    else:
        rows = scrape_past_auctions(
            max_scroll_cycles=max_scroll,
            headless=headless,
        )

    if getattr(args, "json", False):
        print(json.dumps(rows, indent=2))
    else:
        print(f"Found {len(rows)} listing(s).\n")
        _print_listings(rows)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
