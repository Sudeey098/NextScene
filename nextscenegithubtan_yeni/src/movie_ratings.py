"""Dataset ratings aggregation (ratings.csv) and prefix-based movie suggestions."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import pandas as pd

try:
    from src.dataset_config import RATINGS_CSV
except ImportError:
    from dataset_config import RATINGS_CSV

_BAYESIAN_MIN_VOTES = 10.0


def normalize_display_title(title: str) -> str:
    """Convert inverted MovieLens titles like 'Matrix, The (1999)' to 'The Matrix (1999)'."""
    text = str(title or "").strip()
    year_match = re.search(r"\s*(\(\d{4}\))\s*$", text)
    year_suffix = f" {year_match.group(1)}" if year_match else ""
    base = re.sub(r"\s*\(\d{4}\)\s*$", "", text).strip()
    inverted = re.match(r"^(.*),\s*(The|A|An)$", base, flags=re.IGNORECASE)
    if inverted:
        base = f"{inverted.group(2)} {inverted.group(1)}".strip()
    return f"{base}{year_suffix}"


def load_dataset_ratings_stats(
    ratings_path: Optional[Path | str] = None,
) -> pd.DataFrame:
    """Aggregate ratings.csv into per-movie avg_rating, rating_count, and weighted_rating."""
    path = Path(RATINGS_CSV if ratings_path is None else ratings_path)
    empty = pd.DataFrame(
        columns=["movieId", "avg_rating", "rating_count", "weighted_rating"]
    )
    if not path.exists():
        return empty

    ratings_df = pd.read_csv(path, usecols=["movieId", "rating"])
    if ratings_df.empty:
        return empty

    global_mean = float(ratings_df["rating"].mean())
    grouped = (
        ratings_df.groupby("movieId", as_index=False)["rating"]
        .agg(avg_rating="mean", rating_count="count")
    )
    grouped["movieId"] = grouped["movieId"].astype(int)
    grouped["rating_count"] = grouped["rating_count"].astype(int)
    grouped["weighted_rating"] = (
        grouped["rating_count"] * grouped["avg_rating"]
        + _BAYESIAN_MIN_VOTES * global_mean
    ) / (grouped["rating_count"] + _BAYESIAN_MIN_VOTES)
    grouped["avg_rating"] = grouped["avg_rating"].round(4)
    grouped["weighted_rating"] = grouped["weighted_rating"].round(4)
    return grouped


def suggest_movies_by_prefix(
    df: pd.DataFrame,
    query: str,
    ratings_stats: Optional[pd.DataFrame] = None,
    limit: int = 10,
) -> pd.DataFrame:
    """Return movie suggestions matching the initial letters of `query`.

    Matches are ranked in three tiers:
      0 - Title (or normalized 'The/A/An ...' title) starts with `query`
      1 - Any word in the title starts with `query`
      2 - `query` appears anywhere in the title
    Within each tier, movies are ordered by popularity (rating_count) then alphabetically.
    """
    if df is None or df.empty or limit <= 0:
        return pd.DataFrame(columns=["movieId", "title", "year", "genres"])

    cleaned_query = str(query or "").strip().lower()
    if not cleaned_query:
        return pd.DataFrame(columns=["movieId", "title", "year", "genres"])

    titles_raw = df["title"].astype(str)
    titles_lower = titles_raw.str.lower()
    normalized_lower = titles_raw.map(lambda t: normalize_display_title(t).lower())

    starts_mask = titles_lower.str.startswith(cleaned_query) | normalized_lower.str.startswith(
        cleaned_query
    )
    word_pattern = r"(?:^|[\s:\-\(\)\/])" + re.escape(cleaned_query)
    word_mask = (
        titles_lower.str.contains(word_pattern, regex=True)
        | normalized_lower.str.contains(word_pattern, regex=True)
    ) & ~starts_mask
    contains_mask = (
        titles_lower.str.contains(cleaned_query, regex=False)
        | normalized_lower.str.contains(cleaned_query, regex=False)
    ) & ~(starts_mask | word_mask)

    any_match = starts_mask | word_mask | contains_mask
    if not any_match.any():
        return pd.DataFrame(columns=["movieId", "title", "year", "genres"])

    matched = df.loc[any_match, ["movieId", "title", "year", "genres"]].copy()
    matched["_tier"] = 2
    matched.loc[word_mask[any_match].values, "_tier"] = 1
    matched.loc[starts_mask[any_match].values, "_tier"] = 0

    if ratings_stats is not None and not ratings_stats.empty:
        counts = ratings_stats.set_index("movieId")["rating_count"].to_dict()
        matched["_popularity"] = matched["movieId"].map(lambda mid: counts.get(int(mid), 0))
    else:
        matched["_popularity"] = 0

    matched["_title_sort"] = matched["title"].astype(str).str.lower()
    matched = (
        matched.sort_values(
            by=["_tier", "_popularity", "_title_sort"],
            ascending=[True, False, True],
        )
        .head(limit)
        .drop(columns=["_tier", "_popularity", "_title_sort"])
        .reset_index(drop=True)
    )
    return matched
