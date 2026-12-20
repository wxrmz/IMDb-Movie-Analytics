#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
manifest="data/processed/imdb/manifest.json"

if [[ ! -f "$manifest" ]] || [[ -n "$(find data/raw/imdb -name '*.tsv.gz' -newer "$manifest" 2>/dev/null)" ]]; then
    "$PYTHON" scripts/prepare_imdb_subset.py
else
    echo "Processed IMDb snapshot is current; skipping preparation."
fi

mkdir -p docs/results
chmod a+rwx docs/results

docker compose up -d postgres

echo "Waiting for PostgreSQL..."
until docker compose exec -T postgres pg_isready -U postgres -d movie_analytics >/dev/null 2>&1; do
    sleep 2
done

for sql_file in 00_schema.sql 01_load_data.sql 10_views.sql 11_indexes.sql 13_export_results.sql 99_validation.sql; do
    echo "Running $sql_file"
    docker compose exec -T postgres \
        psql -v ON_ERROR_STOP=1 -U postgres -d movie_analytics -f "/sql/$sql_file"
done

echo "Project database is ready on 127.0.0.1:5432/movie_analytics."
