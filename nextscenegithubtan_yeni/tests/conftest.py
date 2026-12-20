import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


@pytest.fixture(autouse=True)
def force_search_fallback(monkeypatch):
    import search_ui

    monkeypatch.setattr(search_ui, "_get_google_search_component", lambda: None)


def _temizle_test_kullanicisi():
    import sqlite3

    db = Path(__file__).resolve().parent.parent / "data" / "nextscene.db"
    if not db.exists():
        return
    try:
        conn = sqlite3.connect(db)
        ids = [r[0] for r in conn.execute("SELECT id FROM users WHERE username = 'sude_test'")]
        for uid in ids:
            try:
                conn.execute("DELETE FROM movie_interactions WHERE user_id = ?", (uid,))
            except sqlite3.Error:
                pass
            conn.execute("DELETE FROM users WHERE id = ?", (uid,))
        conn.commit()
        conn.close()
    except sqlite3.Error:
        pass


@pytest.fixture(autouse=True, scope="session")
def test_kullanicisini_temizle():
    _temizle_test_kullanicisi()
    yield
    _temizle_test_kullanicisi()