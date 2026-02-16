# E-Commerce Price Monitor

A Python tool that automatically tracks product prices from **Amazon.co.jp** and **Rakuten**, saving historical price data to CSV for analysis.

## Features

- Scrapes prices from Amazon.co.jp and Rakuten product pages
- Configurable product list via JSON
- Exports results to timestamped CSV files
- Maintains a cumulative price history CSV
- Scheduling support (hourly/daily monitoring)
- Randomized request delays and User-Agent rotation
- Japanese Yen (JPY) price parsing with full-width character support

## Quick Start

```bash
pip install -r requirements.txt
python price_monitor.py --config products.json
```

## Configuration

Edit `products.json` to specify products to monitor:

```json
{
  "products": [
    {
      "name": "Product Name",
      "url": "https://www.amazon.co.jp/dp/XXXXXXXXXX",
      "source": "amazon",
      "css_selector": ""
    }
  ],
  "output_dir": "output",
  "delay_seconds": [2.0, 5.0]
}
```

| Field | Description |
|-------|-------------|
| `name` | Display name for the product |
| `url` | Product page URL |
| `source` | `"amazon"` or `"rakuten"` |
| `css_selector` | Optional custom CSS selector for the price element |
| `output_dir` | Directory for CSV output files |
| `delay_seconds` | Min/max delay between requests (seconds) |

## Scheduling

```bash
# Run once
python price_monitor.py --config products.json

# Run every hour
python price_monitor.py --config products.json --schedule hourly

# Run daily at 09:00
python price_monitor.py --config products.json --schedule daily
```

## Output

Each run produces:
- `output/prices_YYYYMMDD_HHMMSS.csv` — snapshot of current prices
- `output/price_history.csv` — cumulative log of all price checks

### Sample CSV Output

```csv
product_name,source,url,price,currency,timestamp
Sony WH-1000XM5,amazon,https://www.amazon.co.jp/dp/B09XRYG9VR,39800,JPY,2026-02-17T10:30:00
Apple AirPods Pro,amazon,https://www.amazon.co.jp/dp/B0BDHWDR12,35800,JPY,2026-02-17T10:30:05
```

## Tech Stack

- **Python 3.11+**
- `requests` — HTTP client
- `beautifulsoup4` + `lxml` — HTML parsing
- `schedule` — Task scheduling

## Project Structure

```
01-price-monitor/
├── price_monitor.py    # Main script
├── products.json       # Product configuration
├── requirements.txt    # Python dependencies
├── README.md
└── output/             # Generated CSV files (gitignored)
```

## License

MIT
