# NextScene
Machine Learning Based Movie Recommendation System

## Veri seti (1970 – 2026)

Uygulama yalnızca **1970 ile 2026 (dahil)** arasında yapılmış filmleri içerir.

| Dosya | Açıklama |
|---|---|
| `data/movies.csv`, `data/ratings.csv` | MovieLens (ml-latest-small) ham verisi, 2018'de biter |
| `data/movies_extra.csv` | 2019 – 2026 filmleri (MovieLens biçiminde: `movieId,title,genres`) |
| `data/movies_processed.pkl` | Temizlenmiş ve 1970–2026'ya filtrelenmiş film tablosu |
| `models/knn_model.pkl` | Tür benzerliğine dayalı KNN modeli |

Yıl aralığı `src/dataset_config.py` içindeki `MIN_YEAR` / `MAX_YEAR` ile yönetilir.
Ek filmlerin `movieId` değerleri `200001`'den başlar; MovieLens id'leriyle ve
`nextscene.db` içindeki kullanıcı oylarıyla çakışmaz, hiçbir id yeniden numaralandırılmaz.

### Veriyi / modeli yeniden üretme

```bash
python src/data_processing.py   # movies.csv + movies_extra.csv -> movies_processed.pkl (1970-2026)
python src/recommender.py       # KNN modelini yeniden eğitir -> models/knn_model.pkl
```

`movies_processed.pkl` değiştiğinde model de **mutlaka** yeniden eğitilmelidir
(film sayısı eşleşmezse `get_recommendations` hata verir).

### Daha fazla güncel film ekleme (TMDB)

`data/movies_extra.csv` başlangıçta yılda yaklaşık 40 (2026 için ~90) tanınmış filmle gelir.
TMDB API anahtarınız (`.env` içinde `TMDB_API_KEY`) varsa kapsamı genişletebilirsiniz:

```bash
python src/fetch_new_movies.py --pages 25      # 2019-2026, yılda ~500 film
python src/fetch_new_movies.py --dry-run       # dosyaya yazmadan dene
python src/data_processing.py
python src/recommender.py
```

Betik var olan filmleri ve id'lerini korur, yalnızca yeni filmleri ekler.

## Çalıştırma

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Testler

```bash
python -m pytest tests
```
