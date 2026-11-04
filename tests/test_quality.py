from datetime import datetime, timedelta

from etl.quality import evaluate

NOW = datetime(2026, 11, 1, 12, 0)


def good_stats(**over):
    base = {"total_rows": 200, "latest_published_at": NOW - timedelta(hours=3),
            "missing_ticker": 0, "missing_published_at": 2}
    base.update(over)
    return base


def good_run(**over):
    base = {"unique": 50, "inserted": 30, "existing_duplicates": 20, "invalid_title": 0}
    base.update(over)
    return base


def test_all_checks_pass():
    assert evaluate(good_stats(), good_run(), now=NOW) == []


def test_too_few_articles_fails():
    out = evaluate(good_stats(), good_run(unique=3, inserted=3, existing_duplicates=0), now=NOW)
    assert any("only 3 unique" in f for f in out)


def test_row_count_mismatch_fails():
    out = evaluate(good_stats(), good_run(inserted=10), now=NOW)
    assert any("row-count mismatch" in f for f in out)


def test_stale_data_fails():
    out = evaluate(good_stats(latest_published_at=NOW - timedelta(hours=100)), good_run(), now=NOW)
    assert any("old" in f for f in out)


def test_missing_rate_fails():
    out = evaluate(good_stats(missing_ticker=50), good_run(), now=NOW)
    assert any("missing_ticker" in f for f in out)


def test_empty_table_fails():
    out = evaluate(good_stats(total_rows=0, latest_published_at=None), good_run(), now=NOW)
    assert any("empty" in f for f in out)
