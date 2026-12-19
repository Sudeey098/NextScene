import streamlit as st


def _extract_genre_series(movies):
    if "genre_list" in movies.columns:
        return movies["genre_list"]
    return movies["genres"].map(
        lambda g: g.split("|") if isinstance(g, str) else list(g)
    )


def show_filters(movies):
    if movies is None or movies.empty:
        st.warning("Filtrelenecek film bulunamadı.")
        return movies

    genre_series = _extract_genre_series(movies)

    # Film türlerini oluştur
    genres = sorted({
        genre
        for genre_list in genre_series
        for genre in genre_list
    })

    # Tür seçimi
    selected_genre = st.selectbox(
        "Film türü",
        ["Tümü"] + genres,
        key="selected_genre"
    )

    # Yapım yılı seçimi
    min_year = int(movies["year"].min())
    max_year = int(movies["year"].max())

    if min_year < max_year:
        selected_year = st.slider(
            "Yapım Yılı",
            min_value=min_year,
            max_value=max_year,
            value=(min_year, max_year),
            key="selected_year"
        )
    else:
        selected_year = (min_year, max_year)
        st.info(f"Yapım Yılı: {min_year}")

    # Filmleri filtrele
    filtered_movies = movies.copy()

    if selected_genre != "Tümü":
        mask = genre_series.apply(
            lambda genre_list: selected_genre in genre_list
        )
        filtered_movies = filtered_movies[mask]

    filtered_movies = filtered_movies[
        (filtered_movies["year"] >= selected_year[0]) &
        (filtered_movies["year"] <= selected_year[1])
    ]

    st.caption(
        f"Seçilen tür: {selected_genre} | "
        f"Yıl aralığı: {selected_year[0]} - {selected_year[1]}"
    )

    if filtered_movies.empty:
        st.warning("Bu kriterlere uygun film bulunamadı.")

    return filtered_movies
