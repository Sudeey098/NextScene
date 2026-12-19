"""
recommender.py  -  Member 2 (Cemre Ilke Aldemir)
KNN-based genre similarity for NextScene.

Input : data/movies_processed.pkl  (produced by Member 1's process_data())
        Expected columns: movieId, title, year, genres (list) + one 0/1 column per genre
Output: models/knn_model.pkl

Usage (Colab or terminal):
    python recommender.py            # compares metrics, tunes k, trains and saves model
"""

import os
import joblib
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

def _project_root() -> str:
    """Folder that contains data/ or models/ (works flat or inside src/)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (here, os.path.dirname(here)):
        if os.path.exists(os.path.join(cand, "data", "movies_processed.pkl")):
            return cand
    for cand in (here, os.path.dirname(here)):
        if os.path.isdir(os.path.join(cand, "data")) or os.path.isdir(os.path.join(cand, "models")):
            return cand
    return os.path.dirname(here) if os.path.basename(here) == "src" else here


ROOT = _project_root()
DATA_PATH = os.path.join(ROOT, "data", "movies_processed.pkl")
MODEL_PATH = os.path.join(ROOT, "models", "knn_model.pkl")

N_RECOMMENDATIONS = 5
NON_FEATURE_COLS = {
    "movieId",
    "title",
    "name",
    "year",
    "genres",
    "genre_list",
    "clean_title",
    "title_year",
}


# ----------------------------------------------------------------------
# Data helpers
# ----------------------------------------------------------------------
def load_data(path: str = DATA_PATH) -> pd.DataFrame:
    """Load the processed movie DataFrame prepared by Member 1."""
    df = pd.read_pickle(path).reset_index(drop=True)

    # Make sure df["genres"] is a list of genre names for every movie.
    if "genre_list" in df.columns:
        df["genres"] = df["genre_list"]
    elif df["genres"].map(lambda g: isinstance(g, str)).any():
        df["genres"] = df["genres"].map(
            lambda g: g.split("|") if isinstance(g, str) else list(g)
        )
    return df


def get_feature_columns(df: pd.DataFrame) -> list:
    """Genre one-hot columns = columns that contain only 0/1 values (not metadata)."""
    cols = []
    for c in df.columns:
        if c in NON_FEATURE_COLS:
            continue
        if not (pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_bool_dtype(df[c])):
            continue  # skips text columns such as titles
        non_null = df[c].dropna()
        if not non_null.empty and set(non_null.unique()) <= {0, 1, True, False}:
            cols.append(c)
    return cols


def get_feature_matrix(df: pd.DataFrame) -> np.ndarray:
    return df[get_feature_columns(df)].to_numpy(dtype=float)


# ----------------------------------------------------------------------
# Metric comparison and parameter tuning
# ----------------------------------------------------------------------
def _to_genre_set(val) -> set:
    if isinstance(val, str):
        return {g for g in val.split("|") if g}
    return set(val)


def _genre_overlap(a, b) -> float:
    """Jaccard overlap between two genre lists (used as a quality score)."""
    a, b = _to_genre_set(a), _to_genre_set(b)
    return len(a & b) / len(a | b) if (a | b) else 0.0


def evaluate_model(df, X, metric: str, k: int, sample_size: int = 300, seed: int = 42) -> float:
    """
    Average genre-overlap (Jaccard) between a movie and its k neighbours,
    measured on a random sample. Higher = more genre-consistent.
    """
    if len(df) <= 1 or k <= 0:
        return 0.0
    model = NearestNeighbors(n_neighbors=min(k + 1, len(X)), metric=metric, algorithm="brute").fit(X)
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(df), size=min(sample_size, len(df)), replace=False)
    _, neighbours = model.kneighbors(X[idx])

    scores = []
    for query_i, row in zip(idx, neighbours):
        row = [n for n in row if n != query_i][:k]
        if not row:
            continue
        q_genres = df.iloc[query_i]["genres"]
        scores.append(np.mean([_genre_overlap(q_genres, df.iloc[n]["genres"]) for n in row]))
    return float(np.mean(scores)) if scores else 0.0


def compare_metrics(df, X, k: int = N_RECOMMENDATIONS) -> dict:
    """Compare cosine vs euclidean distance."""
    results = {m: evaluate_model(df, X, m, k) for m in ("cosine", "euclidean")}
    print("Metric comparison (avg genre overlap, higher is better):")
    for m, s in results.items():
        print(f"  {m:<10}: {s:.4f}")
    return results


def tune_k(df, X, metric: str, k_values=(3, 5, 7, 10, 15, 20)) -> dict:
    """Try several neighbour counts."""
    results = {k: evaluate_model(df, X, metric, k) for k in k_values}
    print(f"\nNeighbour count tuning ({metric}):")
    for k, s in results.items():
        print(f"  k={k:<3}: {s:.4f}")
    return results


# ----------------------------------------------------------------------
# Training and saving
# ----------------------------------------------------------------------
def train_model(X: np.ndarray, metric: str = "cosine", n_neighbors: int = 50) -> NearestNeighbors:
    """
    Fit NearestNeighbors. n_neighbors is larger than 5 on purpose so the UI
    filters (genre / year) can still return 5 movies after filtering.
    """
    model = NearestNeighbors(
        n_neighbors=min(n_neighbors, len(X)),
        metric=metric,
        algorithm="brute",  # required for cosine in scikit-learn
    )
    model.fit(X)
    return model


def save_model(model, df, metric, path: str = MODEL_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(
        {
            "model": model,
            "metric": metric,
            "feature_columns": get_feature_columns(df),
        },
        path,
    )
    print(f"Model saved to {path}")


def load_model(path: str = MODEL_PATH) -> dict:
    return joblib.load(path)


# ----------------------------------------------------------------------
# Recommendation function
# ----------------------------------------------------------------------
def _distance_to_similarity(dist: np.ndarray, metric: str) -> np.ndarray:
    if metric == "cosine":
        return np.clip(1.0 - dist, 0.0, 1.0)    # cosine distance -> cosine similarity
    return np.clip(1.0 / (1.0 + dist), 0.0, 1.0)  # euclidean distance -> (0, 1]


def find_movie_index(df: pd.DataFrame, movie_title: str = None, movie_id: int = None):
    """Find the 0-based positional row of a movie by movieId (preferred) or title."""
    if movie_id is not None:
        mask = df["movieId"] == movie_id
    elif movie_title is not None and str(movie_title).strip():
        query = str(movie_title).strip().lower()
        titles = df["title"].astype(str).str.lower()
        mask = titles == query
        if not mask.any():
            mask = titles.str.contains(query, regex=False)
    else:
        return None

    hits = np.flatnonzero(mask.to_numpy())
    return int(hits[0]) if len(hits) else None


def get_recommendations(
    movie_title: str = None,
    n: int = N_RECOMMENDATIONS,
    movie_id: int = None,
    df: pd.DataFrame = None,
    bundle: dict = None,
) -> pd.DataFrame:
    """
    Return the n nearest movies to the selected one.

    Columns: movieId, title, year, genres, similarity (0-1, sorted descending)
    Returns an empty DataFrame if the movie is not found.
    """
    empty_cols = ["movieId", "title", "year", "genres", "similarity"]
    if n <= 0:
        return pd.DataFrame(columns=empty_cols)

    df = load_data() if df is None else df
    bundle = load_model() if bundle is None else bundle
    model, metric = bundle["model"], bundle["metric"]

    if hasattr(model, "n_samples_fit_") and len(df) != model.n_samples_fit_:
        raise ValueError(
            f"df row count ({len(df)}) does not match trained model ({model.n_samples_fit_})."
        )

    idx = find_movie_index(df, movie_title, movie_id)
    if idx is None:
        return pd.DataFrame(columns=empty_cols)

    cols = bundle.get("feature_columns") or get_feature_columns(df)
    X = df[cols].to_numpy(dtype=float)
    n_fetch = min(max(n + 1, getattr(model, "n_neighbors", n + 1)), len(X))
    dist, neigh = model.kneighbors(X[idx].reshape(1, -1), n_neighbors=n_fetch)
    dist, neigh = dist[0], neigh[0]

    # Remove the query movie itself, then keep the top n
    keep = neigh != idx
    dist, neigh = dist[keep][:n], neigh[keep][:n]

    result = df.iloc[neigh][["movieId", "title", "year", "genres"]].copy()
    result["similarity"] = np.round(_distance_to_similarity(dist, metric), 4)
    return result.sort_values("similarity", ascending=False).reset_index(drop=True)


# ----------------------------------------------------------------------
# Script entry point: run once in Colab to produce knn_model.pkl
# ----------------------------------------------------------------------
if __name__ == "__main__":
    movies = load_data()
    features = get_feature_matrix(movies)

    metric_scores = compare_metrics(movies, features)
    best_metric = max(metric_scores, key=metric_scores.get)
    print(f"\nSelected metric: {best_metric}")

    tune_k(movies, features, best_metric)

    knn = train_model(features, metric=best_metric)
    save_model(knn, movies, best_metric)

    print("\nExample: Interstellar")
    print(get_recommendations("Interstellar", df=movies, bundle=load_model()))
