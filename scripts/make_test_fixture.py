from __future__ import annotations

import gzip
import random
import sys
from pathlib import Path

NULL = r"\N"
MOVIES = 120_000
PEOPLE = 30_000
GENRES = ["Drama", "Comedy", "Action", "Documentary", "Horror", "Romance", "Thriller", "Crime"]

def write(path: Path, header: list[str], rows) -> None:
    with gzip.open(path, "wt", encoding="utf-8", newline="") as target:
        target.write("\t".join(header) + "\n")
        for row in rows:
            target.write("\t".join(row) + "\n")

def main() -> None:
    random.seed(1)
    root = Path(__file__).resolve().parents[1]
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "data/raw/imdb"
    out.mkdir(parents=True, exist_ok=True)
    ids = range(1, MOVIES + 1)

    write(out / "title.basics.tsv.gz",
          ["tconst", "titleType", "primaryTitle", "originalTitle", "isAdult",
           "startYear", "endYear", "runtimeMinutes", "genres"],
          ([f"tt{i:07d}", "movie" if i % 10 else "short", f"Film {i}", f"Film {i}", "0",
            str(1950 + i % 75), NULL, str(60 + i % 120), ",".join(random.sample(GENRES, 1 + i % 3))]
           for i in ids))
    write(out / "title.ratings.tsv.gz", ["tconst", "averageRating", "numVotes"],
          ([f"tt{i:07d}", f"{random.uniform(2, 9.5):.1f}", str(int(random.paretovariate(1) * 50))]
           for i in ids))
    write(out / "title.crew.tsv.gz", ["tconst", "directors", "writers"],
          ([f"tt{i:07d}", f"nm{i % 2000 + 1:07d}", NULL] for i in ids))
    write(out / "title.principals.tsv.gz",
          ["tconst", "ordering", "nconst", "category", "job", "characters"],
          ([f"tt{i:07d}", str(k + 1), f"nm{2001 + (i * 7 + k * 13) % 400:07d}",
            "actor" if k % 2 else "actress", NULL, '["Hero"]'] for i in ids for k in range(4)))
    write(out / "name.basics.tsv.gz",
          ["nconst", "primaryName", "birthYear", "deathYear", "primaryProfession", "knownForTitles"],
          ([f"nm{i:07d}", f"Person {i}", "1960", NULL, "actor", NULL] for i in range(1, PEOPLE + 1)))
    print(f"Wrote synthetic IMDb fixture to {out}", file=sys.stderr)

if __name__ == "__main__":
    main()
