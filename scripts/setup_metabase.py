from __future__ import annotations

import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get("MB_URL", "http://127.0.0.1:3000")
EMAIL = os.environ.get("MB_ADMIN_EMAIL", "admin@imdb.local")
SECRET_FILE = ROOT / ".metabase-admin"
DASHBOARD = "IMDb Movie Analytics"
TAG = "Created by scripts/setup_metabase.py"
S = "movie_analytics."

def admin_password() -> str:
    if os.environ.get("MB_ADMIN_PASSWORD"):
        return os.environ["MB_ADMIN_PASSWORD"]
    if SECRET_FILE.is_file():
        return SECRET_FILE.read_text(encoding="utf-8").strip()
    password = secrets.token_urlsafe(18)
    SECRET_FILE.write_text(password + "\n", encoding="utf-8")
    SECRET_FILE.chmod(0o600)
    return password

def api(method: str, path: str, body=None, session: str | None = None):
    request = urllib.request.Request(
        BASE + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    if session:
        request.add_header("X-Metabase-Session", session)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")[:500]
        raise SystemExit(f"Metabase {method} {path} failed: {error.code} {detail}") from None
    return json.loads(raw) if raw else None

def wait_until_ready() -> None:
    for _ in range(90):
        try:
            if api("GET", "/api/health").get("status") == "ok":
                return
        except (urllib.error.URLError, ConnectionError, SystemExit):
            pass
        time.sleep(2)
    raise SystemExit("Metabase did not become ready on " + BASE)

def login(password: str) -> str:
    properties = api("GET", "/api/session/properties")
    if not properties.get("has-user-setup"):
        result = api("POST", "/api/setup", {
            "token": properties["setup-token"],
            "user": {"email": EMAIL, "password": password,
                     "first_name": "IMDb", "last_name": "Analyst",
                     "site_name": "IMDb Movie Analytics"},
            "prefs": {"site_name": "IMDb Movie Analytics", "allow_tracking": False},
        })
        return result["id"]
    return api("POST", "/api/session", {"username": EMAIL, "password": password})["id"]

def database_id(session: str) -> int:
    response = api("GET", "/api/database", session=session)
    databases = response["data"] if isinstance(response, dict) else response
    for database in databases:
        if database["name"] == "IMDb (PostgreSQL)":
            return database["id"]
    created = api("POST", "/api/database", {
        "engine": "postgres",
        "name": "IMDb (PostgreSQL)",
        "details": {"host": "postgres", "port": 5432, "dbname": "movie_analytics",
                    "user": "postgres", "password": "postgres", "ssl": False},
    }, session=session)
    return created["id"]

def query(session: str, db: int, sql: str) -> list[list]:
    result = api("POST", "/api/dataset", {
        "database": db, "type": "native", "native": {"query": sql}}, session=session)
    return result["data"]["rows"]

def archive_previous(session: str) -> None:
    for dashboard in api("GET", "/api/dashboard/", session=session):
        if dashboard["name"] == DASHBOARD:
            api("PUT", f"/api/dashboard/{dashboard['id']}", {"archived": True}, session=session)
    for card in api("GET", "/api/card/?f=all", session=session):
        if card.get("description") == TAG and not card.get("archived"):
            api("PUT", f"/api/card/{card['id']}", {"archived": True}, session=session)

GENRE_TAG = {"genre": {"id": "genre", "name": "genre", "display-name": "Жанр", "type": "text"}}

CARDS = [
    ("Фильмов в базе", "scalar", (6, 3),
     f"SELECT COUNT(*) AS \"Фильмов\" FROM {S}movies", {}, False),
    ("С рейтингом", "scalar", (6, 3),
     f"SELECT COUNT(*) AS \"С рейтингом\" FROM {S}movie_ratings", {}, False),
    ("От 1 000 голосов", "scalar", (6, 3),
     f"SELECT COUNT(*) AS \"От 1 000 голосов\" FROM {S}movie_ratings WHERE vote_count >= 1000", {}, False),
    ("Средняя оценка (от 1 000 голосов)", "scalar", (6, 3),
     f"SELECT ROUND(AVG(average_rating), 2) AS \"Средняя оценка\" FROM {S}movie_ratings WHERE vote_count >= 1000",
     {}, False),
    ("Фильмы по году выхода", "line", (24, 6),
     f"""SELECT MAKE_DATE(m.release_year, 1, 1) AS "Год", COUNT(*) AS "Фильмов"
FROM {S}movies AS m
WHERE m.release_year BETWEEN 1950 AND 2025
[[AND EXISTS (SELECT 1 FROM {S}movie_genres mg JOIN {S}v_genres_ru g ON g.genre_id = mg.genre_id
             WHERE mg.movie_id = m.movie_id AND g.genre_ru = {{{{genre}}}})]]
GROUP BY m.release_year ORDER BY m.release_year""",
     {"graph.dimensions": ["Год"], "graph.metrics": ["Фильмов"], "graph.x_axis.scale": "timeseries",
      "graph.x_axis.title_text": "Год выхода", "column_settings": {'["name","Год"]': {"date_style": "YYYY"}}},
     True),
    ("Самые большие жанры (топ-12)", "row", (12, 8),
     f"""SELECT g.genre_ru AS "Жанр", COUNT(*) AS "Фильмов"
FROM {S}v_genres_ru g JOIN {S}movie_genres mg ON mg.genre_id = g.genre_id
GROUP BY g.genre_ru ORDER BY 2 DESC LIMIT 12""",
     {"graph.dimensions": ["Жанр"], "graph.metrics": ["Фильмов"]}, False),
    ("Средняя оценка по жанрам (топ-12)", "row", (12, 8),
     f"""SELECT g.genre_ru AS "Жанр", ROUND(AVG(mr.average_rating), 2) AS "Средняя оценка"
FROM {S}v_genres_ru g JOIN {S}movie_genres mg ON mg.genre_id = g.genre_id
JOIN {S}movie_ratings mr ON mr.movie_id = mg.movie_id
WHERE mr.vote_count >= 1000
GROUP BY g.genre_ru HAVING COUNT(*) >= 100 ORDER BY 2 DESC LIMIT 12""",
     {"graph.dimensions": ["Жанр"], "graph.metrics": ["Средняя оценка"]}, False),
    ("Лучшие фильмы по Movie Score", "table", (12, 9),
     f"""SELECT title AS "Фильм", release_year::TEXT AS "Год", average_rating AS "Оценка",
       vote_count AS "Голосов", movie_score AS "Movie Score"
FROM {S}mv_movie_score
WHERE TRUE [[AND {{{{genre}}}} = ANY (genres)]]
ORDER BY movie_score DESC, average_rating DESC, vote_count DESC LIMIT 50""",
     {}, True),
    ("Рейтинг режиссёров", "table", (12, 9),
     f"""SELECT person_name AS "Режиссёр", movie_count AS "Фильмов", avg_rating AS "Средняя оценка",
       director_score AS "Байесовская оценка"
FROM {S}mv_director_ranking ORDER BY director_score DESC, movie_count DESC LIMIT 50""",
     {}, False),
    ("Пары актёров", "table", (12, 8),
     f"""SELECT actor_1 AS "Актёр 1", actor_2 AS "Актёр 2", films_together AS "Общих фильмов",
       avg_movie_rating AS "Средняя оценка"
FROM {S}mv_actor_pairs ORDER BY films_together DESC, avg_movie_rating DESC LIMIT 50""",
     {}, False),
    ("Распределение оценок", "bar", (12, 8),
     f"""SELECT FLOOR(average_rating * 2) / 2 AS "Оценка", COUNT(*) AS "Фильмов"
FROM {S}movie_ratings GROUP BY 1 ORDER BY 1""",
     {"graph.dimensions": ["Оценка"], "graph.metrics": ["Фильмов"]}, False),
]

def main() -> None:
    wait_until_ready()
    session = login(admin_password())
    db = database_id(session)
    archive_previous(session)
    api("PUT", "/api/setting/site-locale", {"value": "ru"}, session=session)

    genres = [row[0] for row in query(session, db, f"SELECT genre_ru FROM {S}v_genres_ru ORDER BY 1")]
    parameter = {
        "id": "genre", "name": "Жанр", "slug": "genre", "type": "string/=",
        "sectionId": "string", "values_query_type": "list",
        "values_source_type": "static-list", "values_source_config": {"values": genres},
    }

    dashboard = api("POST", "/api/dashboard", {
        "name": DASHBOARD,
        "description": "Каталог IMDb: объём, жанры, оценки, режиссёры и актёры. " + TAG,
    }, session=session)

    dashcards, row, col = [], 0, 0
    for index, (name, display, (width, height), sql, settings, filtered) in enumerate(CARDS):
        native = {"query": sql, "template-tags": GENRE_TAG if filtered else {}}
        card = api("POST", "/api/card", {
            "name": name, "description": TAG, "display": display,
            "dataset_query": {"database": db, "type": "native", "native": native},
            "visualization_settings": settings,
        }, session=session)
        result = api("POST", f"/api/card/{card['id']}/query", {}, session=session)
        if result.get("status") != "completed":
            raise SystemExit(f"Card '{name}' failed: {str(result.get('error'))[:300]}")
        if col + width > 24:
            row, col = row + previous_height, 0
        dashcards.append({
            "id": -(index + 1), "card_id": card["id"], "row": row, "col": col,
            "size_x": width, "size_y": height,
            "parameter_mappings": [{
                "parameter_id": "genre", "card_id": card["id"],
                "target": ["variable", ["template-tag", "genre"]],
            }] if filtered else [],
        })
        col += width
        previous_height = height

    api("PUT", f"/api/dashboard/{dashboard['id']}",
        {"dashcards": dashcards, "parameters": [parameter]}, session=session)
    print(f"Dashboard ready: {BASE}/dashboard/{dashboard['id']}")
    print(f"Login: {EMAIL}; password: MB_ADMIN_PASSWORD or the file {SECRET_FILE.name}")

if __name__ == "__main__":
    main()
