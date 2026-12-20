"""Adim 1: CSV'yi bir kez okuyup normalize tablolara yazar.
Bundan sonraki hicbir adim CSV'ye dokunmaz; model veriyi SQL ile ceker."""
import csv
from psycopg.types.json import Jsonb
from db import baglan, KOK

CSV = KOK / "data" / "Telco-Customer-Churn.csv"
HIZMET_KOLONLARI = {"PhoneService": "telefon", "MultipleLines": "coklu_hat",
    "OnlineSecurity": "cevrimici_guvenlik", "OnlineBackup": "cevrimici_yedek",
    "DeviceProtection": "cihaz_koruma", "TechSupport": "teknik_destek",
    "StreamingTV": "tv", "StreamingMovies": "film"}
HIZMETLER = [*HIZMET_KOLONLARI.values(), "dsl", "fiber"]


def hizmet_listesi(r):
    liste = [ad for kolon, ad in HIZMET_KOLONLARI.items() if r[kolon] == "Yes"]
    if r["InternetService"] == "DSL":
        liste.append("dsl")
    elif r["InternetService"] == "Fiber optic":
        liste.append("fiber")
    return liste


def main():
    with open(CSV, encoding="utf-8", newline="") as f:
        satirlar = list(csv.DictReader(f))
    evet = lambda v: v == "Yes"
    with baglan() as conn, conn.cursor() as cur:   # tek transaction: ya hepsi ya hic
        cur.execute((KOK / "sql" / "01_sema.sql").read_text(encoding="utf-8"))
        idler = {}
        for tablo, anahtar, adlar in [
            ("sozlesme_turleri", "sozlesme_id", sorted({r["Contract"] for r in satirlar})),
            ("odeme_yontemleri", "odeme_id", sorted({r["PaymentMethod"] for r in satirlar})),
            ("hizmetler", "hizmet_id", HIZMETLER)]:
            cur.executemany(f"INSERT INTO {tablo} (ad) VALUES (%s)", [(a,) for a in adlar])
            cur.execute(f"SELECT ad, {anahtar} FROM {tablo}")
            idler[tablo] = dict(cur.fetchall())

        with cur.copy("COPY musteriler (musteri_id,cinsiyet,yasli,partner,bakmakla_yukumlu) FROM STDIN") as c:
            for r in satirlar:
                c.write_row((r["customerID"], r["gender"], r["SeniorCitizen"] == "1",
                             evet(r["Partner"]), evet(r["Dependents"])))
        with cur.copy("COPY abonelikler FROM STDIN") as c:
            for r in satirlar:
                c.write_row((r["customerID"], idler["sozlesme_turleri"][r["Contract"]],
                             idler["odeme_yontemleri"][r["PaymentMethod"]], int(r["tenure"]),
                             evet(r["PaperlessBilling"]), r["MonthlyCharges"],
                             r["TotalCharges"].strip() or None,   # 11 kayitta bos -> NULL
                             evet(r["Churn"])))
        with cur.copy("COPY musteri_hizmetleri FROM STDIN") as c:
            for r in satirlar:
                for ad in hizmet_listesi(r):
                    c.write_row((r["customerID"], idler["hizmetler"][ad]))
        # JSONB kopyasi, gorunumden uretilir: iki yapida da ayni veri durur
        cur.execute("""INSERT INTO musteri_json
                       SELECT musteri_id, to_jsonb(v) - 'musteri_id' FROM v_model_verisi v""")
    with baglan(autocommit=True) as conn:
        conn.execute("ANALYZE")
        for t in ("musteriler", "abonelikler", "musteri_hizmetleri", "musteri_json"):
            print(f"{t:20s} {conn.execute(f'SELECT count(*) FROM {t}').fetchone()[0]:>6} satir")
        bos = conn.execute("SELECT count(*) FROM abonelikler WHERE toplam_ucret IS NULL").fetchone()[0]
        print(f"toplam_ucret bos olan kayit: {bos}")


if __name__ == "__main__":
    main()
