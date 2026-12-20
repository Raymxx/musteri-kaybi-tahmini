"""Calisan veritabanina karsi uctan uca testler:  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK / "src"), str(KOK / "app")]
from app import app     # noqa: E402
from db import baglan, sorgu  # noqa: E402

ORNEK = dict(cinsiyet="Male", sozlesme="Month-to-month", odeme="Electronic check", abonelik_ay=2,
             aylik_ucret=85.5, hizmetler=["telefon", "fiber"], kagitsiz_fatura=True)


class Sistem(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()
        self.eklenen = []

    def tearDown(self):
        with baglan() as conn:
            conn.execute("DELETE FROM musteriler WHERE musteri_id = ANY(%s)", (self.eklenen,))

    def test_her_etiketli_musterinin_tahmini_var(self):
        self.assertEqual(sorgu("""SELECT count(*) n FROM abonelikler a LEFT JOIN v_son_tahminler t
            USING (musteri_id) WHERE t.musteri_id IS NULL""")[0]["n"], 0)

    def test_kayitli_metrikler_tahminlerle_tutarli(self):
        k = sorgu("SELECT * FROM model_kosulari WHERE aktif")[0]
        s = sorgu("""SELECT count(*) FILTER (WHERE tahmin AND ayrildi) tp, count(*) FILTER (WHERE tahmin AND NOT ayrildi) fp,
            count(*) FILTER (WHERE NOT tahmin AND ayrildi) fn, count(*) FILTER (WHERE NOT tahmin AND NOT ayrildi) tn
            FROM v_son_tahminler JOIN abonelikler USING (musteri_id) WHERE kume='test'""")[0]
        self.assertEqual(s, {x: k[x] for x in ("tp", "fp", "fn", "tn")})

    def test_api_tahmini_veritabanina_yazar(self):
        r = self.c.post("/api/tahmin", json=ORNEK)
        self.assertEqual(r.status_code, 201)
        self.eklenen.append(r.json["musteri_id"])
        s = sorgu("SELECT risk_skoru FROM tahminler WHERE musteri_id=%s", (r.json["musteri_id"],))
        self.assertAlmostEqual(float(s[0]["risk_skoru"]), r.json["risk_skoru"], places=4)

    def test_uzun_sozlesme_riski_dusurur(self):
        skor = []
        for d in (ORNEK, {**ORNEK, "sozlesme": "Two year", "abonelik_ay": 60}):
            j = self.c.post("/api/tahmin", json=d).json
            self.eklenen.append(j["musteri_id"]); skor.append(j["risk_skoru"])
        self.assertGreater(skor[0], skor[1])

    def test_hatali_girdi_reddedilir_ve_kayit_birakmaz(self):
        once = sorgu("SELECT count(*) n FROM musteriler")
        for d in ({}, {**ORNEK, "abonelik_ay": -1}, {**ORNEK, "sozlesme": "x"}, {**ORNEK, "hizmetler": ["dsl", "fiber"]},
                  {**ORNEK, "aylik_ucret": "nan"}):
            self.assertEqual(self.c.post("/api/tahmin", json=d).status_code, 400, d)
        self.assertEqual(sorgu("SELECT count(*) n FROM musteriler"), once)

    def test_sayfalar_acilir(self):
        for u in ("/", "/musteriler?risk=Yüksek&kume=test", "/yeni", "/musteri/7590-VHVEG"):
            self.assertEqual(self.c.get(u).status_code, 200, u)
        self.assertEqual(self.c.get("/musteri/yok").status_code, 404)


if __name__ == "__main__":
    unittest.main()
