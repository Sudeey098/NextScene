import streamlit as st
import pandas as pd
import sys
import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.append(str(BASE_DIR / "src"))
from actors_ui import render_prominent_actors_section
from auth_and_ratings import get_all_movie_rating_stats, get_user_interactions
from dataset_config import RATINGS_CSV
from filter_ui import show_filters
from friends import get_incoming_friend_requests
from friends_ui import render_friends_page
from movie_ratings import load_dataset_ratings_stats, suggest_movies_by_prefix
from rating_ui import render_auth_screen, render_movie_rating_panel
from recommender import get_recommendations
from search_ui import stil_uygula


@st.cache_data
def _read_movies_pickle(path: str) -> pd.DataFrame:
    return pd.read_pickle(path)


def load_movies() -> pd.DataFrame:
    data_path = BASE_DIR / "data" / "movies_processed.pkl"
    try:
        return _read_movies_pickle(str(data_path))
    except FileNotFoundError:
        st.error("Film veri dosyası bulunamadı.")
        return pd.DataFrame()


@st.cache_resource
def _read_knn_bundle(path: str):
    return joblib.load(path)


def load_knn_model():
    model_path = BASE_DIR / "models" / "knn_model.pkl"
    try:
        return _read_knn_bundle(str(model_path))
    except FileNotFoundError:
        st.error("KNN modeli bulunamadı.")
        return None


@st.cache_data
def _read_ratings_stats(path: str) -> pd.DataFrame:
    return load_dataset_ratings_stats(path)


def load_ratings_stats() -> pd.DataFrame:
    return _read_ratings_stats(str(RATINGS_CSV))


def _select_suggested_movie(movie_id: int) -> None:
    st.session_state["rec_selected_movie_id"] = int(movie_id)
    st.session_state["last_recs_for_id"] = int(movie_id)


def _format_genres(genres) -> str:
    if isinstance(genres, (list, tuple)):
        return ", ".join(str(g) for g in genres)
    return str(genres).replace("|", ", ")


def _build_movie_labels(df: pd.DataFrame) -> dict[int, str]:
    duplicated_titles = df["title"].duplicated(keep=False)
    return {
        int(mid): (f"{title} [ID: {int(mid)}]" if is_dup else title)
        for mid, title, is_dup in zip(df["movieId"], df["title"], duplicated_titles)
    }


st.set_page_config(
    page_title="NextScene",
    page_icon="🎬",
    layout="wide",
)

stil_uygula()

st.title("🎬 NextScene")
st.write("Film Keşfetme ve Öneri Sistemi")

current_user = render_auth_screen()
if current_user is None:
    st.stop()

st.sidebar.title("🎬 NextScene")
st.sidebar.markdown(f"👤 **{current_user['username']}**")
if st.sidebar.button("🚪 Çıkış Yap", use_container_width=True):
    for key in (
        "current_user",
        "last_recs_for_id",
        "rec_selected_movie_id",
        "rec_search_query",
        "selected_friend_id",
    ):
        st.session_state.pop(key, None)
    st.rerun()

pending_friend_requests = get_incoming_friend_requests(current_user["id"])
if pending_friend_requests:
    st.sidebar.info(
        f"📩 {len(pending_friend_requests)} bekleyen arkadaşlık isteğiniz var!"
    )

menu = st.sidebar.radio(
    "MENÜ",
    [
        "FİLM KEŞFET",
        "FİLM ÖNERİSİ",
        "ÖNE ÇIKAN OYUNCULAR",
        "FİLM OYLAMA & PUANLARIM",
        "ARKADAŞLAR",
    ],
)

with st.spinner("Film verileri ve öneri modelleri yükleniyor..."):
    movies = load_movies()
    knn_model = load_knn_model()
    dataset_ratings = load_ratings_stats()

if movies.empty:
    st.stop()

if knn_model is None:
    st.stop()

all_rating_stats = get_all_movie_rating_stats()

if menu == "FİLM KEŞFET":

    st.subheader("Film Keşfet")
    st.subheader("Film Filtreleme")

    filtered_movies = show_filters(movies)

    st.write(f"Filtrelenen film sayısı: {len(filtered_movies)}")

    if not filtered_movies.empty:
        display_df = filtered_movies[["title", "year", "genres"]].copy()
        display_df["Ortalama Puan"] = filtered_movies["movieId"].map(
            lambda mid: (
                f"{all_rating_stats[int(mid)]['avg_rating']:.2f} / 5"
                if int(mid) in all_rating_stats
                else "-"
            )
        )
        display_df["Oy Sayısı"] = filtered_movies["movieId"].map(
            lambda mid: (
                all_rating_stats[int(mid)]["rating_count"]
                if int(mid) in all_rating_stats
                else 0
            )
        )
        st.dataframe(display_df, hide_index=True)

        st.divider()
        st.subheader("⭐ Film İzleme Durumu ve Oylama")
        explore_labels = _build_movie_labels(filtered_movies)
        selected_explore_id = st.selectbox(
            "Oylamak istediğiniz filmi seçin:",
            options=list(explore_labels.keys()),
            format_func=lambda mid: explore_labels[mid],
            key="explore_rate_select",
        )
        render_movie_rating_panel(
            user_id=current_user["id"],
            movie_id=selected_explore_id,
            movie_title=explore_labels[selected_explore_id],
            key_prefix="explore",
        )

if menu == "FİLM ÖNERİSİ":

    st.subheader("Film Önerileri")

    movie_labels = _build_movie_labels(movies)

    search_query = st.text_input(
        "🔍 Film Ara (İlk harfleri yazarak önerileri görün):",
        placeholder="Örn: Int, Toy, Mat, Dar...",
        key="rec_search_query",
    )

    candidate_ids = list(movie_labels.keys())
    if search_query.strip():
        suggestions_df = suggest_movies_by_prefix(
            movies,
            search_query,
            ratings_stats=dataset_ratings,
            limit=10,
        )
        if not suggestions_df.empty:
            suggestion_ids = [int(mid) for mid in suggestions_df["movieId"].tolist()]
            candidate_ids = suggestion_ids

            st.caption(
                f"'{search_query.strip()}' ile eşleşen ilk {len(suggestion_ids)} öneri "
                "(birine tıklayarak hemen benzer filmleri görebilirsiniz):"
            )
            quick_ids = suggestion_ids[:6]
            for row_start in range(0, len(quick_ids), 3):
                row_slice = quick_ids[row_start : row_start + 3]
                sug_cols = st.columns(len(row_slice))
                for col, mid in zip(sug_cols, row_slice):
                    col.button(
                        f"🎬 {movie_labels[mid]}",
                        key=f"rec_suggestion_{mid}",
                        on_click=_select_suggested_movie,
                        args=(mid,),
                        use_container_width=True,
                    )
        else:
            st.warning(
                f"'{search_query.strip()}' ile başlayan veya eşleşen film bulunamadı."
            )

    if (
        "rec_selected_movie_id" in st.session_state
        and st.session_state["rec_selected_movie_id"] not in candidate_ids
    ):
        st.session_state["rec_selected_movie_id"] = candidate_ids[0]

    selected_movie_id = st.selectbox(
        "Bir film seçin (veya doğrudan kutuya yazarak arayın):",
        options=candidate_ids,
        format_func=lambda mid: movie_labels[mid],
        key="rec_selected_movie_id",
    )

    if st.button("Benzer Filmleri Bul"):
        st.session_state["last_recs_for_id"] = selected_movie_id

    if st.session_state.get("last_recs_for_id") == selected_movie_id:
        recommendations = get_recommendations(
            movie_id=selected_movie_id,
            df=movies,
            bundle=knn_model
        )

        if recommendations.empty:
            st.warning("Bu film için öneri bulunamadı.")

        else:
            st.success("Öneriler Hazır!")

            st.subheader("🎬 Benzer Filmler")

            for rank, (_, row) in enumerate(recommendations.iterrows(), start=1):

                similarity = max(0.0, min(1.0, float(row["similarity"])))
                percentage = similarity * 100
                rec_movie_id = int(row["movieId"])

                if rank == 1:
                    st.info("⭐ En yüksek benzerliğe sahip film")

                st.write(f"### {rank}. {row['title']}")
                st.write(f"**Yapım Yılı:** {row['year']}")
                st.write(f"**Tür:** {_format_genres(row['genres'])}")

                st.progress(
                    similarity,
                    text=f"Benzerlik: %{percentage:.0f}"
                )

                render_movie_rating_panel(
                    user_id=current_user["id"],
                    movie_id=rec_movie_id,
                    key_prefix=f"rec_{rank}",
                )

                st.divider()

    st.divider()
    render_prominent_actors_section(
        movies_df=movies,
        ratings_stats=dataset_ratings,
        key_prefix="rec_actors",
    )

if menu == "ÖNE ÇIKAN OYUNCULAR":

    render_prominent_actors_section(
        movies_df=movies,
        ratings_stats=dataset_ratings,
        key_prefix="actors_page",
    )

if menu == "FİLM OYLAMA & PUANLARIM":

    st.subheader("⭐ Film Oylama ve Ortalama Puanlar")

    movie_labels = _build_movie_labels(movies)
    selected_rate_id = st.selectbox(
        "Oylamak istediğiniz filmi arayın veya seçin:",
        options=list(movie_labels.keys()),
        format_func=lambda mid: movie_labels[mid],
        key="rate_page_select",
    )

    render_movie_rating_panel(
        user_id=current_user["id"],
        movie_id=selected_rate_id,
        movie_title=movie_labels[selected_rate_id],
        key_prefix="rate_page",
    )

    st.divider()
    col_user, col_top = st.columns(2)
    movie_lookup = movies.set_index("movieId").to_dict("index")

    with col_user:
        st.markdown("### 📋 İzlediğim ve Oyladığım Filmler")
        user_items = get_user_interactions(current_user["id"])
        if not user_items:
            st.info("Henüz izledim/izlemedim işareti yaptığınız film yok.")
        else:
            rows = []
            for item in user_items:
                meta = movie_lookup.get(item["movie_id"], {})
                avg_info = all_rating_stats.get(item["movie_id"])
                rows.append(
                    {
                        "Film": meta.get("title", f"ID {item['movie_id']}"),
                        "Durum": "İzledim" if item["watched"] else "İzlemedim",
                        "Puanım": f"{item['rating']} / 5" if item["rating"] else "-",
                        "Ortalama": (
                            f"{avg_info['avg_rating']:.2f} / 5 ({avg_info['rating_count']})"
                            if avg_info
                            else "-"
                        ),
                    }
                )
            st.dataframe(pd.DataFrame(rows), hide_index=True)

    with col_top:
        st.markdown("### 🏆 En Yüksek Puanlı Filmler")
        if not all_rating_stats:
            st.info("Henüz kullanıcılar tarafından puanlanan film yok.")
        else:
            ranked = sorted(
                all_rating_stats.items(),
                key=lambda kv: (kv[1]["avg_rating"], kv[1]["rating_count"]),
                reverse=True,
            )
            top_rows = []
            for mid, info in ranked:
                meta = movie_lookup.get(mid, {})
                top_rows.append(
                    {
                        "Film": meta.get("title", f"ID {mid}"),
                        "Ortalama Puan": f"{info['avg_rating']:.2f} / 5",
                        "Oy Sayısı": info["rating_count"],
                    }
                )
            st.dataframe(pd.DataFrame(top_rows), hide_index=True)

if menu == "ARKADAŞLAR":

    render_friends_page(
        current_user=current_user,
        movies_df=movies,
        ratings_stats=dataset_ratings,
    )


