"""Web arayuzu ve JSON API. Ekrandaki her sayi veritabanindan okunur."""
import os
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from db import sorgu                        # noqa: E402
from tahmin import ekle_ve_tahmin_et        # noqa: E402

app = Flask(__name__)
SOZLESME = {"Month-to-month": "Aylık", "One year": "1 yıllık", "Two year": "2 yıllık"}
ODEME = {"Electronic check": "Elektronik çek", "Mailed check": "Posta çeki",
         "Bank transfer (automatic)": "Otomatik havale", "Credit card (automatic)": "Otomatik kredi kartı"}
HIZMET = {"telefon": "Telefon", "coklu_hat": "Çoklu hat", "cevrimici_guvenlik": "Çevrimiçi güvenlik",
          "cevrimici_yedek": "Çevrimiçi yedek", "cihaz_koruma": "Cihaz koruma",
          "teknik_destek": "Teknik destek", "tv": "TV", "film": "Film", "dsl": "DSL", "fiber": "Fiber"}
KUME = {"egitim": "Eğitim", "test": "Test", "yeni": "Yeni"}
app.jinja_env.globals.update(SOZLESME=SOZLESME, ODEME=ODEME, HIZMET=HIZMET, KUME=KUME)


@app.template_filter("tr")
def tr(v, hane=0):
    """1234.5 -> 1.234,5"""
    v = Decimal(str(v)).quantize(Decimal(1).scaleb(-hane), ROUND_HALF_UP)
    return f"{v:,}".translate(str.maketrans(",.", ".,"))


@app.get("/")
def panel():
    return render_template("panel.html",
        ozet=sorgu("""SELECT count(*) AS toplam, count(*) FILTER (WHERE risk_seviyesi='Yüksek') AS yuksek,
                      count(*) FILTER (WHERE risk_seviyesi='Orta') AS orta,
                      count(*) FILTER (WHERE risk_seviyesi='Düşük') AS dusuk FROM v_son_tahminler""")[0],
        modeller=sorgu("SELECT * FROM model_kosulari ORDER BY kosu_id DESC LIMIT 3"),
        sozlesme=sorgu("""SELECT s.ad, count(*) AS n, avg(a.ayrildi::int) * 100 AS oran
                          FROM abonelikler a JOIN sozlesme_turleri s USING (sozlesme_id)
                          WHERE a.ayrildi IS NOT NULL GROUP BY s.ad ORDER BY oran DESC"""))


@app.get("/musteriler")
def musteriler():
    risk = request.args.get("risk", "")
    kume = request.args.get("kume", "")
    satirlar = sorgu("""SELECT t.*, s.ad AS sozlesme, a.abonelik_ay, a.aylik_ucret, a.ayrildi
        FROM v_son_tahminler t JOIN abonelikler a USING (musteri_id) JOIN sozlesme_turleri s USING (sozlesme_id)
        WHERE (%(risk)s = '' OR t.risk_seviyesi = %(risk)s) AND (%(kume)s = '' OR t.kume = %(kume)s)
        ORDER BY t.risk_skoru DESC, t.musteri_id LIMIT 50""", {"risk": risk, "kume": kume})
    return render_template("musteriler.html", satirlar=satirlar, risk=risk, kume=kume)


@app.get("/musteri/<mid>")
def musteri(mid):
    s = sorgu("""SELECT v.*, t.risk_skoru, t.risk_seviyesi, t.kume, t.tahmin, t.tahmin_zamani, t.algoritma, t.kosu_id
                 FROM v_model_verisi v LEFT JOIN v_son_tahminler t USING (musteri_id)
                 WHERE v.musteri_id = %s""", (mid,))
    if not s:
        abort(404)
    return render_template("musteri.html", m=s[0])


def oku(f):
    """Form veya JSON girdisini dogrular; hata varsa ValueError."""
    try:
        d = {"abonelik_ay": int(f["abonelik_ay"]), "aylik_ucret": float(f["aylik_ucret"]),
             "cinsiyet": f["cinsiyet"], "sozlesme": f["sozlesme"], "odeme": f["odeme"],
             "hizmetler": f.getlist("hizmetler") if hasattr(f, "getlist") else list(f.get("hizmetler", []))}
    except (KeyError, TypeError, ValueError):
        raise ValueError("Eksik veya hatalı alan var")
    for k in ("yasli", "partner", "bakmakla_yukumlu", "kagitsiz_fatura"):
        d[k] = f.get(k) in (True, "1", "true", "on")
    h = set(d["hizmetler"])
    if d["cinsiyet"] not in ("Female", "Male") or d["sozlesme"] not in SOZLESME or d["odeme"] not in ODEME:
        raise ValueError("Geçersiz seçim")
    if not 0 <= d["abonelik_ay"] <= 1200 or not 0 <= d["aylik_ucret"] <= 10000:
        raise ValueError("Abonelik süresi veya ücret aralık dışında")
    if not h <= set(HIZMET) or {"dsl", "fiber"} <= h:
        raise ValueError("Geçersiz hizmet seçimi (DSL ve Fiber birlikte seçilemez)")
    return d


@app.route("/yeni", methods=["GET", "POST"])
def yeni():
    hata = None
    if request.method == "POST":
        try:
            mid, _ = ekle_ve_tahmin_et(oku(request.form))
            return redirect(url_for("musteri", mid=mid), 303)
        except ValueError as e:
            hata = str(e)
    return render_template("yeni.html", hata=hata, f=request.form), 400 if hata else 200


@app.post("/api/tahmin")
def api_tahmin():
    try:
        mid, p = ekle_ve_tahmin_et(oku(request.get_json(silent=True) or {}))
    except ValueError as e:
        return jsonify(hata=str(e)), 400
    s = sorgu("SELECT risk_seviyesi, tahmin, algoritma, kosu_id FROM v_son_tahminler WHERE musteri_id=%s", (mid,))[0]
    return jsonify(musteri_id=mid, risk_skoru=round(p, 4), **s), 201


if __name__ == "__main__":
    from waitress import serve
    host = os.getenv("APP_HOST", "127.0.0.1")
    print("Arayüz: http://localhost:5000", flush=True)
    serve(app, host=host, port=5000)
