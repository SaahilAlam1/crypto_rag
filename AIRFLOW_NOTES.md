# Adding Airflow to the Crypto RAG project

Copy these files over your repo (same paths), on a new branch: `git checkout -b airflow`.

| File | Status | Purpose |
|---|---|---|
| airflow/dags/crypto_news_etl.py | new | the DAG: extract -> load -> quality_checks -> rebuild_index, daily at 02:00 UTC |
| airflow/Dockerfile, airflow/requirements.txt | new | Airflow image with FAISS / sentence-transformers added |
| etl/quality.py | new | row-count reconciliation, null-rate, freshness checks |
| tests/test_quality.py | new | 6 unit tests for the checks |
| etl/pipeline.py | changed | `record_run()` split out so the DAG can log to etl_runs |
| rag/index.py | changed | index folder configurable via FAISS_INDEX_DIR |
| docker-compose.yml | replaced | adds the `airflow` service; the old APScheduler `etl` service is kept behind the `legacy` profile |

## Run
    docker compose --env-file .env.docker down          # NOT "down -v"
    docker compose --env-file .env.docker up -d --build
    docker compose --env-file .env.docker logs -f airflow

Open http://localhost:8080 (no login: local only). In the UI: DAGs > crypto_news_etl > unpause, then Trigger.
Open a run and look at the Graph, each task's Logs, and the XCom values. Check the database:
    docker compose --env-file .env.docker exec db psql -U crypto -d crypto_news_rag -c "select * from etl_runs order by id desc limit 3;"

## Verified vs not verified
Verified here: the unit tests pass, and extract/load logic runs against stubs (dates survive the JSON round trip, run stats map correctly).
NOT verified here (no Docker or Airflow available): the image build, the Airflow 3 configuration keys, and the DAG inside a real scheduler.
If the build or the DAG fails, paste the error. Likely culprits: a package conflict in airflow/requirements.txt, or a config key name.

## Things to learn from it (interview material)
- DAG, task, schedule, catchup, retries, retry_delay, max_active_runs
- XCom: small values passed between tasks (a file path, not the data itself)
- Idempotency: reruns are safe because inserts use ON CONFLICT DO NOTHING
- Why the quality task has retries=0, and why imports are inside tasks
- Backfill: `airflow dags backfill` or trigger with a past logical date
