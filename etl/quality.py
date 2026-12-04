"""Data-quality checks for the news table.

`collect_stats` reads the numbers from the database; `evaluate` is a pure function
(easy to unit-test) that turns those numbers into a list of failure messages.
"""
from datetime import datetime, timedelta


def collect_stats() -> dict:
    from sqlalchemy import func

    from etl.database import NewsArticle, SessionLocal

    session = SessionLocal()
    try:
        count = session.query(func.count(NewsArticle.id))
        return {
            "total_rows": count.scalar() or 0,
            "latest_published_at": session.query(func.max(NewsArticle.published_at)).scalar(),
            "missing_ticker": count.filter(
                (NewsArticle.ticker.is_(None)) | (NewsArticle.ticker == "")
            ).scalar() or 0,
            "missing_published_at": count.filter(NewsArticle.published_at.is_(None)).scalar() or 0,
        }
    finally:
        session.close()


def evaluate(
    stats: dict,
    run: dict,
    *,
    now: datetime | None = None,
    max_age_hours: int = 72,
    max_missing_rate: float = 0.05,
    min_unique: int = 10,
) -> list[str]:
    """Return a list of failed checks (an empty list means everything passed)."""
    failures: list[str] = []
    now = now or datetime.utcnow()

    # 1. Volume: the run must have fetched a sensible number of articles
    unique = run.get("unique", 0)
    if unique < min_unique:
        failures.append(f"only {unique} unique articles fetched (expected at least {min_unique})")

    # 2. Row-count reconciliation: every fetched article is inserted, a duplicate, or invalid
    accounted = run.get("inserted", 0) + run.get("existing_duplicates", 0) + run.get("invalid_title", 0)
    if accounted != unique:
        failures.append(f"row-count mismatch: {accounted} accounted for vs {unique} fetched")

    # 3. Table is not empty and key columns are populated
    total = stats["total_rows"]
    if total == 0:
        failures.append("news_articles is empty")
    else:
        for field in ("missing_ticker", "missing_published_at"):
            rate = stats[field] / total
            if rate > max_missing_rate:
                failures.append(f"{field} rate {rate:.1%} exceeds {max_missing_rate:.0%}")

    # 4. Freshness: newest article must be recent
    latest = stats["latest_published_at"]
    if latest is None:
        failures.append("no published_at values in the table")
    elif now - latest > timedelta(hours=max_age_hours):
        failures.append(f"newest article is {(now - latest).total_seconds() / 3600:.0f} h old (limit {max_age_hours} h)")

    return failures
