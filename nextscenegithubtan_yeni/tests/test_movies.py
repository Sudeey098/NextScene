import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import joblib
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "movies_processed.pkl"
MODEL_PATH = BASE_DIR / "models" / "knn_model.pkl"

sys.path.insert(0, str(BASE_DIR / "src"))

import auth_and_ratings  # noqa: E402
from recommender import get_recommendations, load_data  # noqa: E402
import tmdb_client  # noqa: E402
import data_processing  # noqa: E402
import fetch_new_movies  # noqa: E402
from dataset_config import EXTRA_ID_START, MAX_YEAR, MIN_YEAR  # noqa: E402


def test_movies_data():
    movies = pd.read_pickle(DATA_PATH)

    assert isinstance(movies, pd.DataFrame)
    assert not movies.empty


def test_movies_have_required_columns():
    movies = pd.read_pickle(DATA_PATH)

    assert "name" in movies.columns
    assert "year" in movies.columns
    assert "genres" in movies.columns


def test_knn_model():
    model = joblib.load(MODEL_PATH)

    assert model is not None


def test_movie_year_filtering():
    movies = pd.read_pickle(DATA_PATH)

    min_year = int(movies["year"].min())
    max_year = int(movies["year"].max())

    filtered_movies = movies[
        (movies["year"] >= min_year) &
        (movies["year"] <= max_year)
    ]

    assert not filtered_movies.empty
    assert filtered_movies["year"].min() >= min_year
    assert filtered_movies["year"].max() <= max_year


def test_empty_year_filter():
    movies = pd.read_pickle(DATA_PATH)

    filtered_movies = movies[
        (movies["year"] == 9999)
    ]

    assert filtered_movies.empty


def test_recommendations():
    movies = pd.read_pickle(DATA_PATH)
    bundle = joblib.load(MODEL_PATH)

    movie_title = movies.iloc[0]["title"]

    recommendations = get_recommendations(
        movie_title=movie_title,
        df=movies,
        bundle=bundle
    )

    assert not recommendations.empty
    assert "title" in recommendations.columns
    assert "similarity" in recommendations.columns
    assert len(recommendations) <= 5


def test_invalid_movie_recommendation():
    movies = pd.read_pickle(DATA_PATH)
    bundle = joblib.load(MODEL_PATH)

    recommendations = get_recommendations(
        movie_title="Bu Film Kesinlikle Yok 9999",
        df=movies,
        bundle=bundle
    )

    assert recommendations.empty


def test_recommendations_by_movie_id_and_duplicates():
    movies = pd.read_pickle(DATA_PATH)
    bundle = joblib.load(MODEL_PATH)

    # Dataset contains two distinct movies titled "Emma (1996)" (838 and 26958)
    recs_1 = get_recommendations(movie_id=838, df=movies, bundle=bundle)
    recs_2 = get_recommendations(movie_id=26958, df=movies, bundle=bundle)

    assert not recs_1.empty
    assert not recs_2.empty
    assert 838 not in recs_1["movieId"].tolist()
    assert 26958 not in recs_2["movieId"].tolist()
    assert (recs_1["similarity"] >= 0.0).all() and (recs_1["similarity"] <= 1.0).all()
    assert recs_1["similarity"].is_monotonic_decreasing
    assert not recs_1["movieId"].equals(recs_2["movieId"])


def test_recommendations_edge_cases():
    movies = pd.read_pickle(DATA_PATH)
    bundle = joblib.load(MODEL_PATH)

    assert get_recommendations(movie_title=None, df=movies, bundle=bundle).empty
    assert get_recommendations(movie_title="   ", df=movies, bundle=bundle).empty
    assert get_recommendations(movie_id=1, n=0, df=movies, bundle=bundle).empty

    many_recs = get_recommendations(movie_id=1, n=60, df=movies, bundle=bundle)
    assert len(many_recs) == 60

    reindexed = movies.copy()
    reindexed.index = reindexed["movieId"]
    recs_reindexed = get_recommendations(movie_id=1, df=reindexed, bundle=bundle)
    assert len(recs_reindexed) == 5

    with pytest.raises(ValueError):
        get_recommendations(movie_id=1, df=movies.head(10), bundle=bundle)


# ----------------------------------------------------------------------
# Dataset scope: 1970 - 2026 (latest films included)
# ----------------------------------------------------------------------
def test_dataset_year_range():
    movies = pd.read_pickle(DATA_PATH)

    assert (MIN_YEAR, MAX_YEAR) == (1970, 2026)
    assert int(movies["year"].min()) >= MIN_YEAR
    assert int(movies["year"].max()) <= MAX_YEAR
    assert int(movies["year"].max()) == MAX_YEAR  # newest films are present


def test_dataset_contains_latest_films():
    movies = pd.read_pickle(DATA_PATH)

    for year in (2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026):
        assert (movies["year"] == year).sum() > 0, f"{year} yılına ait film yok"


def test_dataset_movie_ids_unique_and_extra_ids_do_not_collide():
    movies = pd.read_pickle(DATA_PATH)

    assert movies["movieId"].is_unique
    recent = movies[movies["year"] >= 2019]
    assert (recent["movieId"] >= EXTRA_ID_START).all()
    assert (movies[movies["year"] < 2019]["movieId"] < EXTRA_ID_START).all()


def test_model_matches_processed_data():
    movies = pd.read_pickle(DATA_PATH)
    bundle = joblib.load(MODEL_PATH)

    assert bundle["model"].n_samples_fit_ == len(movies)


def _write_movies_csv(path, rows):
    pd.DataFrame(rows, columns=["movieId", "title", "genres"]).to_csv(path, index=False)


def test_process_data_filters_to_year_range_and_merges_extra(tmp_path):
    movies_csv = tmp_path / "movies.csv"
    extra_csv = tmp_path / "movies_extra.csv"
    out_pkl = tmp_path / "out.pkl"

    _write_movies_csv(
        movies_csv,
        [
            (1, "Old Classic (1969)", "Drama"),
            (2, "Edge Start (1970)", "Comedy|Drama"),
            (3, "Recent Film (2018)", "Action"),
            (4, "No Genre (2000)", "(no genres listed)"),
            (5, "Too Far (2027)", "Drama"),
        ],
    )
    _write_movies_csv(
        extra_csv,
        [
            (EXTRA_ID_START, "New Hit (2026)", "Adventure|Sci-Fi"),
            (EXTRA_ID_START + 1, "Recent Film (2018)", "Action"),  # duplicate title
        ],
    )

    result = data_processing.process_data(
        movies_path=movies_csv,
        extra_path=extra_csv,
        ratings_path=None,
        output_path=out_pkl,
    )

    assert sorted(result["title"]) == ["Edge Start (1970)", "New Hit (2026)", "Recent Film (2018)"]
    assert int(result["year"].min()) == 1970
    assert int(result["year"].max()) == 2026
    assert "genre_Sci-Fi" in result.columns
    assert pd.read_pickle(out_pkl).equals(result)


def test_process_data_without_extra_file(tmp_path):
    movies_csv = tmp_path / "movies.csv"
    _write_movies_csv(movies_csv, [(1, "Solo (1990)", "Drama"), (2, "Ancient (1950)", "Drama")])

    result = data_processing.process_data(
        movies_path=movies_csv,
        extra_path=tmp_path / "missing.csv",
        ratings_path=None,
        output_path=tmp_path / "out.pkl",
    )

    assert result["title"].tolist() == ["Solo (1990)"]


def test_fetch_helpers():
    assert fetch_new_movies.to_movielens_title("The Batman", 2022) == "Batman, The (2022)"
    assert fetch_new_movies.to_movielens_title("A Minecraft Movie", 2025) == "Minecraft Movie, A (2025)"
    assert fetch_new_movies.to_movielens_title("Dune: Part Two", 2024) == "Dune: Part Two (2024)"
    assert fetch_new_movies.to_movielens_title("Theory of Everything", 2014) == "Theory of Everything (2014)"

    # TMDB genre ids -> MovieLens names (Family -> Children, Science Fiction -> Sci-Fi)
    assert fetch_new_movies.map_genres([878, 28, 12]) == "Action|Adventure|Sci-Fi"
    assert fetch_new_movies.map_genres([10751, 16]) == "Animation|Children"
    assert fetch_new_movies.map_genres([36, 10770]) == ""  # History / TV Movie are dropped
    assert fetch_new_movies.map_genres(None) == ""

    key_a = fetch_new_movies.title_key("Matrix, The (1999)")
    key_b = fetch_new_movies.title_key("The Matrix (1999)")
    assert key_a == key_b


def test_fetch_new_movies_with_mocked_tmdb(tmp_path, monkeypatch):
    from datetime import date

    monkeypatch.setenv("TMDB_API_KEY", "fake-key")
    movies_csv = tmp_path / "movies.csv"
    extra_csv = tmp_path / "movies_extra.csv"
    _write_movies_csv(movies_csv, [(1, "Toy Story (1995)", "Animation|Children")])

    payload = {
        "total_pages": 1,
        "results": [
            {"title": "The New Hit", "release_date": "2025-06-01", "genre_ids": [28, 878]},
            {"title": "Unreleased", "release_date": "2027-01-01", "genre_ids": [28]},
            {"title": "No Mapped Genre", "release_date": "2025-02-02", "genre_ids": [36]},
            {"title": "Toy Story", "release_date": "1995-11-22", "genre_ids": [16]},
            {"title": "No Date", "release_date": "", "genre_ids": [28]},
        ],
    }

    def fake_get(url, params=None, timeout=None):
        resp = MagicMock()
        resp.status_code = 200
        resp.raise_for_status.return_value = None
        resp.json.return_value = payload
        return resp

    with patch("fetch_new_movies.requests.get", side_effect=fake_get):
        rows = fetch_new_movies.fetch_new_movies(
            from_year=2025,
            to_year=2025,
            pages=1,
            movies_path=movies_csv,
            extra_path=extra_csv,
            today=date(2026, 12, 19),
            delay=0,
        )

        assert [r["title"] for r in rows] == ["New Hit, The (2025)"]
        saved = pd.read_csv(extra_csv)
        assert saved.iloc[0]["movieId"] == EXTRA_ID_START
        assert saved.iloc[0]["genres"] == "Action|Sci-Fi"

        # Re-running must not duplicate films or renumber existing ids
        again = fetch_new_movies.fetch_new_movies(
            from_year=2025,
            to_year=2025,
            pages=1,
            movies_path=movies_csv,
            extra_path=extra_csv,
            today=date(2026, 12, 19),
            delay=0,
        )
        assert again == []
        assert len(pd.read_csv(extra_csv)) == 1

    # Years outside 1970-2026 are clamped
    with pytest.raises(ValueError):
        fetch_new_movies.fetch_new_movies(from_year=2030, to_year=2031, extra_path=extra_csv)


def test_tmdb_client_edge_cases(monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "fake-key")

    def make_resp(payload):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = payload
        return resp

    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append((url, params))
        if url.endswith("/search/movie"):
            if params["query"] == "Matrix, The":
                return make_resp({"results": []})
            return make_resp({
                "results": [
                    {"id": 603, "title": "The Matrix", "release_date": None, "poster_path": None, "overview": ""},
                    {"id": 604, "title": "The Matrix", "release_date": "1999-03-30", "poster_path": "/m.jpg", "overview": "Sci-fi"},
                ]
            })
        return make_resp({"cast": [{"name": "Keanu Reeves"}]})

    with patch("tmdb_client.requests.get", side_effect=fake_get):
        details = tmdb_client.fetch_movie_details("Matrix, The (1999)", year="Unknown")

    assert details is not None
    assert details["id"] == 604
    assert details["year"] == "1999"
    assert details["cast"] == ["Keanu Reeves"]
    assert any(p["query"] == "The Matrix" and p.get("year") == 1999 for _, p in calls)

    with patch("tmdb_client.requests.get", return_value=make_resp({"results": [{"id": 1, "title": "X", "release_date": None}]})):
        results = tmdb_client.search_movies("X")
        assert results[0]["year"] == ""

    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    with patch("tmdb_client.os.getenv", return_value=None):
        with pytest.raises(ValueError):
            tmdb_client.get_api_key()


def test_app_streamlit_runs(tmp_path, monkeypatch):
    test_db = tmp_path / "app_test.db"
    monkeypatch.setattr(auth_and_ratings, "DB_PATH", test_db)

    at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=30).run()
    assert not at.error
    assert not at.exception
    assert any("data:image/png;base64," in m.value for m in at.markdown)
    assert len(at.sidebar.radio) == 0  # Gated behind login screen

    # Attempt login with non-existent account -> error shown
    at.text_input(key="login_username").set_value("bilinmeyen")
    at.text_input(key="login_password").set_value("1234")
    at.button[0].click().run()
    assert any("hesap bulunamadı" in e.value for e in at.error)

    # Register a new account -> automatically logs in
    at.text_input(key="register_username").set_value("sude_test")
    at.text_input(key="register_password").set_value("sifre123")
    at.text_input(key="register_password_confirm").set_value("sifre123")
    at.button[1].click().run()
    assert not at.error
    assert not at.exception
    assert len(at.sidebar.radio) == 1

    # Switch to recommendation view, fetch recommendations, and mark one watched
    at.sidebar.radio[0].set_value("FİLM ÖNERİSİ").run()
    assert not at.error
    assert not at.exception

    rec_btn = next(b for b in at.button if b.label == "Benzer Filmleri Bul")
    rec_btn.click().run()
    assert not at.error
    assert not at.exception
    assert any("Öneriler Hazır!" in s.value for s in at.success)

    watch_yes = next(b for b in at.button if b.label == "✅ İzledim")
    watch_yes.click().run()
    assert not at.error
    assert not at.exception
    # 5 clickable stars rendered after marking watched
    star_buttons = [b for b in at.button if b.label in ("★", "☆")]
    assert len(star_buttons) >= 5
    assert any("Öneriler Hazır!" in s.value for s in at.success)  # List remains visible

    # Click the 4th star -> saves 4/5 and displays average 4.00 / 5
    star_buttons[3].click().run()
    assert not at.error
    assert not at.exception
    assert any("4.00 / 5" in m.value for m in at.markdown)

    # Switch to rating & summary page
    at.sidebar.radio[0].set_value("FİLM OYLAMA & PUANLARIM").run()
    assert not at.error
    assert not at.exception

    # Logout and verify login with wrong password vs valid password
    logout_btn = next(b for b in at.sidebar.button if "Çıkış Yap" in b.label)
    logout_btn.click().run()
    assert len(at.sidebar.radio) == 0

    at.text_input(key="login_username").set_value("sude_test")
    at.text_input(key="login_password").set_value("yanlis")
    at.button[0].click().run()
    assert any("Hatalı şifre" in e.value for e in at.error)

    at.text_input(key="login_username").set_value("sude_test")
    at.text_input(key="login_password").set_value("sifre123")
    at.button[0].click().run()
    assert not at.error
    assert len(at.sidebar.radio) == 1


def test_auth_registration_and_login(tmp_path):
    db = tmp_path / "auth.db"

    assert not auth_and_ratings.user_exists("alice", db_path=db)
    user, msg = auth_and_ratings.register_user("Alice", "secret12", db_path=db)
    assert user is not None
    assert user["username"] == "Alice"
    assert auth_and_ratings.user_exists("alice", db_path=db)

    dup_user, dup_msg = auth_and_ratings.register_user("alice", "other123", db_path=db)
    assert dup_user is None
    assert "zaten kayıtlı" in dup_msg

    missing_user, missing_msg = auth_and_ratings.authenticate_user("nobody", "1234", db_path=db)
    assert missing_user is None
    assert "hesap bulunamadı" in missing_msg

    bad_user, bad_msg = auth_and_ratings.authenticate_user("Alice", "wrongpass", db_path=db)
    assert bad_user is None
    assert "Hatalı şifre" in bad_msg

    ok_user, _ = auth_and_ratings.authenticate_user("alice", "secret12", db_path=db)
    assert ok_user == user


def test_watch_status_rating_and_average(tmp_path):
    db = tmp_path / "ratings.db"
    u1, _ = auth_and_ratings.register_user("user1", "pass1", db_path=db)
    u2, _ = auth_and_ratings.register_user("user2", "pass2", db_path=db)

    # Account verification required
    with pytest.raises(ValueError):
        auth_and_ratings.set_watch_status(9999, 1, True, db_path=db)
    with pytest.raises(ValueError):
        auth_and_ratings.set_movie_rating(9999, 1, 5, db_path=db)

    # Cannot rate before marking watched
    with pytest.raises(ValueError):
        auth_and_ratings.set_movie_rating(u1["id"], 1, 4, db_path=db)

    auth_and_ratings.set_watch_status(u1["id"], 1, False, db_path=db)
    with pytest.raises(ValueError):
        auth_and_ratings.set_movie_rating(u1["id"], 1, 4, db_path=db)

    # Mark watched and rate 1-5
    auth_and_ratings.set_watch_status(u1["id"], 1, True, db_path=db)
    with pytest.raises(ValueError):
        auth_and_ratings.set_movie_rating(u1["id"], 1, 6, db_path=db)
    auth_and_ratings.set_movie_rating(u1["id"], 1, 5, db_path=db)

    auth_and_ratings.set_watch_status(u2["id"], 1, True, db_path=db)
    auth_and_ratings.set_movie_rating(u2["id"], 1, 3, db_path=db)

    stats = auth_and_ratings.get_movie_rating_stats(1, db_path=db)
    assert stats["avg_rating"] == 4.0
    assert stats["rating_count"] == 2
    assert stats["watched_count"] == 2

    # Switching u2 to unwatched clears u2's rating from the average
    auth_and_ratings.set_watch_status(u2["id"], 1, False, db_path=db)
    stats_after = auth_and_ratings.get_movie_rating_stats(1, db_path=db)
    assert stats_after["avg_rating"] == 5.0
    assert stats_after["rating_count"] == 1
    assert stats_after["watched_count"] == 1


def test_rating_ui_watched_and_stars(tmp_path):
    db = tmp_path / "ui.db"
    user, _ = auth_and_ratings.register_user("ui_user", "pass123", db_path=db)

    script = f"""
import sys
sys.path.insert(0, {repr(str(BASE_DIR / "src"))})
from rating_ui import render_movie_rating_panel
render_movie_rating_panel({user["id"]}, 1, "Toy Story (1995)", key_prefix="t", db_path={repr(str(db))})
"""
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.exception
    assert [b for b in at.button if b.label in ("★", "☆")] == []  # Hidden until marked watched

    # Click "✅ İzledim" -> 5 empty clickable stars appear
    at.button[0].click().run()
    assert not at.exception
    stars = [b for b in at.button if b.label == "☆"]
    assert len(stars) == 5

    # Click the 4th star -> 4 filled stars (★), 1 empty star (☆), and average 4.00 / 5
    stars[3].click().run()
    assert not at.exception
    assert [b.label for b in at.button if b.label in ("★", "☆")] == ["★", "★", "★", "★", "☆"]
    assert any("4.00 / 5" in m.value for m in at.markdown)
    assert any("4 / 5" in m.value for m in at.markdown)

    # Click "❌ İzlemedim" -> hides stars and clears rating
    at.button[1].click().run()
    assert not at.exception
    assert [b for b in at.button if b.label in ("★", "☆")] == []
    assert auth_and_ratings.get_movie_rating_stats(1, db_path=db)["rating_count"] == 0


def test_filter_ui_equal_min_max_year():
    script = f"""
import sys
import pandas as pd
sys.path.insert(0, {repr(str(BASE_DIR / "src"))})
from filter_ui import show_filters
df = pd.DataFrame({{
    "movieId": [1, 2],
    "title": ["Movie A (2000)", "Movie B (2000)"],
    "year": [2000, 2000],
    "genres": ["Action|Comedy", "Drama"],
    "genre_list": [["Action", "Comedy"], ["Drama"]],
}})
res = show_filters(df)
assert len(res) == 2
"""
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.exception


def test_search_ui_with_list_genres():
    df = load_data(str(DATA_PATH))
    assert isinstance(df["genres"].iloc[0], list)

    script = f"""
import sys
sys.path.insert(0, {repr(str(BASE_DIR / "src"))})
from recommender import load_data
from search_ui import render_search
df = load_data({repr(str(DATA_PATH))})
render_search(df)
"""
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.exception
    at.button[0].click().run()
    assert not at.exception


def test_recommendation_ui_renders():
    at = AppTest.from_file(str(BASE_DIR / "src" / "recommendation_ui.py"), default_timeout=30).run()
    assert not at.error
    assert not at.exception


def test_movie_details_ui_renders():
    script = f"""
import sys
from unittest.mock import patch
sys.path.insert(0, {repr(str(BASE_DIR))})
import src.movie_details_ui as md
mock_movie = {{
    "id": 1,
    "title": "Toy Story",
    "year": "1995",
    "overview": "A cowboy doll is profoundly threatened.",
    "poster_url": None,
    "cast": ["Tom Hanks", "Tim Allen"],
}}
with patch.object(md, "fetch_movie_details", return_value=mock_movie):
    md.show_best_match("Toy Story", 1995)
"""
    at = AppTest.from_string(script, default_timeout=30).run()
    assert not at.error
    assert not at.exception
    assert [s.value for s in at.subheader] == ["Toy Story"]

