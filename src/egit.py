"""Adim 2-3: modeli SQL'den gelen veriyle egitir, olcer ve sonuclari veritabanina geri yazar."""
import joblib
from psycopg.types.json import Jsonb
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from db import baglan
from model import MODEL_DOSYASI, OZELLIKLER, modeller, risk_seviyesi, veri_cek


def main():
    df = veri_cek()
    X, y = df[OZELLIKLER], df["ayrildi"].astype(int)
    Xe, Xt, ye, yt = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)
    print(f"Egitim: {len(Xe)}  Test: {len(Xt)}  Ayrilan orani: {y.mean():.3f}")
    print(f"Referans (herkese 'kalir' de): accuracy {1 - yt.mean():.4f}, F1 0\n")

    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    sonuc = []
    print(f"{'Algoritma':22s}{'CV F1':>8}{'Acc':>8}{'Prec':>8}{'Recall':>8}{'F1':>8}{'AUC':>8}")
    for ad, boru in modeller().items():
        cv_f1 = cross_val_score(boru, Xe, ye, cv=cv, scoring="f1").mean()
        boru.fit(Xe, ye)
        olas = boru.predict_proba(Xt)[:, 1]
        t = (olas >= 0.5).astype(int)
        tn, fp, fn, tp = map(int, confusion_matrix(yt, t).ravel())
        m = dict(cv_f1=cv_f1, accuracy=accuracy_score(yt, t), precision_=precision_score(yt, t),
                 recall=recall_score(yt, t), f1=f1_score(yt, t), roc_auc=roc_auc_score(yt, olas))
        m = {k: round(float(v), 6) for k, v in m.items()}
        sonuc.append(dict(ad=ad, boru=boru, tn=tn, fp=fp, fn=fn, tp=tp, **m))
        print(f"{ad:22s}" + "".join(f"{v:8.4f}" for v in m.values()))

    # Secim test kumesiyle degil, egitim kumesindeki capraz dogrulamayla yapilir
    en_iyi = max(sonuc, key=lambda s: s["cv_f1"])
    print(f"\nAktif model: {en_iyi['ad']}")

    with baglan() as conn, conn.cursor() as cur:
        cur.execute("UPDATE model_kosulari SET aktif = FALSE WHERE aktif")
        for s in sonuc:
            prm = {k: v for k, v in s["boru"]["model"].get_params().items()
                   if isinstance(v, (int, float, str, bool))}
            kosu = cur.execute("""
                INSERT INTO model_kosulari (algoritma, egitim_satir, test_satir, cv_f1, accuracy,
                    precision_, recall, f1, roc_auc, tn, fp, fn, tp, parametreler, aktif)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING kosu_id""",
                (s["ad"], len(Xe), len(Xt), s["cv_f1"], s["accuracy"], s["precision_"], s["recall"],
                 s["f1"], s["roc_auc"], s["tn"], s["fp"], s["fn"], s["tp"], Jsonb(prm),
                 s is en_iyi)).fetchone()[0]
            if s is en_iyi:
                aktif_kosu = kosu
        # Sonucu henuz bilinmeyen (arayuzden eklenen) musteriler de yeniden puanlanir
        hepsi = veri_cek("SELECT * FROM v_model_verisi ORDER BY musteri_id", conn=conn)
        olas = en_iyi["boru"].predict_proba(hepsi[OZELLIKLER])[:, 1]
        test, egitim = (set(df.loc[k.index, "musteri_id"]) for k in (Xt, Xe))
        with cur.copy("""COPY tahminler (musteri_id, kosu_id, risk_skoru, tahmin, risk_seviyesi, kume)
                         FROM STDIN""") as c:
            for mid, p in zip(hepsi["musteri_id"], olas):
                kume = "test" if mid in test else "egitim" if mid in egitim else "yeni"
                c.write_row((mid, aktif_kosu, round(float(p), 4), bool(p >= 0.5),
                             risk_seviyesi(p), kume))
        # Dosya, transaction commit edilmeden hemen once yazilir
        MODEL_DOSYASI.parent.mkdir(exist_ok=True)
        joblib.dump({"kosu_id": aktif_kosu, "boru": en_iyi["boru"]}, MODEL_DOSYASI)
    with baglan(autocommit=True) as conn:
        conn.execute("ANALYZE tahminler")
    print(f"{len(hepsi)} tahmin 'tahminler' tablosuna yazildi (kosu_id={aktif_kosu})")


if __name__ == "__main__":
    main()
