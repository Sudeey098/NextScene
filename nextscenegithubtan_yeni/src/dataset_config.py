"""NextScene veri seti ayarları (tek yerden yönetilir).

Veri seti yalnızca MIN_YEAR - MAX_YEAR arasındaki filmleri içerir.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# Veri setinin kapsadığı yapım yılı aralığı (her iki uç da dahil)
MIN_YEAR = 1970
MAX_YEAR = 2026

# MovieLens (ml-latest-small) movieId değerleri 193609'da biter. 2019+ filmler
# (data/movies_extra.csv) çakışma olmasın diye bu değerden başlayan id'ler alır.
# Mevcut kullanıcı oyları (nextscene.db) movieId'ye bağlı olduğu için id'ler
# hiçbir zaman yeniden numaralandırılmaz.
EXTRA_ID_START = 200_001

MOVIES_CSV = DATA_DIR / "movies.csv"
EXTRA_MOVIES_CSV = DATA_DIR / "movies_extra.csv"
RATINGS_CSV = DATA_DIR / "ratings.csv"
PROCESSED_PKL = DATA_DIR / "movies_processed.pkl"
