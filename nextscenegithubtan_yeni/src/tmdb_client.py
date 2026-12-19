import os
import re
from pathlib import Path
import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv()

TMDB_BASE_URL = "https://api.themoviedb.org/3"
IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"


def get_api_key():
    """TMDB API anahtarını alır."""

    api_key = (os.getenv("TMDB_API_KEY") or "").strip()

    if not api_key:
        try:
            import streamlit as st
            api_key = (st.secrets.get("TMDB_API_KEY") or "").strip()
        except Exception:
            api_key = None

    if not api_key:
        raise ValueError("TMDB API anahtarı bulunamadı.")

    return api_key


def _parse_year(year):
    """Yıl değerini güvenli biçimde tamsayıya çevirir."""
    if year is None or isinstance(year, bool):
        return None
    try:
        year_int = int(year)
        return year_int if 1800 <= year_int <= 2200 else None
    except (TypeError, ValueError):
        return None


def _clean_title(title):
    """Film adındaki sondaki (YYYY) yıl etiketini ayırır."""
    text = str(title).strip()
    match = re.search(r"\((\d{4})\)\s*$", text)
    extracted_year = int(match.group(1)) if match else None
    cleaned = re.sub(r"\s*\(\d{4}\)\s*$", "", text).strip()
    return (cleaned or text), extracted_year


def _normalize_inverted_article(title):
    """'Matrix, The' gibi MovieLens başlıklarını 'The Matrix' biçimine çevirir."""
    match = re.match(r"^(.*),\s*(The|A|An)$", title, flags=re.IGNORECASE)
    if match:
        return f"{match.group(2)} {match.group(1)}".strip()
    return title


def _search_tmdb(api_key, query, year_int=None, timeout=15):
    params = {
        "api_key": api_key,
        "query": query,
        "language": "en-US",
    }
    if year_int is not None:
        params["year"] = year_int

    response = requests.get(
        f"{TMDB_BASE_URL}/search/movie",
        params=params,
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json().get("results", [])


def fetch_movie_details(title, year=None):
    """Film bilgilerini TMDB API üzerinden getirir."""

    if not title or not str(title).strip():
        return None

    api_key = get_api_key()
    search_title, title_year = _clean_title(title)
    year_int = _parse_year(year)
    if year_int is None:
        year_int = title_year

    try:
        results = _search_tmdb(api_key, search_title, year_int=year_int)

        if not results and year_int is not None:
            results = _search_tmdb(api_key, search_title, year_int=None)

        if not results:
            normalized_title = _normalize_inverted_article(search_title)
            if normalized_title != search_title:
                results = _search_tmdb(api_key, normalized_title, year_int=year_int)
                if not results and year_int is not None:
                    results = _search_tmdb(api_key, normalized_title, year_int=None)

        if not results:
            return None

        if year_int is not None:
            matching_movies = [
                item for item in results
                if (item.get("release_date") or "").startswith(str(year_int))
            ]
            movie = matching_movies[0] if matching_movies else results[0]
        else:
            movie = results[0]

        movie_id = movie["id"]

        cast_data = []
        try:
            credits_response = requests.get(
                f"{TMDB_BASE_URL}/movie/{movie_id}/credits",
                params={
                    "api_key": api_key,
                    "language": "en-US"
                },
                timeout=15
            )
            credits_response.raise_for_status()
            cast_data = credits_response.json().get("cast", [])
        except requests.exceptions.HTTPError as err:
            if err.response is not None and err.response.status_code in (401, 403):
                raise
        except requests.exceptions.RequestException:
            cast_data = []

        poster_path = movie.get("poster_path")
        release_date = movie.get("release_date") or ""

        movie_details = {
            "id": movie_id,
            "title": movie.get("title", search_title),
            "year": release_date[:4] if release_date else "Unknown",
            "overview": movie.get("overview") or "Synopsis not available.",
            "poster_url": (
                f"{IMAGE_BASE_URL}{poster_path}"
                if poster_path else None
            ),
            "cast": [
                actor["name"]
                for actor in cast_data[:5]
                if actor.get("name")
            ]
        }

        return movie_details

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"TMDB connection error: {error}"
        ) from error


def search_movies(query):
    """TMDB üzerinden film arama sonuçlarını getirir."""

    api_key = get_api_key()

    if not query or not str(query).strip():
        return []

    try:
        results = _search_tmdb(api_key, str(query).strip(), timeout=10)

        return [
            {
                "id": movie["id"],
                "title": movie.get("title", ""),
                "year": (movie.get("release_date") or "")[:4],
                "poster_url": (
                    f"{IMAGE_BASE_URL}{movie['poster_path']}"
                    if movie.get("poster_path") else None
                ),
                "overview": movie.get("overview") or "Synopsis not available."
            }
            for movie in results
        ]

    except requests.exceptions.RequestException as error:
        raise RuntimeError(f"Film arama hatası: {error}") from error

