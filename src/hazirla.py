"""Tek komutla hazirlik: tablolar yoksa veriyi yukler ve modeli egitir."""
import sys
import egit, yukle
from db import sorgu
from model import MODEL_DOSYASI

var = sorgu("SELECT to_regclass('public.model_kosulari') IS NOT NULL AS v")[0]["v"]
if "--sifirla" in sys.argv or not var:
    yukle.main(); egit.main()
elif not MODEL_DOSYASI.exists() or not sorgu("SELECT 1 FROM model_kosulari WHERE aktif"):
    egit.main()
else:
    print("Veri ve model hazir. Bastan kurmak icin: python src/hazirla.py --sifirla")
