"""Tests for prefix search suggestions, 10 prominent actors, and friends best-match features."""

import sys
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "movies_processed.pkl"
RATINGS_PATH = BASE_DIR / "data" / "ratings.csv"

sys.path.insert(0, str(BASE_DIR / "src"))

import actors  # noqa: E402
import auth_and_ratings  # noqa: E402
import friends  # noqa: E402
import movie_ratings  # noqa: E402
import search_ui  # noqa: E402


# ----------------------------------------------------------------------
# 1. Prefix movie search suggestions
# ----------------------------------------------------------------------
def test_suggest_movies_by_prefix_initial_letters():
    movies = pd.read_pickle(DATA_PATH)
    ratings_stats = movie_ratings.load_dataset_ratings_stats(RATINGS_PATH)

    int_suggestions = movie_ratings.suggest_movies_by_prefix(
        movies, "Int", ratings_stats=ratings_stats, limit=10
    )
    assert not int_suggestions.empty
    assert len(int_suggestions) <= 10
    # Every top suggestion should start with 'int' (case-insensitive)
    for title in int_suggestions["title"].head(5):
        norm = movie_ratings.normalize_display_title(title).lower()
        assert title.lower().startswith("int") or norm.startswith("int")
    assert any("Interstellar" in t for t in int_suggestions["title"])

    # Inverted MovieLens articles: typing "The Mat" matches "Matrix, The (1999)"
    mat_suggestions = movie_ratings.suggest_movies_by_prefix(
        movies, "The Mat", ratings_stats=ratings_stats, limit=10
    )
    assert any("Matrix, The (1999)" == t for t in mat_suggestions["title"])

    # Empty or unmatched queries return empty DataFrame
    assert movie_ratings.suggest_movies_by_prefix(movies, "", ratings_stats).empty
    assert movie_ratings.suggest_movies_by_prefix(movies, "zzzzqqqq9999", ratings_stats).empty


# ----------------------------------------------------------------------
# 2. 10 prominent actors & top 5 highest-rated films from ratings.csv
# ----------------------------------------------------------------------
def test_prominent_actors_top_5_sorted_with_plot_and_cast():
    movies = pd.read_pickle(DATA_PATH)
    ratings_stats = movie_ratings.load_dataset_ratings_stats(RATINGS_PATH)
    actor_list = actors.get_prominent_actors()

    assert len(actor_list) == 10
    assert len({a["name"] for a in actor_list}) == 10

    for actor in actor_list:
        top_5 = actors.get_actor_top_movies(
            actor["name"],
            movies_df=movies,
            ratings_stats=ratings_stats,
            top_n=5,
            use_tmdb=False,
        )
        assert len(top_5) == 5, f"{actor['name']} should return 5 movies"
        # Sorted descending by rating
        ratings_vals = [m["avg_rating"] for m in top_5]
        assert ratings_vals == sorted(ratings_vals, reverse=True), (
            f"{actor['name']} films are not sorted descending by rating: {ratings_vals}"
        )
        for film in top_5:
            assert film["avg_rating"] > 0
            assert film["rating_count"] > 0
            assert isinstance(film["overview"], str) and len(film["overview"].strip()) > 20
            assert isinstance(film["cast"], list) and len(film["cast"]) >= 3


def test_actor_unknown_returns_empty():
    movies = pd.read_pickle(DATA_PATH)
    assert actors.get_actor_top_movies("Unknown Actor XYZ", movies) == []


# ----------------------------------------------------------------------
# 3. Friends requests & dual-user best-matched movie
# ----------------------------------------------------------------------
def test_friend_request_lifecycle(tmp_path):
    db = tmp_path / "friends.db"
    alice, _ = auth_and_ratings.register_user("alice_f", "pass123", db_path=db)
    bob, _ = auth_and_ratings.register_user("bob_f", "pass123", db_path=db)
    carol, _ = auth_and_ratings.register_user("carol_f", "pass123", db_path=db)

    # Validation checks
    ok, _ = friends.send_friend_request(alice["id"], "", db_path=db)
    assert not ok
    ok, _ = friends.send_friend_request(alice["id"], "nonexistent_user", db_path=db)
    assert not ok
    ok, _ = friends.send_friend_request(alice["id"], "alice_f", db_path=db)
    assert not ok

    # Send request Alice -> Bob (case-insensitive username)
    ok, _ = friends.send_friend_request(alice["id"], "BOB_F", db_path=db)
    assert ok
    assert not friends.are_friends(alice["id"], bob["id"], db_path=db)

    # Duplicate outgoing request rejected
    ok_dup, _ = friends.send_friend_request(alice["id"], "bob_f", db_path=db)
    assert not ok_dup

    incoming_bob = friends.get_incoming_friend_requests(bob["id"], db_path=db)
    assert len(incoming_bob) == 1
    assert incoming_bob[0]["sender_username"] == "alice_f"
    outgoing_alice = friends.get_outgoing_friend_requests(alice["id"], db_path=db)
    assert len(outgoing_alice) == 1
    assert outgoing_alice[0]["receiver_username"] == "bob_f"

    # Bob accepts request -> both are now friends
    ok_acc, _ = friends.respond_to_friend_request(
        incoming_bob[0]["request_id"], bob["id"], accept=True, db_path=db
    )
    assert ok_acc
    assert friends.are_friends(alice["id"], bob["id"], db_path=db)
    assert [f["username"] for f in friends.get_friends(alice["id"], db_path=db)] == ["bob_f"]
    assert [f["username"] for f in friends.get_friends(bob["id"], db_path=db)] == ["alice_f"]

    # Mutual request auto-accepts (Alice -> Carol, then Carol -> Alice)
    ok_c1, _ = friends.send_friend_request(alice["id"], "carol_f", db_path=db)
    assert ok_c1
    ok_c2, msg_c2 = friends.send_friend_request(carol["id"], "alice_f", db_path=db)
    assert ok_c2
    assert "artık arkadaşsınız" in msg_c2
    assert friends.are_friends(alice["id"], carol["id"], db_path=db)

    # Remove friend
    assert friends.remove_friend(alice["id"], carol["id"], db_path=db)
    assert not friends.are_friends(alice["id"], carol["id"], db_path=db)


def test_best_matched_movie_for_friends(tmp_path):
    db = tmp_path / "friend_match.db"
    movies = pd.read_pickle(DATA_PATH)
    ratings_stats = movie_ratings.load_dataset_ratings_stats(RATINGS_PATH)

    u1, _ = auth_and_ratings.register_user("action_fan", "pass123", db_path=db)
    u2, _ = auth_and_ratings.register_user("comedy_fan", "pass123", db_path=db)

    # Before accepting friendship -> not_friends
    res_before = friends.find_best_matched_movie_for_friends(
        u1["id"], u2["id"], movies, ratings_stats=ratings_stats, db_path=db
    )
    assert res_before["status"] == "not_friends"
    assert res_before["best_movie"] is None

    # Accept friendship
    friends.send_friend_request(u1["id"], "comedy_fan", db_path=db)
    req = friends.get_incoming_friend_requests(u2["id"], db_path=db)[0]
    friends.respond_to_friend_request(req["request_id"], u2["id"], accept=True, db_path=db)

    # Neither has watched anything yet
    res_empty = friends.find_best_matched_movie_for_friends(
        u1["id"], u2["id"], movies, ratings_stats=ratings_stats, db_path=db
    )
    assert res_empty["status"] == "no_watched_movies"
    assert res_empty["best_movie"] is None

    # Find a pure Action movie and a pure Comedy movie in the dataset
    pure_action_id = int(movies[movies["genres"] == "Action"].iloc[0]["movieId"])
    pure_comedy_id = int(movies[movies["genres"] == "Comedy"].iloc[0]["movieId"])

    auth_and_ratings.set_watch_status(u1["id"], pure_action_id, True, db_path=db)
    auth_and_ratings.set_movie_rating(u1["id"], pure_action_id, 5, db_path=db)

    # Only u1 has watched -> preliminary status
    res_one = friends.find_best_matched_movie_for_friends(
        u1["id"], u2["id"], movies, ratings_stats=ratings_stats, db_path=db
    )
    assert res_one["status"] == "missing_one_user_history"
    assert res_one["best_movie"] is not None

    # Now u2 watches a pure Comedy movie
    auth_and_ratings.set_watch_status(u2["id"], pure_comedy_id, True, db_path=db)
    auth_and_ratings.set_movie_rating(u2["id"], pure_comedy_id, 5, db_path=db)

    res_both = friends.find_best_matched_movie_for_friends(
        u1["id"], u2["id"], movies, ratings_stats=ratings_stats, db_path=db
    )
    assert res_both["status"] == "ok"
    best = res_both["best_movie"]
    assert best is not None
    # Must exclude already watched movies
    assert best["movieId"] not in {pure_action_id, pure_comedy_id}
    # Best match should combine both Action and Comedy tastes!
    assert "Action" in best["genres"] and "Comedy" in best["genres"]
    assert 0.0 < best["match_score"] <= 1.0
    assert best["user_a_match"] > 0.5
    assert best["user_b_match"] > 0.5


# ----------------------------------------------------------------------
# 4. End-to-end Streamlit UI integration tests (AppTest)
# ----------------------------------------------------------------------
def test_google_search_index_structure():
    movies = pd.read_pickle(DATA_PATH)
    ratings_stats = movie_ratings.load_dataset_ratings_stats(RATINGS_PATH)

    index = search_ui.build_search_index(movies, ratings_stats)
    assert len(index) == len(movies)
    # Each entry: [movieId, raw_title, display_title, year_str, popularity]
    matrix_entries = [row for row in index if row[1] == "Matrix, The (1999)"]
    assert len(matrix_entries) == 1
    assert matrix_entries[0][2] == "The Matrix (1999)"
    assert matrix_entries[0][3] == "1999"
    assert matrix_entries[0][4] > 0


def test_ui_search_suggestions_and_actors_in_recommendations(tmp_path, monkeypatch):
    test_db = tmp_path / "ui_rec.db"
    monkeypatch.setattr(auth_and_ratings, "DB_PATH", test_db)
    auth_and_ratings.register_user("tester_ui", "pass123", db_path=test_db)

    at = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=30).run()
    at.text_input(key="login_username").set_value("tester_ui")
    at.text_input(key="login_password").set_value("pass123")
    at.button[0].click().run()
    assert not at.error
    assert not at.exception

    # Go to FİLM ÖNERİSİ -> Google-style search component renders without errors
    at.sidebar.radio[0].set_value("FİLM ÖNERİSİ").run()
    assert not at.exception
    assert not at.error

    # Select Inception (movieId 79132) from the search bar -> recommendations appear immediately
    at.selectbox(key="rec_google_search_fallback").select(79132).run()
    assert not at.exception
    assert any("Öneriler Hazır!" in s.value for s in at.success)
    assert any("Inception (2010)" in s.value for s in at.success)

    # 10 prominent actors are rendered; click Leonardo DiCaprio -> top 5 films with plot & cast
    actor_btns = [b for b in at.button if b.label.startswith("🌟 ")]
    assert len(actor_btns) == 10
    leo_btn = next(b for b in actor_btns if "Leonardo DiCaprio" in b.label)
    leo_btn.click().run()
    assert not at.exception
    assert any("Leonardo DiCaprio — En Yüksek Puanlı İlk 5 Filmi" in m.value for m in at.markdown)
    assert sum("Konu Özeti:" in m.value for m in at.markdown) == 5
    assert sum("Oyuncu Kadrosu:" in m.value for m in at.markdown) == 5


def test_ui_friends_request_accept_and_best_match(tmp_path, monkeypatch):
    test_db = tmp_path / "ui_friends.db"
    monkeypatch.setattr(auth_and_ratings, "DB_PATH", test_db)

    u_alice, _ = auth_and_ratings.register_user("alice_ui", "pass123", db_path=test_db)
    u_bob, _ = auth_and_ratings.register_user("bob_ui", "pass123", db_path=test_db)

    # Both users mark movies as watched
    auth_and_ratings.set_watch_status(u_alice["id"], 1, True, db_path=test_db)  # Toy Story
    auth_and_ratings.set_movie_rating(u_alice["id"], 1, 5, db_path=test_db)
    auth_and_ratings.set_watch_status(u_bob["id"], 79132, True, db_path=test_db)  # Inception
    auth_and_ratings.set_movie_rating(u_bob["id"], 79132, 5, db_path=test_db)

    # Alice logs in and sends a friend request to bob_ui
    at_alice = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=30).run()
    at_alice.text_input(key="login_username").set_value("alice_ui")
    at_alice.text_input(key="login_password").set_value("pass123")
    at_alice.button[0].click().run()

    at_alice.sidebar.radio[0].set_value("ARKADAŞLAR").run()
    assert not at_alice.exception
    at_alice.text_input(key="friend_username_input").set_value("bob_ui")
    send_btn = next(b for b in at_alice.button if "Arkadaşlık İsteği Gönder" in b.label)
    send_btn.click().run()
    assert not at_alice.exception
    assert any("arkadaşlık isteği gönderildi" in s.value for s in at_alice.success)

    # Bob logs in, sees pending notification, goes to ARKADAŞLAR, accepts request
    at_bob = AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=30).run()
    at_bob.text_input(key="login_username").set_value("bob_ui")
    at_bob.text_input(key="login_password").set_value("pass123")
    at_bob.button[0].click().run()
    assert any("bekleyen arkadaşlık isteğiniz" in i.value for i in at_bob.sidebar.info)

    at_bob.sidebar.radio[0].set_value("ARKADAŞLAR").run()
    assert not at_bob.exception
    accept_btn = next(b for b in at_bob.button if b.label == "✅ Kabul Et")
    accept_btn.click().run()
    assert not at_bob.exception
    assert any("İkiniz İçin En İyi Eşleşen Film" in m.value for m in at_bob.markdown)
    assert any("Ortak film öneriniz hazır" in s.value or "en iyi eşleşen film bulundu" in s.value for s in at_bob.success)
