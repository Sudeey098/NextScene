import pandas as pd
from sklearn.preprocessing import MultiLabelBinarizer

try:
    from src.dataset_config import (
        EXTRA_MOVIES_CSV,
        MAX_YEAR,
        MIN_YEAR,
        MOVIES_CSV,
        PROCESSED_PKL,
        RATINGS_CSV,
    )
except ImportError:
    from dataset_config import (
        EXTRA_MOVIES_CSV,
        MAX_YEAR,
        MIN_YEAR,
        MOVIES_CSV,
        PROCESSED_PKL,
        RATINGS_CSV,
    )


def load_raw_movies(movies_path=MOVIES_CSV, extra_path=EXTRA_MOVIES_CSV):
    """MovieLens filmlerini ve (varsa) 2019+ ek filmleri tek tabloda birleştirir."""

    movies = pd.read_csv(movies_path)
    print("MovieLens film sayısı:", len(movies))

    if extra_path is not None and extra_path.exists():
        extra = pd.read_csv(extra_path)

        # MovieLens ileride güncellenirse aynı film iki kez girmesin
        extra = extra[
            ~extra["title"].isin(movies["title"])
            & ~extra["movieId"].isin(movies["movieId"])
        ]
        print("Ek film sayısı (movies_extra.csv):", len(extra))
        movies = pd.concat([movies, extra], ignore_index=True)
    else:
        print("movies_extra.csv bulunamadı; yalnızca MovieLens filmleri kullanılacak.")

    return movies


def process_data(
    movies_path=MOVIES_CSV,
    extra_path=EXTRA_MOVIES_CSV,
    ratings_path=RATINGS_CSV,
    output_path=PROCESSED_PKL,
    min_year=MIN_YEAR,
    max_year=MAX_YEAR,
):

    # 1. Veri setlerini oku
    movies = load_raw_movies(movies_path, extra_path)
    print("Başlangıç film sayısı:", len(movies))

    ratings = None
    if ratings_path is not None and ratings_path.exists():
        ratings = pd.read_csv(ratings_path)
        print("Puanlama sayısı:", len(ratings))

    movies = movies.dropna(subset=["movieId", "title", "genres"]).copy()

    # 2. Film yılını ayır
    movies["year"] = movies["title"].str.extract(
        r"\((\d{4})\)\s*$"
    )

    # 3. Film adını ayır
    movies["name"] = movies["title"].str.replace(
        r"\s*\(\d{4}\)\s*$", "", regex=True
    ).str.strip()

    # 4. Eksik verileri temizle
    movies = movies.dropna(
        subset=["movieId", "name", "year", "genres"]
    )

    movies = movies[movies["name"] != ""]

    movies["genres"] = movies["genres"].astype(str).str.strip()
    movies = movies[movies["genres"] != ""]

    movies = movies[
        movies["genres"] != "(no genres listed)"
    ]

    # 5. Tekrar eden filmleri temizle
    movies = movies.drop_duplicates(
        subset=["movieId"]
    )

    # 6. Veri tipini ve indeksleri düzenle
    movies["year"] = movies["year"].astype(int)

    # 6b. Yalnızca min_year - max_year arasındaki filmleri tut
    before_filter = len(movies)
    movies = movies[
        (movies["year"] >= min_year) & (movies["year"] <= max_year)
    ]
    print(
        f"{min_year}-{max_year} aralığı dışında kalan "
        f"{before_filter - len(movies)} film çıkarıldı."
    )

    movies = movies.reset_index(drop=True)

    if movies.empty:
        raise ValueError(
            f"{min_year}-{max_year} aralığında işlenecek film bulunamadı."
        )

    # 7. Film türlerini listeye çevir
    movies["genre_list"] = movies["genres"].str.split("|")

    # 8. Türleri sayısallaştır
    mlb = MultiLabelBinarizer()

    genre_matrix = mlb.fit_transform(
        movies["genre_list"]
    )

    # 9. Tür matrisini DataFrame'e dönüştür
    genre_df = pd.DataFrame(
        genre_matrix,
        columns=mlb.classes_
    )

    genre_df = genre_df.add_prefix("genre_")

    # 10. Tabloları birleştir
    movies_processed = pd.concat(
        [movies, genre_df], axis=1
    )

    # 11. İşlenmiş verileri kaydet
    output_path.parent.mkdir(parents=True, exist_ok=True)
    movies_processed.to_pickle(output_path)

    print("Temizlenmiş film sayısı:", len(movies_processed))
    print(
        "Yıl aralığı:",
        int(movies_processed["year"].min()),
        "-",
        int(movies_processed["year"].max()),
    )
    if ratings is not None:
        kept = ratings["movieId"].isin(movies_processed["movieId"]).sum()
        print(f"Kapsamdaki filmlere ait puanlama sayısı: {kept} / {len(ratings)}")
    print("Tür sayısı:", len(mlb.classes_))
    print("Veri işleme tamamlandı!")

    return movies_processed


if __name__ == "__main__":
    process_data()
