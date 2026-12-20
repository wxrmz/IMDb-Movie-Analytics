\set ON_ERROR_STOP on

SET search_path TO movie_analytics, public;

CREATE OR REPLACE VIEW v_genres_ru AS
SELECT
    g.genre_id,
    g.genre_name,
    COALESCE(t.genre_ru, g.genre_name) AS genre_ru
FROM genres AS g
LEFT JOIN (
    VALUES
        ('Action', 'Боевик'), ('Adult', 'Для взрослых'), ('Adventure', 'Приключения'),
        ('Animation', 'Анимация'), ('Biography', 'Биография'), ('Comedy', 'Комедия'),
        ('Crime', 'Криминал'), ('Documentary', 'Документальный'), ('Drama', 'Драма'),
        ('Family', 'Семейный'), ('Fantasy', 'Фэнтези'), ('Film-Noir', 'Нуар'),
        ('Game-Show', 'Игровое шоу'), ('History', 'Исторический'), ('Horror', 'Ужасы'),
        ('Music', 'Музыка'), ('Musical', 'Мюзикл'), ('Mystery', 'Детектив'),
        ('News', 'Новости'), ('Reality-TV', 'Реалити-шоу'), ('Romance', 'Мелодрама'),
        ('Sci-Fi', 'Фантастика'), ('Sport', 'Спорт'), ('Talk-Show', 'Ток-шоу'),
        ('Thriller', 'Триллер'), ('War', 'Военный'), ('Western', 'Вестерн')
) AS t (genre_name, genre_ru)
    ON t.genre_name = g.genre_name;

DROP MATERIALIZED VIEW IF EXISTS mv_movie_score;
CREATE MATERIALIZED VIEW mv_movie_score AS
WITH normalized AS (
    SELECT
        m.movie_id,
        m.title,
        m.release_year,
        mr.average_rating,
        mr.vote_count,
        PERCENT_RANK() OVER (ORDER BY mr.average_rating) AS rating_score,
        PERCENT_RANK() OVER (ORDER BY mr.vote_count) AS attention_score
    FROM movies AS m
    JOIN movie_ratings AS mr
        ON mr.movie_id = m.movie_id
    WHERE mr.vote_count >= 1000
)
SELECT
    n.movie_id,
    n.title,
    n.release_year,
    n.average_rating,
    n.vote_count,
    ROUND((0.70 * n.rating_score + 0.30 * n.attention_score)::NUMERIC, 4)
        AS movie_score,
    ARRAY(
        SELECT g.genre_ru
        FROM movie_genres AS mg
        JOIN v_genres_ru AS g
            ON g.genre_id = mg.genre_id
        WHERE mg.movie_id = n.movie_id
        ORDER BY g.genre_ru
    ) AS genres
FROM normalized AS n;

CREATE INDEX ON mv_movie_score (movie_score DESC);

DROP MATERIALIZED VIEW IF EXISTS mv_director_ranking;
CREATE MATERIALIZED VIEW mv_director_ranking AS
WITH parameters AS (
    SELECT
        10.0 AS prior_movie_count,
        AVG(average_rating) AS global_mean
    FROM movie_ratings
    WHERE vote_count >= 1000
), director_stats AS (
    SELECT
        p.person_name,
        COUNT(DISTINCT md.movie_id) AS movie_count,
        AVG(mr.average_rating) AS avg_rating,
        SUM(mr.vote_count) AS total_vote_count
    FROM persons AS p
    JOIN movie_directors AS md
        ON md.person_id = p.person_id
    JOIN movie_ratings AS mr
        ON mr.movie_id = md.movie_id
    WHERE
        p.person_name IS NOT NULL
        AND mr.vote_count >= 1000
    GROUP BY
        p.person_id,
        p.person_name
    HAVING COUNT(DISTINCT md.movie_id) >= 5
)
SELECT
    ds.person_name,
    ds.movie_count,
    ROUND(ds.avg_rating, 2) AS avg_rating,
    ds.total_vote_count,
    ROUND((
        ds.movie_count / (ds.movie_count + p.prior_movie_count) * ds.avg_rating
        + p.prior_movie_count / (ds.movie_count + p.prior_movie_count) * p.global_mean
    )::NUMERIC, 3) AS director_score
FROM director_stats AS ds
CROSS JOIN parameters AS p;

DROP MATERIALIZED VIEW IF EXISTS mv_actor_pairs;
CREATE MATERIALIZED VIEW mv_actor_pairs AS
WITH actor_films AS (
    SELECT DISTINCT
        movie_id,
        person_id
    FROM movie_principals
    WHERE category_code IN ('actor', 'actress')
), pairs AS (
    SELECT
        a.person_id AS actor_1_id,
        b.person_id AS actor_2_id,
        COUNT(*) AS films_together,
        AVG(mr.average_rating) AS avg_rating
    FROM actor_films AS a
    JOIN actor_films AS b
        ON b.movie_id = a.movie_id
        AND a.person_id < b.person_id
    JOIN movie_ratings AS mr
        ON mr.movie_id = a.movie_id
    WHERE mr.vote_count >= 100
    GROUP BY
        a.person_id,
        b.person_id
    HAVING COUNT(*) >= 10
)
SELECT
    p1.person_name AS actor_1,
    p2.person_name AS actor_2,
    pairs.films_together,
    ROUND(pairs.avg_rating, 2) AS avg_movie_rating
FROM pairs
JOIN persons AS p1
    ON p1.person_id = pairs.actor_1_id
JOIN persons AS p2
    ON p2.person_id = pairs.actor_2_id
WHERE
    p1.person_name IS NOT NULL
    AND p2.person_name IS NOT NULL;

ANALYZE mv_movie_score;
ANALYZE mv_director_ranking;
ANALYZE mv_actor_pairs;
