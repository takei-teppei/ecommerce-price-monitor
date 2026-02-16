"""
E-Commerce Price Monitor
========================
Scrapes product prices from Amazon.co.jp and Rakuten,
tracks price changes over time, and exports results to CSV.

Usage:
    python price_monitor.py --config products.json
    python price_monitor.py --config products.json --schedule hourly
"""

import argparse
import csv
import json
import logging
import os
import random
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import NewType

import requests
from bs4 import BeautifulSoup

Url = NewType("Url", str)
Price = NewType("Price", int)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

HEADERS_LIST = [
    {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ja-JP,ja;q=0.9,en;q=0.8",
    },
    {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/119.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ja-JP,ja;q=0.9",
    },
]


@dataclass
class Product:
    name: str
    url: Url
    source: str  # "amazon" or "rakuten"
    css_selector: str = ""


@dataclass
class PriceRecord:
    product_name: str
    source: str
    url: str
    price: int
    currency: str
    timestamp: str


@dataclass
class MonitorConfig:
    products: list[Product] = field(default_factory=list)
    output_dir: str = "output"
    delay_seconds: tuple[float, float] = (2.0, 5.0)


def load_config(config_path: str) -> MonitorConfig:
    path = Path(config_path)
    if not path.exists():
        logger.error("Config file not found: %s", config_path)
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    products = [
        Product(
            name=p["name"],
            url=Url(p["url"]),
            source=p["source"],
            css_selector=p.get("css_selector", ""),
        )
        for p in data.get("products", [])
    ]

    return MonitorConfig(
        products=products,
        output_dir=data.get("output_dir", "output"),
        delay_seconds=tuple(data.get("delay_seconds", [2.0, 5.0])),
    )


def fetch_page(url: Url) -> BeautifulSoup | None:
    headers = random.choice(HEADERS_LIST)
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        return BeautifulSoup(response.text, "lxml")
    except requests.RequestException as e:
        logger.error("Failed to fetch %s: %s", url, e)
        return None


def parse_price_text(text: str) -> int | None:
    cleaned = text.replace(",", "").replace("¥", "").replace("￥", "")
    cleaned = cleaned.replace("円", "").replace(" ", "").strip()
    digits = "".join(c for c in cleaned if c.isdigit())
    if digits:
        return int(digits)
    return None


def scrape_amazon_price(soup: BeautifulSoup, selector: str = "") -> int | None:
    selectors = [selector] if selector else []
    selectors.extend([
        "#priceblock_ourprice",
        "#priceblock_dealprice",
        "span.a-price span.a-offscreen",
        "#corePrice_feature_div span.a-price span.a-offscreen",
        "#price_inside_buybox",
    ])

    for sel in selectors:
        if not sel:
            continue
        element = soup.select_one(sel)
        if element:
            price = parse_price_text(element.get_text())
            if price is not None:
                return price

    return None


def scrape_rakuten_price(soup: BeautifulSoup, selector: str = "") -> int | None:
    selectors = [selector] if selector else []
    selectors.extend([
        "span.price2",
        ".item-price",
        "span.important",
        ".price--OX_YW",
    ])

    for sel in selectors:
        if not sel:
            continue
        element = soup.select_one(sel)
        if element:
            price = parse_price_text(element.get_text())
            if price is not None:
                return price

    return None


def scrape_product(product: Product) -> PriceRecord | None:
    logger.info("Scraping: %s (%s)", product.name, product.source)
    soup = fetch_page(product.url)
    if soup is None:
        return None

    if product.source == "amazon":
        price = scrape_amazon_price(soup, product.css_selector)
    elif product.source == "rakuten":
        price = scrape_rakuten_price(soup, product.css_selector)
    else:
        logger.warning("Unknown source: %s", product.source)
        return None

    if price is None:
        logger.warning("Could not extract price for: %s", product.name)
        return None

    return PriceRecord(
        product_name=product.name,
        source=product.source,
        url=product.url,
        price=price,
        currency="JPY",
        timestamp=datetime.now().isoformat(),
    )


def save_to_csv(records: list[PriceRecord], output_dir: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"prices_{date_str}.csv"
    filepath = os.path.join(output_dir, filename)

    fieldnames = [
        "product_name", "source", "url", "price", "currency", "timestamp",
    ]

    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow({
                "product_name": record.product_name,
                "source": record.source,
                "url": record.url,
                "price": record.price,
                "currency": record.currency,
                "timestamp": record.timestamp,
            })

    return filepath


def append_to_history(records: list[PriceRecord], output_dir: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "price_history.csv")
    file_exists = os.path.exists(filepath)

    fieldnames = [
        "product_name", "source", "url", "price", "currency", "timestamp",
    ]

    with open(filepath, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        for record in records:
            writer.writerow({
                "product_name": record.product_name,
                "source": record.source,
                "url": record.url,
                "price": record.price,
                "currency": record.currency,
                "timestamp": record.timestamp,
            })

    return filepath


def run_monitor(config: MonitorConfig) -> list[PriceRecord]:
    records: list[PriceRecord] = []

    for i, product in enumerate(config.products):
        record = scrape_product(product)
        if record:
            records.append(record)
            logger.info(
                "  -> %s: ¥%s",
                record.product_name,
                f"{record.price:,}",
            )

        if i < len(config.products) - 1:
            delay = random.uniform(*config.delay_seconds)
            logger.info("  Waiting %.1f seconds...", delay)
            time.sleep(delay)

    if records:
        csv_path = save_to_csv(records, config.output_dir)
        history_path = append_to_history(records, config.output_dir)
        logger.info("Saved %d records to %s", len(records), csv_path)
        logger.info("Appended to history: %s", history_path)
    else:
        logger.warning("No prices were collected.")

    return records


def main() -> None:
    parser = argparse.ArgumentParser(
        description="E-Commerce Price Monitor for Amazon.co.jp and Rakuten",
    )
    parser.add_argument(
        "--config",
        default="products.json",
        help="Path to product configuration JSON file",
    )
    parser.add_argument(
        "--schedule",
        choices=["once", "hourly", "daily"],
        default="once",
        help="Run schedule: once, hourly, or daily",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    logger.info("Loaded %d products from config", len(config.products))

    if args.schedule == "once":
        run_monitor(config)
    else:
        import schedule as sched

        if args.schedule == "hourly":
            sched.every(1).hours.do(run_monitor, config)
        elif args.schedule == "daily":
            sched.every(1).days.at("09:00").do(run_monitor, config)

        logger.info("Scheduler started (%s). Press Ctrl+C to stop.", args.schedule)
        run_monitor(config)  # Run immediately on start

        while True:
            sched.run_pending()
            time.sleep(60)


if __name__ == "__main__":
    main()
