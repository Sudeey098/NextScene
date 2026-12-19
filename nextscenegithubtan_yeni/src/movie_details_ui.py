import streamlit as st

try:
    from src.tmdb_client import fetch_movie_details
except ImportError:
    from tmdb_client import fetch_movie_details


def show_movie_details(title, year=None):

    st.markdown("### 🎬 Movie Details")

    if not title or not str(title).strip():
        st.warning("Film adı belirtilmedi.")
        return

    try:
        movie = fetch_movie_details(title, year)

        if movie is None:
            st.warning(
                "Bu film için bilgi bulunamadı. "
                "Lütfen başka bir film deneyin."
            )
            return

        poster_col, details_col = st.columns([1, 2])

        with poster_col:
            if movie.get("poster_url"):
                st.image(
                    movie["poster_url"],
                    use_container_width=True
                )
            else:
                st.markdown(
                    """
                    <div style="
                        background-color:#292A3D;
                        height:280px;
                        border-radius:12px;
                        display:flex;
                        align-items:center;
                        justify-content:center;
                        color:#E9B6D0;
                        text-align:center;">
                        🎬<br>Poster not available
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        with details_col:
            st.subheader(movie.get("title", title))

            st.caption(
                f"Release Year: {movie.get('year') or 'Unknown'}"
            )

            st.markdown("**Synopsis**")

            overview = movie.get("overview")

            if overview and overview != "Synopsis not available.":
                st.write(overview)
            else:
                st.info("Synopsis information is not available.")

            st.markdown("**Cast**")

            cast = movie.get("cast", [])

            if cast:
                for actor in cast[:5]:
                    st.write(f"• {actor}")
            else:
                st.info("Cast information is not available.")

    except ValueError as error:
        st.error(str(error))

    except RuntimeError:
        st.error(
            "Film bilgileri alınırken bağlantı hatası oluştu. "
            "Lütfen daha sonra tekrar deneyin."
        )


def show_best_match(movie_title, movie_year=None):

    st.markdown("### 🏆 Best Match")

    show_movie_details(
        movie_title,
        movie_year
    )