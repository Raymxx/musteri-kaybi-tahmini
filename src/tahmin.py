"""Yeni musteri: veritabanina ekle, geri oku, tahmin et, tahmini kaydet (tek transaction)."""
import uuid
import joblib
from db import baglan
from model import MODEL_DOSYASI, OZELLIKLER, risk_seviyesi, veri_cek


def musteri_ekle(conn, d):
    mid = "YENI-" + uuid.uuid4().hex[:8].upper()
    conn.execute("INSERT INTO musteriler VALUES (%s,%s,%s,%s,%s)",
                 (mid, d["cinsiyet"], d["yasli"], d["partner"], d["bakmakla_yukumlu"]))
    n = conn.execute("""
        INSERT INTO abonelikler
        SELECT %s, s.sozlesme_id, o.odeme_id, %s, %s, %s, %s, NULL
        FROM sozlesme_turleri s, odeme_yontemleri o WHERE s.ad = %s AND o.ad = %s""",
        (mid, d["abonelik_ay"], d["kagitsiz_fatura"], d["aylik_ucret"],
         round(d["abonelik_ay"] * d["aylik_ucret"], 2), d["sozlesme"], d["odeme"])).rowcount
    if n != 1:
        raise ValueError("Geçersiz sözleşme türü veya ödeme yöntemi")
    conn.execute("""INSERT INTO musteri_hizmetleri
                    SELECT %s, hizmet_id FROM hizmetler WHERE ad = ANY(%s)""", (mid, d["hizmetler"]))
    return mid


def tahmin_et(conn, mid):
    paket = joblib.load(MODEL_DOSYASI)
    df = veri_cek("SELECT * FROM v_model_verisi WHERE musteri_id = %s", (mid,), conn)
    p = float(paket["boru"].predict_proba(df[OZELLIKLER])[0, 1])
    conn.execute("""INSERT INTO tahminler (musteri_id, kosu_id, risk_skoru, tahmin, risk_seviyesi, kume)
                    VALUES (%s,%s,%s,%s,%s,'yeni')""",
                 (mid, paket["kosu_id"], round(p, 4), p >= 0.5, risk_seviyesi(p)))
    return p


def ekle_ve_tahmin_et(d):
    with baglan() as conn:
        mid = musteri_ekle(conn, d)
        return mid, tahmin_et(conn, mid)
