"""
Lightweight Google News RSS client for fetching recent articles without an API key.

This module is intentionally independent so the rest of the project can:
- call a single function to fetch news articles
- receive a clean, structured JSON-like representation
- pass article titles/descriptions into the sentiment analysis layer
"""

from __future__ import annotations

import datetime
import logging
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List


# Base RSS endpoint that does not require an API key.
GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss"


def _build_search_url(symbol: str) -> str:
    """
    Build a Google News RSS search URL for a given symbol.

    We use the official Google News RSS endpoint and add a search query
    so that the feed is specific to the asset, for example:

        https://news.google.com/rss/search?q=AAPL+stock&hl=en-US&gl=US&ceid=US:en
    """
    query = urllib.parse.quote(f"{symbol} stock")
    return (
        f"{GOOGLE_NEWS_RSS_URL}/search?q={query}"
        "&hl=en-US&gl=US&ceid=US:en"
    )


def _fetch_rss_xml(url: str) -> str:
    """
    Fetch the raw RSS XML from Google News.

    This uses the standard library (urllib) so no extra dependency or API key
    is required. Any network or parsing errors are logged and result in an
    empty string, allowing callers to degrade gracefully.
    """
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.read().decode("utf-8", errors="ignore")
    except Exception as exc:  # pragma: no cover - defensive logging path
        logging.warning("Failed to fetch Google News RSS: %s", exc)
        return ""


def _parse_rss_items(xml_text: str) -> List[Dict[str, Any]]:
    """
    Parse the RSS XML into a list of article dictionaries.

    For each <item> entry we extract:
    - title
    - description (used as summary)
    - link
    - pubDate (converted to ISO 8601 when possible)
    - source (if <source> tag is present)
    """
    if not xml_text:
        return []

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:  # pragma: no cover - defensive logging path
        logging.warning("Failed to parse Google News RSS XML: %s", exc)
        return []

    # Google News wraps items under <rss><channel><item>...</item></channel></rss>
    channel = root.find("channel")
    if channel is None:
        return []

    articles: List[Dict[str, Any]] = []
    for item in channel.findall("item"):
        title_el = item.find("title")
        link_el = item.find("link")
        desc_el = item.find("description")
        pub_el = item.find("pubDate")
        source_el = item.find("{*}source") or item.find("source")

        title = title_el.text.strip() if title_el is not None and title_el.text else ""
        link = link_el.text.strip() if link_el is not None and link_el.text else ""
        summary = desc_el.text.strip() if desc_el is not None and desc_el.text else ""
        pub_raw = pub_el.text.strip() if pub_el is not None and pub_el.text else ""
        source = source_el.text.strip() if source_el is not None and source_el.text else ""

        # Convert pubDate (RFC822-like) to ISO string where possible.
        published_at = _parse_pubdate_to_iso(pub_raw)

        articles.append(
            {
                "title": title,
                "summary": summary,
                "link": link,
                "published_at": published_at,
                "source": source,
            }
        )

    return articles


def _parse_pubdate_to_iso(pubdate: str) -> str:
    """
    Convert a typical RSS pubDate string into an ISO 8601 datetime.

    If parsing fails, the current UTC timestamp is returned instead so
    the consumer always has a usable value.
    """
    if not pubdate:
        return datetime.datetime.utcnow().isoformat()

    # Example format: "Wed, 11 Mar 2026 10:00:00 GMT"
    for fmt in ("%a, %d %b %Y %H:%M:%S %Z", "%a, %d %b %Y %H:%M:%S %z"):
        try:
            dt = datetime.datetime.strptime(pubdate, fmt)
            # Normalize naive to UTC if timezone info is not included.
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=datetime.timezone.utc)
            return dt.astimezone(datetime.timezone.utc).isoformat()
        except Exception:
            continue

    # Fallback: return current UTC timestamp.
    return datetime.datetime.utcnow().isoformat()


def fetch_google_news_for_symbol(symbol: str, max_items: int = 5) -> List[Dict[str, Any]]:
    """
    Fetch the latest Google News RSS articles for a single symbol.

    This is the low-level entry point used by higher-level services:
    - Builds the RSS URL for the symbol
    - Fetches the RSS XML
    - Parses it into a list of JSON-friendly article dictionaries

    Each article dict has keys:
    - title
    - summary
    - link
    - published_at
    - source
    """
    url = _build_search_url(symbol)
    xml_text = _fetch_rss_xml(url)
    articles = _parse_rss_items(xml_text)
    if max_items > 0:
        return articles[:max_items]
    return articles


def fetch_google_news_for_symbols(symbols: List[str], max_items: int = 5) -> Dict[str, List[Dict[str, Any]]]:
    """
    Convenience helper for fetching news for multiple symbols.

    Returns a mapping:
    {
        "AAPL": [ {article}, {article}, ... ],
        "MSFT": [ {article}, ... ],
        ...
    }

    This makes it easy for the sentiment analysis module to:
    - call one function
    - iterate over symbols and their associated articles
    - pass titles/summaries into the scoring logic
    """
    result: Dict[str, List[Dict[str, Any]]] = {}
    for symbol in symbols:
        result[symbol] = fetch_google_news_for_symbol(symbol, max_items=max_items)
    return result

