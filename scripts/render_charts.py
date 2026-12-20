from __future__ import annotations

import csv
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/results"
IMAGES = ROOT / "images"
WIDTH = 1600
HEIGHT = 900

INK = "#172033"
MUTED = "#667085"
GRID = "#D9DEE8"
BLUE = "#3769C8"
BLUE_LIGHT = "#DCE7FA"
GOLD = "#C49324"
ORANGE = "#D76B32"
WHITE = "#FFFFFF"
PANEL = "#F7F9FC"

def font(size: int, bold: bool = False):
    candidates = [
        Path("C:/Windows/Fonts/seguisb.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold
             else "/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
             else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf" if bold
             else "/usr/share/fonts/dejavu/DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()

TITLE = font(42, bold=True)
SUBTITLE = font(24)
LABEL = font(22)
SMALL = font(18)
VALUE = font(20, bold=True)
BOX_TITLE = font(22, bold=True)
BOX_TEXT = font(17)

def canvas(title: str, subtitle: str):
    image = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(image)
    draw.text((80, 52), title, fill=INK, font=TITLE)
    draw.text((80, 112), subtitle, fill=MUTED, font=SUBTITLE)
    draw.line((80, 158, WIDTH - 80, 158), fill=GRID, width=2)
    return image, draw

def footer(draw: ImageDraw.ImageDraw, note: str):
    draw.line((80, HEIGHT - 72, WIDTH - 80, HEIGHT - 72), fill=GRID, width=1)
    draw.text((80, HEIGHT - 52), note, fill=MUTED, font=SMALL)

def read_csv(name: str) -> list[dict[str, str]]:
    with (RESULTS / name).open("r", encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))

def nice_max(value: float) -> float:
    step = value / 5
    magnitude = 10 ** math.floor(math.log10(step))
    for factor in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if factor * magnitude >= step:
            return 5 * factor * magnitude
    return value

assert nice_max(21_699) == 25_000 and nice_max(54_580) == 60_000

def ru(value: float, digits: int = 0) -> str:
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")

assert ru(21699) == "21 699" and ru(7.19, 2) == "7,19"

GENRES_RU = {
    "Action": "Боевик", "Adult": "Для взрослых", "Adventure": "Приключения",
    "Animation": "Анимация", "Biography": "Биография", "Comedy": "Комедия",
    "Crime": "Криминал", "Documentary": "Документальный", "Drama": "Драма",
    "Family": "Семейный", "Fantasy": "Фэнтези", "Film-Noir": "Нуар",
    "Game-Show": "Игровое шоу", "History": "Исторический", "Horror": "Ужасы",
    "Music": "Музыка", "Musical": "Мюзикл", "Mystery": "Детектив",
    "News": "Новости", "Reality-TV": "Реалити-шоу", "Romance": "Мелодрама",
    "Sci-Fi": "Фантастика", "Sport": "Спорт", "Talk-Show": "Ток-шоу",
    "Thriller": "Триллер", "War": "Военный", "Western": "Вестерн",
}

def in_russian(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [{**row, "genre_name": GENRES_RU.get(row["genre_name"], row["genre_name"])} for row in rows]

def snapshot_date() -> str:
    year, month, day = read_csv("snapshot.csv")[0]["snapshot_date"].split("-")
    return f"{day}.{month}.{year}"

def source_note(extra: str) -> str:
    return f"Источник: снимок IMDb от {snapshot_date()}; {extra}"

def horizontal_bars(
    rows: list[dict[str, str]],
    label_key: str,
    value_key: str,
    title: str,
    subtitle: str,
    output: str,
    value_format=ru,
    axis_start: float = 0,
):
    image, draw = canvas(title, subtitle)
    left = int(min(max(360, 98 + max(draw.textlength(row[label_key], font=LABEL) for row in rows)), 720))
    right = WIDTH - 120
    top = 195
    bottom = HEIGHT - 105
    values = [float(row[value_key]) for row in rows]
    max_value = max(values) if values else 1
    if values and min(values) <= axis_start:
        axis_start = 0
    span = (max_value - axis_start) or 1
    row_height = (bottom - top) / max(len(rows), 1)

    for index, (row, value) in enumerate(zip(rows, values)):
        y = top + index * row_height
        bar_height = max(16, row_height * 0.58)
        label = row[label_key]
        while draw.textlength(label, font=LABEL) > left - 98:
            label = label[:-2] + "…"
        draw.text((left - 18, y + bar_height / 2), label, fill=INK, font=LABEL, anchor="rm")
        draw.rectangle(
            (left, y, left + (right - left) * (value - axis_start) / span, y + bar_height),
            fill=BLUE,
        )
        draw.text(
            (left + (right - left) * (value - axis_start) / span + 10, y + bar_height / 2),
            value_format(value),
            fill=INK,
            font=VALUE,
            anchor="lm",
        )

    note = source_note("расчёты в PostgreSQL")
    if axis_start:
        note += f"; шкала начинается с {value_format(axis_start)}, а не с нуля"
    footer(draw, note)
    image.save(IMAGES / output, optimize=True)

def rating_histogram():
    rows = read_csv("rating_distribution.csv")
    image, draw = canvas(
        "Распределение оценок IMDb",
        "Все фильмы с рейтингом; интервалы по 0,5 балла на шкале 0–10",
    )
    left, right = 120, WIDTH - 90
    top, bottom = 205, HEIGHT - 150
    values = [int(row["movie_count"]) for row in rows]
    labels = [float(row["rating_band_start"]) for row in rows]
    max_value = nice_max(max(values))

    for tick in range(0, 6):
        value = max_value * tick / 5
        y = bottom - (bottom - top) * tick / 5
        draw.line((left, y, right, y), fill=GRID, width=1)
        draw.text((left - 14, y), ru(value), fill=MUTED, font=SMALL, anchor="rm")

    slot = (right - left) / len(rows)
    for index, (label, value) in enumerate(zip(labels, values)):
        x1 = left + index * slot + 3
        x2 = left + (index + 1) * slot - 3
        y = bottom - (bottom - top) * value / max_value
        draw.rectangle((x1, y, x2, bottom), fill=BLUE, outline=INK, width=1)
        if index % 2 == 0:
            draw.text(((x1 + x2) / 2, bottom + 14), ru(label, 0) if label == int(label) else ru(label, 1), fill=MUTED, font=SMALL, anchor="ma")

    draw.line((left, bottom, right, bottom), fill=INK, width=2)
    draw.text(((left + right) / 2, bottom + 46), "Оценка (начало интервала)", fill=INK, font=LABEL, anchor="ma")
    footer(draw, source_note("все фильмы с записью о рейтинге"))
    image.save(IMAGES / "rating_distribution.png", optimize=True)

def release_trend():
    rows = read_csv("movie_release_trend.csv")
    years = [int(row["release_year"]) for row in rows]
    raw = [float(row["movie_count"]) for row in rows]
    moving = [float(row["moving_avg_3_years"]) for row in rows]
    image, draw = canvas(
        "Фильмы по году выхода",
        "Число фильмов в каталоге IMDb и скользящее среднее за три года, 1950–2025",
    )
    left, right = 120, WIDTH - 90
    top, bottom = 215, HEIGHT - 125
    max_value = nice_max(max(raw))

    for tick in range(0, 6):
        value = max_value * tick / 5
        y = bottom - (bottom - top) * tick / 5
        draw.line((left, y, right, y), fill=GRID, width=1)
        draw.text((left - 14, y), ru(value), fill=MUTED, font=SMALL, anchor="rm")

    def points(values):
        return [
            (
                left + (right - left) * (year - years[0]) / (years[-1] - years[0]),
                bottom - (bottom - top) * value / max_value,
            )
            for year, value in zip(years, values)
        ]

    draw.line(points(raw), fill=BLUE_LIGHT, width=4)
    draw.line(points(moving), fill=BLUE, width=6)
    for year in range(1950, 2026, 10):
        x = left + (right - left) * (year - years[0]) / (years[-1] - years[0])
        draw.text((x, bottom + 18), str(year), fill=MUTED, font=SMALL, anchor="ma")

    draw.line((left, bottom, right, bottom), fill=INK, width=2)
    draw.line((1040, 180, 1090, 180), fill=BLUE_LIGHT, width=5)
    draw.text((1102, 180), "За год", fill=MUTED, font=SMALL, anchor="lm")
    draw.line((1240, 180, 1290, 180), fill=BLUE, width=6)
    draw.text((1302, 180), "Среднее за 3 года", fill=INK, font=SMALL, anchor="lm")
    footer(draw, source_note("анонсированные будущие фильмы исключены"))
    image.save(IMAGES / "movie_release_trend.png", optimize=True)

def er_diagram():
    image, draw = canvas(
        "Схема базы данных",
        "Нормализованная схема PostgreSQL; промежуточные staging-таблицы не показаны",
    )
    boxes = {
        "genres": (80, 200, 400, 320, ["PK genre_id", "UK genre_name"]),
        "movie_genres": (80, 420, 400, 540, ["PK/FK movie_id", "PK/FK genre_id"]),
        "movies": (560, 200, 1040, 400, ["PK movie_id", "title", "original_title", "release_year", "runtime_minutes"]),
        "ratings": (1200, 200, 1520, 350, ["PK/FK movie_id", "average_rating", "vote_count"]),
        "directors": (470, 440, 800, 590, ["PK/FK movie_id", "PK/FK person_id", "director_order"]),
        "principals": (880, 440, 1210, 650, ["PK/FK movie_id", "PK credit_order", "FK person_id", "FK category_code", "job, characters"]),
        "categories": (1260, 480, 1530, 590, ["PK category_code"]),
        "persons": (560, 670, 1040, 810, ["PK person_id", "person_name, name_missing", "birth_year, death_year"]),
    }

    connectors = [
        ("movies", "ratings"),
        ("movies", "movie_genres"),
        ("genres", "movie_genres"),
        ("movies", "directors"),
        ("persons", "directors"),
        ("movies", "principals"),
        ("persons", "principals"),
        ("categories", "principals"),
    ]

    centers = {}
    for name, (x1, y1, x2, y2, _) in boxes.items():
        centers[name] = ((x1 + x2) / 2, (y1 + y2) / 2)
    for source, target in connectors:
        draw.line((*centers[source], *centers[target]), fill=GOLD, width=5)

    display = {
        "movies": "movies",
        "ratings": "movie_ratings",
        "genres": "genres",
        "movie_genres": "movie_genres",
        "directors": "movie_directors",
        "principals": "movie_principals",
        "persons": "persons",
        "categories": "principal_categories",
    }
    for name, (x1, y1, x2, y2, fields) in boxes.items():
        draw.rounded_rectangle((x1, y1, x2, y2), radius=18, fill=PANEL, outline=INK, width=3)
        draw.rounded_rectangle((x1, y1, x2, y1 + 44), radius=18, fill=BLUE, corners=(True, True, False, False))
        draw.text(((x1 + x2) / 2, y1 + 22), display[name], fill=WHITE, font=BOX_TITLE, anchor="mm")
        for index, field in enumerate(fields):
            draw.text((x1 + 20, y1 + 58 + index * 27), field, fill=INK, font=BOX_TEXT)
        assert y1 + 58 + len(fields) * 27 <= y2, f"{name}: fields overflow the box"

    footer(draw, "PK — первичный ключ; FK — внешний ключ; UK — уникальный ключ")
    image.save(IMAGES / "er_diagram.png", optimize=True)

def main():
    IMAGES.mkdir(parents=True, exist_ok=True)
    required = [
        "rating_distribution.csv",
        "top_genres.csv",
        "director_ranking.csv",
        "movie_release_trend.csv",
        "snapshot.csv",
        "genre_ratings.csv",
        "actor_pairs.csv",
    ]
    missing = [name for name in required if not (RESULTS / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing SQL exports: {missing}. Run sql/13_export_results.sql first."
        )

    rating_histogram()
    horizontal_bars(
        in_russian(read_csv("top_genres.csv")),
        "genre_name",
        "movie_count",
        "Самые большие жанры",
        "15 жанров с наибольшим числом фильмов; фильм с несколькими жанрами учтён в каждом",
        "top_genres.png",
    )
    horizontal_bars(
        read_csv("director_ranking.csv"),
        "person_name",
        "director_score",
        "Рейтинг режиссёров",
        "Байесовская оценка; от 5 фильмов, у каждого от 1 000 голосов",
        "director_ranking.png",
        value_format=lambda value: ru(value, 3),
        axis_start=6.5,
    )
    horizontal_bars(
        in_russian(read_csv("genre_ratings.csv")),
        "genre_name",
        "avg_rating",
        "Жанры с самой высокой оценкой",
        "Средний рейтинг IMDb; фильмы от 1 000 голосов, жанры от 100 таких фильмов",
        "genre_ratings.png",
        value_format=lambda value: ru(value, 2),
        axis_start=5.5,
    )
    horizontal_bars(
        read_csv("actor_pairs.csv"),
        "actor_pair",
        "films_together",
        "Пары актёров, которые чаще всего снимаются вместе",
        "Число общих фильмов в основном составе; фильмы от 100 голосов",
        "actor_pairs.png",
    )
    release_trend()
    er_diagram()

if __name__ == "__main__":
    main()
