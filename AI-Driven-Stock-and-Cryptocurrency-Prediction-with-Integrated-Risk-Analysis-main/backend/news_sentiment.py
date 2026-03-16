import datetime
from typing import Dict, List, Any

from news_service import fetch_google_news_for_symbols


def _score_headline(headline: str) -> float:
    """
    Very simple keyword-based sentiment scorer for headlines.
    Returns a score in [-1.0, 1.0].
    """
    if not headline:
        return 0.0

    text = headline.lower()

    positive_keywords = [
        "beat", "beats", "surge", "rally", "record",
        "growth", "upgrade", "bullish", "soars", "jumps",
        "strong", "outperform", "buy", "optimistic",
    ]
    negative_keywords = [
        "miss", "plunge", "fall", "falls", "cuts",
        "downgrade", "bearish", "weak", "loss",
        "lawsuit", "regulatory", "problem", "fraud",
    ]

    score = 0
    for word in positive_keywords:
        if word in text:
            score += 1
    for word in negative_keywords:
        if word in text:
            score -= 1

    if score == 0:
        return 0.0

    # Normalize into [-1, 1] with a simple cap
    max_abs = 5.0
    return max(-1.0, min(1.0, score / max_abs))


def _label_from_score(score: float) -> str:
    if score > 0.2:
        return "Positive"
    if score < -0.2:
        return "Negative"
    return "Neutral"


def get_news_sentiment(symbols: List[str], max_items: int = 3) -> Dict[str, Any]:
    """
    Fetch recent Google News articles for each symbol and compute a lightweight
    sentiment summary using the existing keyword-based scorer.

    Returns a mapping:
    {
        "AAPL": {
            "symbol": "AAPL",
            "overall_sentiment": "Positive" | "Negative" | "Neutral",
            "sentiment_score": 0.42,  # [-1, 1]
            "articles": [
                {
                    "title": "...",
                    "publisher": "...",
                    "published_at": "...",  # ISO8601
                    "url": "...",
                    "sentiment": "Positive" | "Negative" | "Neutral",
                    "score": 0.6,
                },
                ...
            ],
        },
        ...
    }
    """
    # 1) Fetch news via the dedicated RSS service so we do not depend on
    #    broker APIs or API keys. This returns a mapping of symbol -> articles.
    news_by_symbol = fetch_google_news_for_symbols(symbols, max_items=max_items)

    results: Dict[str, Any] = {}

    # 2) For each symbol, run the existing headline-based sentiment scoring.
    for symbol, raw_articles in news_by_symbol.items():
        articles: List[Dict[str, Any]] = []
        scores: List[float] = []

        for item in raw_articles[:max_items]:
            title = item.get("title", "")
            summary = item.get("summary", "")
            link = item.get("link", "")
            published_at = item.get("published_at", datetime.datetime.utcnow().isoformat())
            source = item.get("source", "")

            # Pass the title (and indirectly its keywords) into the scorer.
            score = _score_headline(title)
            scores.append(score)

            articles.append(
                {
                    "title": title,
                    # Preserve the "publisher" field name expected by the UI,
                    # populated from the RSS "source" tag when present.
                    "publisher": source,
                    "published_at": published_at,
                    "url": link,
                    "sentiment": _label_from_score(score),
                    "score": score,
                    # Include the summary for possible future UI usage.
                    "summary": summary,
                }
            )

        if scores:
            avg_score = sum(scores) / len(scores)
        else:
            avg_score = 0.0

        results[symbol] = {
            "symbol": symbol,
            "overall_sentiment": _label_from_score(avg_score),
            "sentiment_score": avg_score,
            "articles": articles,
        }

    return results

