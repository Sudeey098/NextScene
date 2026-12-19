"""Authentication, watch-status, and 1-5 star movie rating persistence."""

import hashlib
import hmac
import secrets
import sqlite3
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "nextscene.db"

_HASH_ITERATIONS = 100_000


def _resolve_db_path(db_path: Optional[Path | str]) -> Path:
    return Path(DB_PATH if db_path is None else db_path)


def _connect(db_path: Optional[Path | str] = None) -> sqlite3.Connection:
    path = _resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Optional[Path | str] = None) -> None:
    """Create the users and movie_interactions tables if they do not exist."""
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS movie_interactions (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                movie_id INTEGER NOT NULL,
                watched INTEGER NOT NULL CHECK (watched IN (0, 1)),
                rating INTEGER CHECK (rating IS NULL OR (rating BETWEEN 1 AND 5)),
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, movie_id)
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _HASH_ITERATIONS,
    )
    return f"{salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, _ = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = _hash_password(password, salt_hex=salt_hex)
    return hmac.compare_digest(candidate, stored_hash)


def user_exists(username: str, db_path: Optional[Path | str] = None) -> bool:
    """Check whether a username is already registered."""
    clean_name = (username or "").strip()
    if not clean_name:
        return False
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM users WHERE username = ?",
            (clean_name,),
        ).fetchone()
    return row is not None


def get_user_by_id(user_id: int, db_path: Optional[Path | str] = None) -> Optional[dict]:
    """Return user record if user_id exists, otherwise None."""
    if user_id is None:
        return None
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, username FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if row is None:
        return None
    return {"id": int(row[0]), "username": row[1]}


def register_user(
    username: str,
    password: str,
    db_path: Optional[Path | str] = None,
) -> tuple[Optional[dict], str]:
    """Register a new account and return (user_dict, status_message)."""
    clean_name = (username or "").strip()
    if len(clean_name) < 3:
        return None, "Kullanıcı adı en az 3 karakter olmalıdır."
    if not password or len(password) < 4:
        return None, "Şifre en az 4 karakter olmalıdır."

    init_db(db_path)
    password_hash = _hash_password(password)

    try:
        with _connect(db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (clean_name, password_hash),
            )
            conn.commit()
            user = {"id": int(cursor.lastrowid), "username": clean_name}
        return user, "Kayıt başarılı! Hoş geldiniz."
    except sqlite3.IntegrityError:
        return None, "Bu kullanıcı adı zaten kayıtlı."


def authenticate_user(
    username: str,
    password: str,
    db_path: Optional[Path | str] = None,
) -> tuple[Optional[dict], str]:
    """Verify username exists and password matches."""
    clean_name = (username or "").strip()
    if not clean_name or not password:
        return None, "Lütfen kullanıcı adı ve şifre giriniz."

    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (clean_name,),
        ).fetchone()

    if row is None:
        return (
            None,
            "Bu kullanıcı adına ait bir hesap bulunamadı. "
            "Hesabınız yoksa 'Kayıt Ol' sekmesinden kayıt olun.",
        )

    if not _verify_password(password, row[2]):
        return None, "Hatalı şifre girdiniz."

    return {"id": int(row[0]), "username": row[1]}, "Giriş başarılı!"


def _require_valid_user(conn: sqlite3.Connection, user_id: int) -> None:
    row = conn.execute(
        "SELECT 1 FROM users WHERE id = ?",
        (int(user_id),),
    ).fetchone()
    if row is None:
        raise ValueError("İşlem için geçerli bir kullanıcı hesabı gereklidir.")


def set_watch_status(
    user_id: int,
    movie_id: int,
    watched: bool,
    db_path: Optional[Path | str] = None,
) -> None:
    """Save whether the user watched a film. Clears rating if marked unwatched."""
    init_db(db_path)
    with _connect(db_path) as conn:
        _require_valid_user(conn, user_id)
        if watched:
            conn.execute(
                """
                INSERT INTO movie_interactions (user_id, movie_id, watched, rating)
                VALUES (?, ?, 1, NULL)
                ON CONFLICT(user_id, movie_id) DO UPDATE SET
                    watched = 1,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (int(user_id), int(movie_id)),
            )
        else:
            conn.execute(
                """
                INSERT INTO movie_interactions (user_id, movie_id, watched, rating)
                VALUES (?, ?, 0, NULL)
                ON CONFLICT(user_id, movie_id) DO UPDATE SET
                    watched = 0,
                    rating = NULL,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (int(user_id), int(movie_id)),
            )
        conn.commit()


def set_movie_rating(
    user_id: int,
    movie_id: int,
    rating: Optional[int],
    db_path: Optional[Path | str] = None,
) -> None:
    """Save a 1-5 rating for a film only if the user has an account and watched it."""
    if rating is not None:
        rating_val = int(rating)
        if rating_val < 1 or rating_val > 5:
            raise ValueError("Puan 1 ile 5 arasında olmalıdır.")
    else:
        rating_val = None

    init_db(db_path)
    with _connect(db_path) as conn:
        _require_valid_user(conn, user_id)
        row = conn.execute(
            "SELECT watched FROM movie_interactions WHERE user_id = ? AND movie_id = ?",
            (int(user_id), int(movie_id)),
        ).fetchone()

        if rating_val is not None and (row is None or row[0] != 1):
            raise ValueError("Oy vermeden önce filmi 'İzledim' olarak işaretlemelisiniz.")

        if row is not None:
            conn.execute(
                """
                UPDATE movie_interactions
                SET rating = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND movie_id = ?
                """,
                (rating_val, int(user_id), int(movie_id)),
            )
            conn.commit()


def get_user_movie_interaction(
    user_id: int,
    movie_id: int,
    db_path: Optional[Path | str] = None,
) -> dict:
    """Return {'watched': True | False | None, 'rating': int | None} for a user & movie."""
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT watched, rating FROM movie_interactions WHERE user_id = ? AND movie_id = ?",
            (int(user_id), int(movie_id)),
        ).fetchone()
    if row is None:
        return {"watched": None, "rating": None}
    return {
        "watched": bool(row[0]),
        "rating": int(row[1]) if row[1] is not None else None,
    }


def get_movie_rating_stats(movie_id: int, db_path: Optional[Path | str] = None) -> dict:
    """Return average rating, rating count, and watched count for a movie."""
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                AVG(CASE WHEN watched = 1 AND rating IS NOT NULL THEN rating END),
                COUNT(CASE WHEN watched = 1 AND rating IS NOT NULL THEN 1 END),
                SUM(CASE WHEN watched = 1 THEN 1 ELSE 0 END)
            FROM movie_interactions
            WHERE movie_id = ?
            """,
            (int(movie_id),),
        ).fetchone()
    avg_val = round(float(row[0]), 2) if row[0] is not None else None
    return {
        "avg_rating": avg_val,
        "rating_count": int(row[1] or 0),
        "watched_count": int(row[2] or 0),
    }


def get_all_movie_rating_stats(db_path: Optional[Path | str] = None) -> dict[int, dict]:
    """Return {movie_id: {'avg_rating': float, 'rating_count': int}} for all rated movies."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT movie_id, AVG(rating), COUNT(rating)
            FROM movie_interactions
            WHERE watched = 1 AND rating IS NOT NULL
            GROUP BY movie_id
            """
        ).fetchall()
    return {
        int(movie_id): {
            "avg_rating": round(float(avg_val), 2),
            "rating_count": int(count_val),
        }
        for movie_id, avg_val, count_val in rows
    }


def get_user_interactions(user_id: int, db_path: Optional[Path | str] = None) -> list[dict]:
    """Return all watched/rated movies for a given user, most recent first."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT movie_id, watched, rating, updated_at
            FROM movie_interactions
            WHERE user_id = ?
            ORDER BY updated_at DESC
            """,
            (int(user_id),),
        ).fetchall()
    return [
        {
            "movie_id": int(r[0]),
            "watched": bool(r[1]),
            "rating": int(r[2]) if r[2] is not None else None,
            "updated_at": r[3],
        }
        for r in rows
    ]
