"""Friends management (requests, accept/reject) and dual-user best-matched movie finder."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

try:
    from src import auth_and_ratings
    from src.actors import get_local_movie_metadata
    from src.movie_ratings import load_dataset_ratings_stats, normalize_display_title
    from src.recommender import get_feature_columns
except ImportError:
    import auth_and_ratings
    from actors import get_local_movie_metadata
    from movie_ratings import load_dataset_ratings_stats, normalize_display_title
    from recommender import get_feature_columns


def init_friends_db(db_path: Optional[Path | str] = None) -> None:
    """Create the friend_requests table if it does not exist."""
    auth_and_ratings.init_db(db_path)
    with auth_and_ratings._connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS friend_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                receiver_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                status TEXT NOT NULL CHECK (status IN ('pending', 'accepted', 'rejected')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (sender_id, receiver_id),
                CHECK (sender_id != receiver_id)
            )
            """
        )
        conn.commit()


def get_user_by_username(
    username: str,
    db_path: Optional[Path | str] = None,
) -> Optional[dict]:
    """Look up a registered user by username (case-insensitive)."""
    clean_name = (username or "").strip()
    if not clean_name:
        return None
    init_friends_db(db_path)
    with auth_and_ratings._connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, username FROM users WHERE username = ?",
            (clean_name,),
        ).fetchone()
    if row is None:
        return None
    return {"id": int(row[0]), "username": row[1]}


def send_friend_request(
    sender_id: int,
    target_username: str,
    db_path: Optional[Path | str] = None,
) -> tuple[bool, str]:
    """Send a friend request by target username. Auto-accepts if a reverse pending request exists."""
    clean_target = (target_username or "").strip()
    if not clean_target:
        return False, "Lütfen bir kullanıcı adı giriniz."

    init_friends_db(db_path)
    sender = auth_and_ratings.get_user_by_id(sender_id, db_path=db_path)
    if sender is None:
        return False, "Geçerli bir kullanıcı hesabı bulunamadı."

    target = get_user_by_username(clean_target, db_path=db_path)
    if target is None:
        return False, f"'{clean_target}' kullanıcı adına sahip bir hesap bulunamadı."

    if target["id"] == sender["id"]:
        return False, "Kendinize arkadaşlık isteği gönderemezsiniz."

    with auth_and_ratings._connect(db_path) as conn:
        existing = conn.execute(
            """
            SELECT id, sender_id, receiver_id, status
            FROM friend_requests
            WHERE (sender_id = ? AND receiver_id = ?)
               OR (sender_id = ? AND receiver_id = ?)
            """,
            (sender["id"], target["id"], target["id"], sender["id"]),
        ).fetchall()

        for req_id, req_sender, req_receiver, status in existing:
            if status == "accepted":
                return False, f"'{target['username']}' zaten arkadaşınız."
            if status == "pending":
                if int(req_sender) == sender["id"]:
                    return (
                        False,
                        f"'{target['username']}' kullanıcısına zaten bekleyen bir isteğiniz var.",
                    )
                # Reverse pending request exists: accept it automatically
                conn.execute(
                    """
                    UPDATE friend_requests
                    SET status = 'accepted', updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (int(req_id),),
                )
                conn.commit()
                return (
                    True,
                    f"'{target['username']}' size zaten istek göndermişti — artık arkadaşsınız!",
                )

        # Clean up any previously rejected records between this pair
        if existing:
            conn.execute(
                """
                DELETE FROM friend_requests
                WHERE (sender_id = ? AND receiver_id = ?)
                   OR (sender_id = ? AND receiver_id = ?)
                """,
                (sender["id"], target["id"], target["id"], sender["id"]),
            )

        conn.execute(
            """
            INSERT INTO friend_requests (sender_id, receiver_id, status)
            VALUES (?, ?, 'pending')
            """,
            (sender["id"], target["id"]),
        )
        conn.commit()

    return True, f"'{target['username']}' kullanıcısına arkadaşlık isteği gönderildi."


def get_incoming_friend_requests(
    user_id: int,
    db_path: Optional[Path | str] = None,
) -> list[dict]:
    """Return pending friend requests received by `user_id`."""
    init_friends_db(db_path)
    with auth_and_ratings._connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT fr.id, fr.sender_id, u.username, fr.created_at
            FROM friend_requests fr
            JOIN users u ON u.id = fr.sender_id
            WHERE fr.receiver_id = ? AND fr.status = 'pending'
            ORDER BY fr.created_at DESC
            """,
            (int(user_id),),
        ).fetchall()
    return [
        {
            "request_id": int(r[0]),
            "sender_id": int(r[1]),
            "sender_username": r[2],
            "created_at": r[3],
        }
        for r in rows
    ]


def get_outgoing_friend_requests(
    user_id: int,
    db_path: Optional[Path | str] = None,
) -> list[dict]:
    """Return pending friend requests sent by `user_id`."""
    init_friends_db(db_path)
    with auth_and_ratings._connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT fr.id, fr.receiver_id, u.username, fr.created_at
            FROM friend_requests fr
            JOIN users u ON u.id = fr.receiver_id
            WHERE fr.sender_id = ? AND fr.status = 'pending'
            ORDER BY fr.created_at DESC
            """,
            (int(user_id),),
        ).fetchall()
    return [
        {
            "request_id": int(r[0]),
            "receiver_id": int(r[1]),
            "receiver_username": r[2],
            "created_at": r[3],
        }
        for r in rows
    ]


def respond_to_friend_request(
    request_id: int,
    receiver_id: int,
    accept: bool,
    db_path: Optional[Path | str] = None,
) -> tuple[bool, str]:
    """Accept or reject a pending incoming friend request."""
    init_friends_db(db_path)
    with auth_and_ratings._connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT fr.id, fr.sender_id, u.username, fr.status
            FROM friend_requests fr
            JOIN users u ON u.id = fr.sender_id
            WHERE fr.id = ? AND fr.receiver_id = ?
            """,
            (int(request_id), int(receiver_id)),
        ).fetchone()

        if row is None:
            return False, "Arkadaşlık isteği bulunamadı."

        if row[3] != "pending":
            return False, "Bu arkadaşlık isteği zaten yanıtlanmış."

        new_status = "accepted" if accept else "rejected"
        conn.execute(
            """
            UPDATE friend_requests
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, int(request_id)),
        )
        conn.commit()

    sender_name = row[2]
    if accept:
        return True, f"'{sender_name}' ile artık arkadaşsınız! Ortak film öneriniz hazır."
    return True, f"'{sender_name}' kullanıcısının arkadaşlık isteği reddedildi."


def get_friends(
    user_id: int,
    db_path: Optional[Path | str] = None,
) -> list[dict]:
    """Return all accepted friends for `user_id`."""
    init_friends_db(db_path)
    uid = int(user_id)
    with auth_and_ratings._connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                CASE WHEN fr.sender_id = ? THEN fr.receiver_id ELSE fr.sender_id END AS friend_id,
                u.username,
                fr.updated_at
            FROM friend_requests fr
            JOIN users u ON u.id = CASE
                WHEN fr.sender_id = ? THEN fr.receiver_id
                ELSE fr.sender_id
            END
            WHERE (fr.sender_id = ? OR fr.receiver_id = ?)
              AND fr.status = 'accepted'
            ORDER BY u.username COLLATE NOCASE ASC
            """,
            (uid, uid, uid, uid),
        ).fetchall()
    return [
        {"id": int(r[0]), "username": r[1], "since": r[2]}
        for r in rows
    ]


def are_friends(
    user_id_a: int,
    user_id_b: int,
    db_path: Optional[Path | str] = None,
) -> bool:
    """Return True if two users have an accepted friendship."""
    init_friends_db(db_path)
    a, b = int(user_id_a), int(user_id_b)
    with auth_and_ratings._connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT 1
            FROM friend_requests
            WHERE status = 'accepted'
              AND ((sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?))
            """,
            (a, b, b, a),
        ).fetchone()
    return row is not None


def remove_friend(
    user_id: int,
    friend_id: int,
    db_path: Optional[Path | str] = None,
) -> bool:
    """Remove an accepted friendship or pending request between two users."""
    init_friends_db(db_path)
    a, b = int(user_id), int(friend_id)
    with auth_and_ratings._connect(db_path) as conn:
        cur = conn.execute(
            """
            DELETE FROM friend_requests
            WHERE (sender_id = ? AND receiver_id = ?)
               OR (sender_id = ? AND receiver_id = ?)
            """,
            (a, b, b, a),
        )
        conn.commit()
    return cur.rowcount > 0


def get_user_watched_movies(
    user_id: int,
    db_path: Optional[Path | str] = None,
) -> list[dict]:
    """Return movies marked as watched (watched=1) by `user_id`."""
    interactions = auth_and_ratings.get_user_interactions(user_id, db_path=db_path)
    return [item for item in interactions if item["watched"]]


def _format_genres(genres) -> str:
    if isinstance(genres, (list, tuple)):
        return ", ".join(str(g) for g in genres)
    return str(genres).replace("|", ", ")


def _l2_normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    safe_norms = np.where(norms > 0, norms, 1.0)
    return matrix / safe_norms


def _build_taste_vector(
    watched_items: list[dict],
    movie_id_to_pos: dict[int, int],
    unit_features: np.ndarray,
) -> Optional[np.ndarray]:
    """Build an L2-normalized genre preference vector from a user's watched movies."""
    if not watched_items:
        return None

    acc = np.zeros(unit_features.shape[1], dtype=float)
    total_weight = 0.0
    for item in watched_items:
        pos = movie_id_to_pos.get(int(item["movie_id"]))
        if pos is None:
            continue
        rating = item.get("rating")
        weight = (float(rating) / 5.0) if rating is not None else 0.7
        acc += weight * unit_features[pos]
        total_weight += weight

    if total_weight <= 0.0:
        return None

    norm = float(np.linalg.norm(acc))
    if norm <= 0.0:
        return None
    return acc / norm


def find_best_matched_movie_for_friends(
    user_id_a: int,
    user_id_b: int,
    movies_df: pd.DataFrame,
    ratings_stats: Optional[pd.DataFrame] = None,
    db_path: Optional[Path | str] = None,
    top_n: int = 3,
    require_friendship: bool = True,
) -> dict:
    """Identify the best-matched movie for two accepted friends based on their watched films.

    Uses both users' watched films (weighted by ratings when given) in the genre vector space,
    balances compatibility for both users (combined cosine similarity + harmonic balance),
    excludes movies either friend has already watched (when alternatives exist), and breaks ties
    using MovieLens ratings from ratings.csv.
    """
    base_result = {
        "status": "no_watched_movies",
        "message": "",
        "best_movie": None,
        "alternatives": [],
        "user_a_watched_count": 0,
        "user_b_watched_count": 0,
        "common_watched_ids": [],
        "shared_top_genres": [],
    }

    if require_friendship and not are_friends(user_id_a, user_id_b, db_path=db_path):
        base_result["status"] = "not_friends"
        base_result["message"] = "Ortak film önerisi için arkadaşlık isteğinin kabul edilmesi gerekir."
        return base_result

    if movies_df is None or movies_df.empty:
        base_result["message"] = "Film veri seti yüklenemedi."
        return base_result

    watched_a = get_user_watched_movies(user_id_a, db_path=db_path)
    watched_b = get_user_watched_movies(user_id_b, db_path=db_path)

    df_reset = movies_df.reset_index(drop=True)
    movie_id_to_pos = {int(mid): idx for idx, mid in enumerate(df_reset["movieId"].tolist())}

    valid_a = [item for item in watched_a if int(item["movie_id"]) in movie_id_to_pos]
    valid_b = [item for item in watched_b if int(item["movie_id"]) in movie_id_to_pos]

    ids_a = {int(item["movie_id"]) for item in valid_a}
    ids_b = {int(item["movie_id"]) for item in valid_b}
    common_ids = sorted(ids_a & ids_b)

    base_result["user_a_watched_count"] = len(valid_a)
    base_result["user_b_watched_count"] = len(valid_b)
    base_result["common_watched_ids"] = common_ids

    if not valid_a and not valid_b:
        base_result["status"] = "no_watched_movies"
        base_result["message"] = (
            "Henüz ikiniz de izlediğiniz film işaretlememişsiniz. "
            "Ortak en iyi eşleşen filmi bulmak için ikiniz de en az bir filmi 'İzledim' olarak işaretleyin."
        )
        return base_result

    feature_cols = get_feature_columns(df_reset)
    if not feature_cols:
        base_result["message"] = "Film tür özellikleri bulunamadı."
        return base_result

    raw_features = df_reset[feature_cols].to_numpy(dtype=float)
    unit_features = _l2_normalize_rows(raw_features)

    profile_a = _build_taste_vector(valid_a, movie_id_to_pos, unit_features)
    profile_b = _build_taste_vector(valid_b, movie_id_to_pos, unit_features)

    both_have_history = profile_a is not None and profile_b is not None

    if both_have_history:
        combined = profile_a + profile_b
        comb_norm = float(np.linalg.norm(combined))
        pair_profile = combined / comb_norm if comb_norm > 0 else profile_a
        sim_a = np.clip(unit_features @ profile_a, 0.0, 1.0)
        sim_b = np.clip(unit_features @ profile_b, 0.0, 1.0)
        sim_pair = np.clip(unit_features @ pair_profile, 0.0, 1.0)
        denom = sim_a + sim_b
        harmonic = np.where(denom > 0, 2.0 * sim_a * sim_b / np.where(denom > 0, denom, 1.0), 0.0)
        match_scores = 0.6 * sim_pair + 0.4 * harmonic
        status = "ok"
        message = "İkinizin izlediği filmlere göre en iyi eşleşen film bulundu!"
    else:
        active_profile = profile_a if profile_a is not None else profile_b
        pair_profile = active_profile
        active_sim = np.clip(unit_features @ active_profile, 0.0, 1.0)
        sim_a = active_sim if profile_a is not None else np.zeros(len(df_reset), dtype=float)
        sim_b = active_sim if profile_b is not None else np.zeros(len(df_reset), dtype=float)
        match_scores = active_sim
        status = "missing_one_user_history"
        message = (
            "Şu an yalnızca birinizin izlediği film kaydı bulunuyor; mevcut geçmişe göre ön öneri "
            "gösteriliyor. İkiniz de film işaretlediğinizde öneri her ikinizin zevkine göre güncellenir."
        )

    # Top shared genres from the combined taste vector
    genre_names = [col.replace("genre_", "", 1) for col in feature_cols]
    top_genre_indices = np.argsort(pair_profile)[::-1]
    shared_top_genres = [
        genre_names[i] for i in top_genre_indices if pair_profile[i] > 0.05
    ][:3]

    # Prefer movies neither user has watched yet
    union_watched = ids_a | ids_b
    candidate_mask = ~df_reset["movieId"].isin(union_watched)
    if not candidate_mask.any():
        candidate_mask = ~df_reset["movieId"].isin(ids_a & ids_b)
    if not candidate_mask.any():
        candidate_mask = pd.Series(True, index=df_reset.index)

    if ratings_stats is None:
        ratings_stats = load_dataset_ratings_stats()

    stats_lookup = {}
    if ratings_stats is not None and not ratings_stats.empty:
        for _, r in ratings_stats.iterrows():
            stats_lookup[int(r["movieId"])] = (
                float(r["avg_rating"]),
                int(r["rating_count"]),
                float(r["weighted_rating"]),
            )

    candidates = df_reset.loc[candidate_mask, ["movieId", "title", "year", "genres"]].copy()
    cand_indices = candidates.index.to_numpy()
    candidates["match_score"] = np.round(match_scores[cand_indices], 4)
    candidates["user_a_match"] = np.round(sim_a[cand_indices], 4)
    candidates["user_b_match"] = np.round(sim_b[cand_indices], 4)
    candidates["avg_rating"] = candidates["movieId"].map(
        lambda mid: stats_lookup[int(mid)][0] if int(mid) in stats_lookup else np.nan
    )
    candidates["rating_count"] = candidates["movieId"].map(
        lambda mid: stats_lookup[int(mid)][1] if int(mid) in stats_lookup else 0
    )
    candidates["_weighted"] = candidates["movieId"].map(
        lambda mid: stats_lookup[int(mid)][2] if int(mid) in stats_lookup else 0.0
    )
    candidates["_title_sort"] = candidates["title"].astype(str).str.lower()

    ranked = candidates.sort_values(
        by=["match_score", "_weighted", "rating_count", "_title_sort"],
        ascending=[False, False, False, True],
    ).head(max(1, int(top_n)))

    def _row_to_dict(row) -> dict:
        mid = int(row["movieId"])
        local_meta = get_local_movie_metadata(mid) or {}
        avg_val = round(float(row["avg_rating"]), 2) if pd.notna(row["avg_rating"]) else None
        return {
            "movieId": mid,
            "title": str(row["title"]),
            "display_title": normalize_display_title(str(row["title"])),
            "year": int(row["year"]) if pd.notna(row["year"]) else None,
            "genres": _format_genres(row["genres"]),
            "match_score": float(row["match_score"]),
            "user_a_match": float(row["user_a_match"]),
            "user_b_match": float(row["user_b_match"]),
            "avg_rating": avg_val,
            "rating_count": int(row["rating_count"]),
            "overview": local_meta.get("overview"),
            "cast": list(local_meta.get("cast") or []),
        }

    records = [_row_to_dict(row) for _, row in ranked.iterrows()]
    return {
        "status": status,
        "message": message,
        "best_movie": records[0] if records else None,
        "alternatives": records[1:],
        "user_a_watched_count": len(valid_a),
        "user_b_watched_count": len(valid_b),
        "common_watched_ids": common_ids,
        "shared_top_genres": shared_top_genres,
    }
