"""Streamlit UI component for exploring 10 prominent actors and their top 5 highest-rated films."""

from __future__ import annotations

import html
from typing import Optional

import pandas as pd
import streamlit as st

try:
    from src.actors import get_actor_top_movies, get_prominent_actors
    from src.rating_ui import render_stars_svg
except ImportError:
    from actors import get_actor_top_movies, get_prominent_actors
    from rating_ui import render_stars_svg


def render_prominent_actors_section(
    movies_df: pd.DataFrame,
    ratings_stats: Optional[pd.DataFrame] = None,
    key_prefix: str = "actors",
) -> Optional[str]:
    """Display 10 prominent actors; clicking one shows their top 5 highest-rated films."""
    actors = get_prominent_actors()
    state_key = f"{key_prefix}_selected_actor"

    st.subheader("🎭 Öne Çıkan 10 Oyuncu")
    st.caption(
        "Bir oyuncuya tıklayarak ratings.csv puanlarına göre en yüksek puanlı ilk 5 filmini, "
        "konu özetlerini ve oyuncu kadrolarını görüntüleyin."
    )

    selected_actor = st.session_state.get(state_key)

    # Render the 10 actors in 2 rows of 5 buttons
    for row_start in range(0, len(actors), 5):
        row_actors = actors[row_start : row_start + 5]
        cols = st.columns(len(row_actors))
        for col, actor in zip(cols, row_actors):
            name = actor["name"]
            is_selected = selected_actor == name
            if col.button(
                f"🌟 {name}",
                key=f"{key_prefix}_btn_{name}",
                type="primary" if is_selected else "secondary",
                use_container_width=True,
                help=actor.get("known_for", ""),
            ):
                st.session_state[state_key] = name
                selected_actor = name

    if not selected_actor:
        st.info("En yüksek puanlı ilk 5 filmini görmek için yukarıdaki oyunculardan birini seçin.")
        return None

    top_movies = get_actor_top_movies(
        actor_name=selected_actor,
        movies_df=movies_df,
        ratings_stats=ratings_stats,
        top_n=5,
        use_tmdb=True,
    )

    st.divider()
    st.markdown(f"### 🏆 {selected_actor} — En Yüksek Puanlı İlk 5 Filmi")

    if not top_movies:
        st.warning("Bu oyuncu için puanlanmış film bulunamadı.")
        return selected_actor

    for rank, film in enumerate(top_movies, start=1):
        with st.container(border=True):
            stars_html = render_stars_svg(film["avg_rating"], size=18)
            title_escaped = html.escape(film["display_title"])
            genres_escaped = html.escape(film["genres"])
            overview_escaped = html.escape(film["overview"])
            cast_list = film.get("cast") or []
            cast_text = ", ".join(html.escape(member) for member in cast_list)

            if film.get("poster_url"):
                col_poster, col_info = st.columns([1, 4])
                with col_poster:
                    st.image(film["poster_url"], use_container_width=True)
                target_col = col_info
            else:
                target_col = st.container()

            with target_col:
                st.markdown(f"#### {rank}. {title_escaped}")
                st.markdown(
                    f'<div style="margin-bottom:0.45rem;">{stars_html} '
                    f'<span style="margin-left:8px;vertical-align:middle;">'
                    f'<strong>{film["avg_rating"]:.2f} / 5</strong> '
                    f'({film["rating_count"]} oy — ratings.csv)</span></div>',
                    unsafe_allow_html=True,
                )
                st.caption(f"📅 Yapım Yılı: {film['year']}  |  🎭 Türler: {genres_escaped}")
                st.markdown(f"**📖 Konu Özeti:** {overview_escaped}")
                if cast_text:
                    st.markdown(f"**👥 Oyuncu Kadrosu:** {cast_text}")
                else:
                    st.markdown("**👥 Oyuncu Kadrosu:** Bilgi bulunamadı.")

    return selected_actor
