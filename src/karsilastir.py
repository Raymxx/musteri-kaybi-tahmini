"""Veri yapisinin etkisi: normalize tablolar ile JSONB belge ayni veriyi ne surede veriyor?"""
import statistics as st
import time
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from db import baglan
from model import EGITIM_SORGUSU, IKILI, KATEGORIK, OZELLIKLER, SAYISAL, modeller, temizle, veri_cek
import pandas as pd

TEKRAR = 50
tipler = {**{k: "numeric" for k in SAYISAL}, **{k: "boolean" for k in IKILI}}
alanlar = ",".join(f"(belge->>'{k}')::{tipler[k]} AS {k}" if k in tipler else f"belge->>'{k}' AS {k}"
                   for k in SAYISAL + KATEGORIK + IKILI)
JSON_SORGUSU = (f"SELECT musteri_id, {alanlar}, (belge->>'ayrildi')::boolean AS ayrildi "
                "FROM musteri_json WHERE belge->>'ayrildi' IS NOT NULL ORDER BY musteri_id")


def f1(df):
    X, y = df[OZELLIKLER], df["ayrildi"].astype(int)
    Xe, Xt, ye, yt = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
    return f1_score(yt, modeller()["Logistic Regression"].fit(Xe, ye).predict(Xt))


with baglan() as conn:
    sorgular = {"Normalize tablolar": EGITIM_SORGUSU, "JSONB belge": JSON_SORGUSU}
    sure = {ad: [] for ad in sorgular}
    for i in range(TEKRAR + 5):                       # ilk 5 tur isinma, sayilmaz
        for ad, sql in sorgular.items():              # sirayla: ikisi de ayni kosulda
            t = time.perf_counter()
            conn.execute(sql).fetchall()
            if i >= 5:
                sure[ad].append((time.perf_counter() - t) * 1000)
    boyut = {"Normalize tablolar": "'musteriler','abonelikler','musteri_hizmetleri','sozlesme_turleri','odeme_yontemleri','hizmetler'",
             "JSONB belge": "'musteri_json'"}
    print(f"{TEKRAR} tekrar, {conn.execute('SELECT count(*) FROM musteri_json').fetchone()[0]} musteri")
    for ad, sql in sorgular.items():
        kb = conn.execute(f"SELECT sum(pg_total_relation_size(x::regclass))/1024 FROM unnest(ARRAY[{boyut[ad]}]) x").fetchone()[0]
        s = sorted(sure[ad])
        print(f"{ad:20s} medyan {st.median(s):7.1f} ms | p95 {s[int(.95*len(s))]:7.1f} ms | disk {int(kb):>6} KB | F1 {f1(veri_cek(sql, conn=conn)):.4f}")

    print("\nIndeks etkisi: en riskli 20 musteri sorgusu")
    sql = """SELECT musteri_id, risk_skoru FROM tahminler
             WHERE kosu_id = (SELECT kosu_id FROM model_kosulari WHERE aktif)
             ORDER BY risk_skoru DESC LIMIT 20"""
    def olc():
        o = []
        for _ in range(TEKRAR):
            t = time.perf_counter(); conn.execute(sql).fetchall(); o.append((time.perf_counter() - t) * 1000)
        return st.median(o)
    var = olc()
    conn.execute("DROP INDEX ix_tahmin_kosu_skor")
    yok = olc()
    conn.rollback()                                   # indeks geri gelir
    print(f"indeksli {var:.2f} ms | indekssiz {yok:.2f} ms")
