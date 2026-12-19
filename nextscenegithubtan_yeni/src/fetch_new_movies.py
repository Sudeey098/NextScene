"""TMDB'den 2019 ve sonrası filmleri çekip data/movies_extra.csv dosyasına ekler.

MovieLens (ml-latest-small) 2018'de bittiği için güncel filmler (2019-2026)
buradan gelir. Çıktı MovieLens biçimindedir: movieId,title,genres

Kullanım (proje klasöründen, .env içinde TMDB_API_KEY tanımlıyken):

    python src/fetch_new_movies.py                      # 2019-2026, yılda ~200 film
    python src/fetch_new_movies.py --pages 25           # yılda ~500 film
    python src/fetch_new_movies.py --from-year 2024     # yalnızca 2024+
    python src/fetch_new_movies.py --dry-run            # dosyaya yazmadan dene

Ardından veriyi ve modeli yeniden üretin:

    python src/data_processing.py
    python src/recommender.py

Mevcut movieId değerleri korunur (kullanıcı oyları bu id'lere bağlıdır); yeni
filmler en büyük id'den sonra numaralandırılır.
"""

import argparse
import re
import sys
import time
from datetime import date

import pandas as pd
import requests

try:
    from src.dataset_config import (
        EXTRA_ID_START,
        EXTRA_MOVIES_CSV,
        MAX_YEAR,
        MIN_YEAR,
        MOVIES_CSV,
    )
    from src.tmdb_client import TMDB_BASE_URL, get_api_key
except ImportError:
    from dataset_config import (
        EXTRA_ID_START,
        EXTRA_MOVIES_CSV,
        MAX_YEAR,
        MIN_YEAR,
        MOVIES_CSV,
    )
    from tmdb_client import TMDB_BASE_URL, get_api_key

# MovieLens ml-latest-small 2018'de bitiyor; varsayılan olarak buradan devam edilir.
DEFAULT_FROM_YEAR = 2019
REQUEST_DELAY = 0.1  # saniye; TMDB sınırlarını zorlamamak için

# TMDB tür id'si -> MovieLens tür adı (modelin kullandığı 19 tür ile uyumlu).
# History (36) ve TV Movie (10770) MovieLens'te karşılığı olmadığı için atlanır.
TMDB_TO_MOVIELENS_GENRE = {
    28: "Action",
    12: "Adventure",
    16: "Animation",
    35: "Comedy",
    80: "Crime",
    99: "Documentary",
    18: "Drama",
    10751: "Children",
    14: "Fantasy",
    27: "Horror",
    10402: "Musical",
    9648: "Mystery",
    10749: "Romance",
    878: "Sci-Fi",
    53: "Thriller",
    10752: "War",
    37: "Western",
}


def map_genres(genre_ids) -> str:
    """TMDB tür id listesini 'Action|Adventure|Sci-Fi' biçimine çevirir."""
    names = {
        TMDB_TO_MOVIELENS_GENRE[gid]
        for gid in (genre_ids or [])
        if gid in TMDB_TO_MOVIELENS_GENRE
    }
    return "|".join(sorted(names))


def to_movielens_title(title: str, year: int) -> str:
    """'The Batman', 2022 -> 'Batman, The (2022)' (MovieLens başlık biçimi)."""
    clean = re.sub(r"\s*\(\d{4}\)\s*$", "", str(title)).strip()
    match = re.match(r"^(The|A|An)\s+(.+)$", clean)
    if match:
        clean = f"{match.group(2)}, {match.group(1)}"
    return f"{clean} ({int(year)})"


def title_key(title: str) -> str:
    """Aynı filmi farklı yazımlarla yakalamak için normalleştirilmiş anahtar."""
    text = str(title).strip()
    year_match = re.search(r"\((\d{4})\)\s*$", text)
    year = year_match.group(1) if year_match else ""
    text = re.sub(r"\s*\(\d{4}\)\s*$", "", text)
    inverted = re.match(r"^(.*),\s*(The|A|An)$", text, flags=re.IGNORECASE)
    if inverted:
        text = f"{inverted.group(2)} {inverted.group(1)}"
    text = re.sub(r"^(the|a|an)\s+", "", text.lower())
    return re.sub(r"[^a-z0-9]", "", text) + year


def _discover_page(api_key, year, page, min_votes, today, timeout=15):
    params = {
        "api_key": api_key,
        "language": "en-US",
        "include_adult": "false",
        "primary_release_year": year,
        "primary_release_date.lte": today.isoformat(),
        "sort_by": "popularity.desc",
        "vote_count.gte": min_votes,
        "page": page,
    }
    response = requests.get(
        f"{TMDB_BASE_URL}/discover/movie", params=params, timeout=timeout
    )
    if response.status_code == 429:  # hız sınırı: bir kez bekleyip tekrar dene
        time.sleep(float(response.headers.get("Retry-After", 2)))
        response = requests.get(
            f"{TMDB_BASE_URL}/discover/movie", params=params, timeout=timeout
        )
    response.raise_for_status()
    return response.json()


def fetch_year(api_key, year, pages, min_votes, today, delay=REQUEST_DELAY):
    """Bir yıla ait en popüler filmleri (MovieLens biçiminde) döndürür."""
    rows = []
    for page in range(1, pages + 1):
        data = _discover_page(api_key, year, page, min_votes, today)
        for item in data.get("results", []):
            release = item.get("release_date") or ""
            if len(release) < 4 or not release[:4].isdigit():
                continue
            release_year = int(release[:4])
            if not (MIN_YEAR <= release_year <= MAX_YEAR):
                continue
            if release > today.isoformat():  # henüz vizyona girmemiş
                continue
            genres = map_genres(item.get("genre_ids"))
            title = (item.get("title") or "").strip()
            if not genres or not title:
                continue
            rows.append(
                {
                    "title": to_movielens_title(title, release_year),
                    "genres": genres,
                }
            )
        if page >= int(data.get("total_pages", page) or page):
            break
        time.sleep(delay)
    return rows


def fetch_new_movies(
    from_year=DEFAULT_FROM_YEAR,
    to_year=MAX_YEAR,
    pages=10,
    min_votes=25,
    movies_path=MOVIES_CSV,
    extra_path=EXTRA_MOVIES_CSV,
    dry_run=False,
    today=None,
    delay=REQUEST_DELAY,
):
    """Yeni filmleri çeker; var olanları (ve id'lerini) bozmadan extra CSV'ye ekler."""
    today = today or date.today()
    from_year = max(int(from_year), MIN_YEAR)
    to_year = min(int(to_year), MAX_YEAR)
    if from_year > to_year:
        raise ValueError("Başlangıç yılı bitiş yılından büyük olamaz.")

    api_key = get_api_key()

    if extra_path.exists():
        existing = pd.read_csv(extra_path)
    else:
        existing = pd.DataFrame(columns=["movieId", "title", "genres"])

    known_keys = set(existing["title"].map(title_key))
    if movies_path.exists():
        known_keys |= set(pd.read_csv(movies_path)["title"].map(title_key))

    next_id = max(int(existing["movieId"].max()) + 1 if len(existing) else 0, EXTRA_ID_START)

    new_rows = []
    for year in range(from_year, to_year + 1):
        fetched = fetch_year(api_key, year, pages, min_votes, today, delay=delay)
        added = 0
        for row in fetched:
            key = title_key(row["title"])
            if key in known_keys:
                continue
            known_keys.add(key)
            new_rows.append({"movieId": next_id, **row})
            next_id += 1
            added += 1
        print(f"{year}: {len(fetched)} film bulundu, {added} yeni film eklendi")

    if new_rows and not dry_run:
        combined = pd.concat([existing, pd.DataFrame(new_rows)], ignore_index=True)
        extra_path.parent.mkdir(parents=True, exist_ok=True)
        combined.to_csv(extra_path, index=False, encoding="utf-8")
        print(f"{extra_path} güncellendi (toplam {len(combined)} ek film).")
    elif dry_run:
        print(f"Dry-run: {len(new_rows)} film eklenecekti, dosya değiştirilmedi.")
    else:
        print("Eklenecek yeni film bulunamadı.")

    return new_rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--from-year", type=int, default=DEFAULT_FROM_YEAR)
    parser.add_argument("--to-year", type=int, default=MAX_YEAR)
    parser.add_argument("--pages", type=int, default=10, help="yıl başına sayfa (20 film/sayfa)")
    parser.add_argument("--min-votes", type=int, default=25, help="en az oy sayısı")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        fetch_new_movies(
            from_year=args.from_year,
            to_year=args.to_year,
            pages=args.pages,
            min_votes=args.min_votes,
            dry_run=args.dry_run,
        )
    except ValueError as err:
        sys.exit(str(err))
    except requests.exceptions.HTTPError as err:
        status = err.response.status_code if err.response is not None else None
        if status in (401, 403):
            sys.exit("TMDB API anahtarı geçersiz veya yetkisiz (.env içindeki TMDB_API_KEY).")
        sys.exit(f"TMDB isteği başarısız: {err}")
    except requests.exceptions.RequestException as err:
        sys.exit(f"TMDB bağlantı hatası: {err}")


if __name__ == "__main__":
    main()
