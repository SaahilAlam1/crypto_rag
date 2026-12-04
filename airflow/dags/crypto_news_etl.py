"""Daily crypto news ETL, orchestrated with Airflow.

extract -> load -> quality_checks -> rebuild_index

* extract: pull articles from the news API, save them as a raw JSON file
* load: bulk insert into PostgreSQL (duplicates skipped), log the run to etl_runs
* quality_checks: row-count reconciliation, null rates, freshness; fails the run if any check fails
* rebuild_index: re-embed the articles into FAISS, only when new rows arrived

Re-running a day is safe: inserts use ON CONFLICT DO NOTHING on the URL.
Heavy imports live inside the tasks so the scheduler can parse this file quickly.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow.sdk import dag, task

RAW_DIR = Path("/opt/airflow/state/raw")


@dag(
    dag_id="crypto_news_etl",
    schedule="0 2 * * *",  # every day at 02:00 UTC
    start_date=datetime(2026, 10, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["crypto", "etl", "rag"],
)
def crypto_news_etl():
    @task
    def extract() -> dict:
        import time

        from etl.fetch_news import fetch_articles_with_stats

        t0 = time.perf_counter()
        articles, stats = fetch_articles_with_stats(max_pages_per_category=3)
        if not articles:
            raise ValueError("The news API returned no articles")
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        path = RAW_DIR / f"articles_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
        path.write_text(json.dumps(articles, default=str))
        return {
            "path": str(path),
            "unique": len(articles),
            "seconds": round(time.perf_counter() - t0, 2),
            **stats,
        }

    @task
    def load(extracted: dict) -> dict:
        import time

        from etl.pipeline import load_articles, record_run

        started = datetime.utcnow()
        t0 = time.perf_counter()
        articles = json.loads(Path(extracted["path"]).read_text())
        for article in articles:  # dates were written as text
            raw = article.get("published_at")
            article["published_at"] = datetime.fromisoformat(raw) if raw else None
        stats = load_articles(articles)

        seconds = round(extracted["seconds"] + time.perf_counter() - t0, 2)
        record_run(started, datetime.utcnow(), {
            "raw_items": extracted["raw_items"],
            "batch_duplicates": extracted["batch_duplicates"],
            "fetch_errors": extracted["fetch_errors"],
            "invalid": stats["invalid"] + extracted["no_url"],
            "existing_duplicates": stats["existing_duplicates"],
            "inserted": stats["inserted"],
            "seconds": seconds,
        })
        return {
            "unique": extracted["unique"],
            "inserted": stats["inserted"],
            "existing_duplicates": stats["existing_duplicates"],
            "invalid_title": stats["invalid"],
        }

    @task(retries=0)  # a data-quality failure will not fix itself, so do not retry
    def quality_checks(loaded: dict) -> dict:
        from etl.quality import collect_stats, evaluate

        stats = collect_stats()
        failures = evaluate(stats, loaded)
        if failures:
            raise ValueError("Data quality checks failed: " + "; ".join(failures))
        return {k: str(v) for k, v in stats.items()}

    @task
    def rebuild_index(loaded: dict, _checked: dict) -> dict:
        if loaded["inserted"] == 0:
            return {"status": "skipped (no new articles)"}
        from rag.index import build_index

        return build_index(force=True)

    loaded = load(extract())
    rebuild_index(loaded, quality_checks(loaded))


crypto_news_etl()
