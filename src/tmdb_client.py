

import os
import requests
from dotenv import load_dotenv

load_dotenv()

TMDB_BASE_URL = "https://api.themoviedb.org/3"
IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"


def get_api_key():
    """TMDB API anahtarını alır."""

    api_key = os.getenv("TMDB_API_KEY")

    if not api_key:
        try:
            import streamlit as st
            api_key = st.secrets.get("TMDB_API_KEY")
        except Exception:
            api_key = None

    if not api_key:
        raise ValueError("TMDB API anahtarı bulunamadı.")

    return api_key


def fetch_movie_details(title, year=None):
    """Film bilgilerini TMDB API üzerinden getirir."""

    api_key = get_api_key()

    params = {
        "api_key": api_key,
        "query": title,
        "language": "en-US"
    }

    if year:
        params["year"] = int(year)

    try:
        response = requests.get(
            f"{TMDB_BASE_URL}/search/movie",
            params=params,
            timeout=15
        )

        response.raise_for_status()
        results = response.json().get("results", [])

        if not results and year:
            params.pop("year", None)

            response = requests.get(
                f"{TMDB_BASE_URL}/search/movie",
                params=params,
                timeout=15
            )

            response.raise_for_status()
            results = response.json().get("results", [])

        
        if not results:
            return None

        if year:
            matching_movies = [
                item for item in results
                if item.get("release_date", "").startswith(str(year))
            ]

            movie = matching_movies[0] if matching_movies else results[0]
        else:
            movie = results[0]

        movie_id = movie["id"]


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

        poster_path = movie.get("poster_path")
        release_date = movie.get("release_date", "")

        movie_details = {
            "id": movie_id,
            "title": movie.get("title", title),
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

    params = {
        "api_key": api_key,
        "query": query,
        "language": "en-US"
    }

    try:
        response = requests.get(
            f"{TMDB_BASE_URL}/search/movie",
            params=params,
            timeout=10
        )

        response.raise_for_status()

        results = response.json().get("results", [])

        return [
            {
                "id": movie["id"],
                "title": movie.get("title", ""),
                "year": movie.get("release_date", "")[:4],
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
