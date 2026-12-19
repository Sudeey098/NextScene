"""
recommendation_ui.py  -  Member 2 (Cemre Ilke Aldemir)
Streamlit component that lists the 5 recommended movies.

Integration (Member 4's app.py):
    from recommendation_ui import render_recommendations
    recs = render_recommendations(selected_movie_id)   # returns the DataFrame
    # st.session_state["selected_recommendation"] holds the movie the user clicked.
"""

import pandas as pd
import streamlit as st

try:
    from src.recommender import get_recommendations, load_data, load_model
except ImportError:
    from recommender import get_recommendations, load_data, load_model


@st.cache_resource
def _load_resources():
    return load_data(), load_model()


def _genres_text(genres) -> str:
    if isinstance(genres, str):
        return genres.replace("|", " · ")
    try:
        return " · ".join(str(g) for g in genres)
    except TypeError:
        return str(genres)


def _clamp_similarity(value) -> float:
    return max(0.0, min(1.0, float(value)))


def render_recommendations(movie_id: int, n: int = 5, recs: pd.DataFrame = None):
    """
    Show the n nearest movies for the selected movie.
    Pass `recs` if Member 4 already filtered the list (genre / year filters).
    Returns the recommendation DataFrame (or None).
    """
    if recs is None:
        try:
            df, bundle = _load_resources()
        except FileNotFoundError:
            st.error("Movie data or recommendation model file could not be found.")
            return None
        with st.spinner("Finding similar movies..."):
            recs = get_recommendations(movie_id=movie_id, n=n, df=df, bundle=bundle)

    if recs is None or recs.empty:
        st.warning("No recommendations found for this movie.")
        return None

    st.subheader("Recommended for you")

    # --- Best match (highlighted) -------------------------------------
    best = recs.iloc[0]
    best_sim = _clamp_similarity(best["similarity"])
    with st.container(border=True):
        st.markdown("🏆 **Best match**")
        st.markdown(f"### {best['title']}")
        st.caption(f"{best['year']}  |  {_genres_text(best['genres'])}")
        st.progress(best_sim, text=f"Similarity: {best_sim:.0%}")

    # --- Other recommendations ----------------------------------------
    for rank, (_, row) in enumerate(recs.iloc[1:].iterrows(), start=2):
        row_sim = _clamp_similarity(row["similarity"])
        with st.container(border=True):
            c1, c2 = st.columns([3, 2])
            with c1:
                st.markdown(f"**{rank}. {row['title']}**")
                st.caption(f"{row['year']}  |  {_genres_text(row['genres'])}")
            with c2:
                st.progress(row_sim, text=f"{row_sim:.0%}")

    # --- Interactive detail selection ---------------------------------
    st.divider()
    st.markdown("**Explore a recommendation**")

    options = [int(mid) for mid in recs["movieId"].tolist()]
    labels = dict(zip(options, recs["title"]))

    # default to the best match so the detail area is never empty
    st.session_state.setdefault("selected_recommendation", options[0])
    if st.session_state["selected_recommendation"] not in options:
        st.session_state["selected_recommendation"] = options[0]

    st.selectbox(
        "Choose a movie to see its details",
        options=options,
        format_func=lambda mid: labels[mid],
        key="selected_recommendation",
    )

    chosen = recs[recs["movieId"] == st.session_state["selected_recommendation"]].iloc[0]
    chosen_sim = _clamp_similarity(chosen["similarity"])
    st.info(
        f"**{chosen['title']}** ({chosen['year']})  \n"
        f"Genres: {_genres_text(chosen['genres'])}  \n"
        f"Similarity: {chosen_sim:.0%}"
    )
    return recs


# Standalone test:  streamlit run recommendation_ui.py
if __name__ == "__main__":
    st.set_page_config(page_title="NextScene - Recommendations", layout="centered")
    data, _ = _load_resources()
    duplicated = data["title"].duplicated(keep=False)
    labels = {
        int(row["movieId"]): (
            f"{row['title']} [ID: {int(row['movieId'])}]"
            if duplicated.loc[idx]
            else row["title"]
        )
        for idx, row in data.iterrows()
    }
    mid = st.selectbox(
        "Pick a movie",
        options=list(labels.keys()),
        format_func=lambda m: labels[m],
    )
    render_recommendations(mid)
