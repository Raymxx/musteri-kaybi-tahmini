"""Veriyi PostgreSQL'den ceker, on isler, modelleri tanimlar."""
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from db import KOK, sorgu

MODEL_DOSYASI = KOK / "models" / "aktif_model.joblib"
SAYISAL = ["abonelik_ay", "aylik_ucret", "toplam_ucret"]
KATEGORIK = ["cinsiyet", "sozlesme", "odeme"]
IKILI = ["yasli", "partner", "bakmakla_yukumlu", "kagitsiz_fatura", "telefon", "coklu_hat",
         "dsl", "fiber", "cevrimici_guvenlik", "cevrimici_yedek", "cihaz_koruma",
         "teknik_destek", "tv", "film"]
OZELLIKLER = SAYISAL + KATEGORIK + IKILI
EGITIM_SORGUSU = "SELECT * FROM v_model_verisi WHERE ayrildi IS NOT NULL ORDER BY musteri_id"


def veri_cek(sql=EGITIM_SORGUSU, parametre=None, conn=None):
    return temizle(pd.DataFrame(sorgu(sql, parametre, conn)))


def temizle(df):
    """Tip donusumu ve eksik deger doldurma.
    toplam_ucret yalnizca yeni (0 aylik) musterilerde bos: henuz odeme yok, yani 0."""
    df = df.copy()
    df["toplam_ucret"] = pd.to_numeric(df["toplam_ucret"]).astype(float).fillna(0.0)
    df["aylik_ucret"] = pd.to_numeric(df["aylik_ucret"]).astype(float)
    df["abonelik_ay"] = df["abonelik_ay"].astype(int)
    df[IKILI] = df[IKILI].astype(int)
    return df


def on_isleme():
    return ColumnTransformer([
        ("sayisal", StandardScaler(), SAYISAL),
        ("kategorik", OneHotEncoder(handle_unknown="ignore", sparse_output=False), KATEGORIK),
        ("ikili", "passthrough", IKILI)])


def modeller():
    """Siniflar dengesiz (%26,5 ayrilan): destekleyen modellerde class_weight='balanced'."""
    adaylar = {
        "Logistic Regression": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "Random Forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=5,
                             class_weight="balanced", random_state=42, n_jobs=-1),
        "kNN": KNeighborsClassifier(n_neighbors=25)}
    return {ad: Pipeline([("on_isleme", on_isleme()), ("model", m)]) for ad, m in adaylar.items()}


def risk_seviyesi(p):
    return "Yüksek" if p >= 0.7 else "Orta" if p >= 0.4 else "Düşük"
