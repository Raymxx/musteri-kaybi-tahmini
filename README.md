# Müşteri Kaybı Tahmini: PostgreSQL ve Makine Öğrenmesi Entegrasyonu

Bir telekom şirketinin müşteri verisi PostgreSQL'de tutulur. Model veriyi SQL ile çeker, hangi müşterinin
aboneliği bırakacağını tahmin eder ve sonucu tekrar veritabanına yazar. Web arayüzü tahminleri veritabanından okur.

Orhan Bora Özdemir, 240404050

![Mimari](diyagram/mimari_diyagram.png)

## Docker ile çalıştırma

```
docker compose up --build
```

İlk açılışta veri yüklenir ve model eğitilir. Sonra http://localhost:5000 adresini açın.

## Yerel çalıştırma

Gerekenler: Python 3.13 ve PostgreSQL 16.

```
psql -U postgres -c "CREATE USER churn PASSWORD 'churn'"
psql -U postgres -c "CREATE DATABASE churn OWNER churn"
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python src/hazirla.py
python app/app.py
```

Bağlantı ayarları `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` ve `DB_PASSWORD` ortam değişkenleriyle değişir.
Varsayılan değerler `.env.example` dosyasında yazıyor. `churn` şifresi yalnızca yerel deneme içindir.

| Komut | Ne yapar |
|---|---|
| `python src/hazirla.py --sifirla` | Tabloları silip her şeyi baştan kurar |
| `python src/egit.py` | Modeli yeniden eğitir |
| `python src/karsilastir.py` | İlişkisel yapı ile JSONB'yi karşılaştırır |
| `python -m unittest discover tests` | Testleri çalıştırır |

## API örneği

```
curl -X POST http://localhost:5000/api/tahmin -H "Content-Type: application/json" -d '{"cinsiyet":"Male","sozlesme":"Month-to-month","odeme":"Electronic check","abonelik_ay":2,"aylik_ucret":85.5,"hizmetler":["telefon","fiber"],"kagitsiz_fatura":true}'
```

## Test sonuçları (1.409 müşteri)

| Algoritma | Accuracy | Precision | Recall | F1 | ROC AUC |
|---|---|---|---|---|---|
| Logistic Regression | 0,740 | 0,506 | 0,786 | 0,616 | 0,843 |
| **Random Forest** | 0,770 | 0,549 | 0,751 | 0,634 | 0,846 |
| kNN | 0,789 | 0,612 | 0,561 | 0,586 | 0,829 |

## Veri seti

[Telco Customer Churn](https://www.kaggle.com/datasets/blastchar/telco-customer-churn), IBM örnek veri seti, 7.043 satır.
