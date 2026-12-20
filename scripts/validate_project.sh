#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

"${PYTHON:-python3}" -m py_compile \
    scripts/prepare_imdb_subset.py \
    scripts/profile_imdb_raw.py \
    scripts/render_charts.py \
    scripts/make_test_fixture.py \
    scripts/setup_metabase.py

docker compose config --quiet

docker compose exec -T postgres \
    psql -v ON_ERROR_STOP=1 -U postgres -d movie_analytics \
    -f /sql/99_validation.sql

echo "Static and database validation completed successfully."
