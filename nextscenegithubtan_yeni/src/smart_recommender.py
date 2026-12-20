import pandas as pd

def smart_rank(recommendations, selected_genre, min_year, max_year):

    results = recommendations.copy()

    #Tercihlere Uygunluk
    results["genre_match"] = results["genres"].apply(
        lambda genres: selected_genre in genres
        if selected_genre != "T├╝m├╝"
        else True

    )

    results["year_match"] = (
        (results["year"] >= min_year) &
        (results["year"] <= max_year)

    )

    #Final Skor
    results["final_score"] = (
        results["similarity"] * 0.60
        + results["genre_match"].astype(int) * 0.25
        + results["year_match"].astype(int) * 0.15
    )

    results = results.sort_values(
        "final_score",
        ascending = False
    )

    return results.reset_index(drop = True)
