-- Musteri kaybi tahmini: iliskisel sema (3. normal form)
DROP VIEW  IF EXISTS v_son_tahminler, v_model_verisi;
DROP TABLE IF EXISTS tahminler, model_kosulari, musteri_hizmetleri, abonelikler,
                     hizmetler, odeme_yontemleri, sozlesme_turleri, musteri_json, musteriler CASCADE;

CREATE TABLE musteriler (
    musteri_id   VARCHAR(20) PRIMARY KEY,
    cinsiyet     VARCHAR(6)  NOT NULL CHECK (cinsiyet IN ('Female','Male')),
    yasli        BOOLEAN     NOT NULL,
    partner      BOOLEAN     NOT NULL,
    bakmakla_yukumlu BOOLEAN NOT NULL,
    eklenme_zamani TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sozlesme_turleri (
    sozlesme_id SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad          VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE odeme_yontemleri (
    odeme_id SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad       VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE hizmetler (
    hizmet_id SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ad        VARCHAR(30) NOT NULL UNIQUE
);

-- Musteri basina bir abonelik (1-1). ayrildi: gercek sonuc, yeni musteride NULL
CREATE TABLE abonelikler (
    musteri_id     VARCHAR(20) PRIMARY KEY REFERENCES musteriler ON DELETE CASCADE,
    sozlesme_id    SMALLINT NOT NULL REFERENCES sozlesme_turleri,
    odeme_id       SMALLINT NOT NULL REFERENCES odeme_yontemleri,
    abonelik_ay    SMALLINT NOT NULL CHECK (abonelik_ay >= 0),
    kagitsiz_fatura BOOLEAN NOT NULL,
    aylik_ucret    NUMERIC(8,2)  NOT NULL CHECK (aylik_ucret >= 0),
    toplam_ucret   NUMERIC(10,2) CHECK (toplam_ucret >= 0),
    ayrildi        BOOLEAN
);

-- Musteri ile hizmet arasinda coka-cok iliski: satir varsa hizmet aliniyor demektir
CREATE TABLE musteri_hizmetleri (
    musteri_id VARCHAR(20) NOT NULL REFERENCES musteriler ON DELETE CASCADE,
    hizmet_id  SMALLINT    NOT NULL REFERENCES hizmetler,
    PRIMARY KEY (musteri_id, hizmet_id)
);

-- Ayni verinin dokuman (JSONB) hali; yalnizca veri yapisi karsilastirmasi icin
CREATE TABLE musteri_json (
    musteri_id VARCHAR(20) PRIMARY KEY,
    belge      JSONB NOT NULL
);

-- Her egitimde her algoritma icin bir satir
CREATE TABLE model_kosulari (
    kosu_id     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    algoritma   VARCHAR(40) NOT NULL,
    egitim_zamani TIMESTAMPTZ NOT NULL DEFAULT now(),
    egitim_satir INTEGER NOT NULL,
    test_satir   INTEGER NOT NULL,
    cv_f1        NUMERIC(7,6) NOT NULL,
    accuracy     NUMERIC(7,6) NOT NULL,
    precision_   NUMERIC(7,6) NOT NULL,
    recall       NUMERIC(7,6) NOT NULL,
    f1           NUMERIC(7,6) NOT NULL,
    roc_auc      NUMERIC(7,6) NOT NULL,
    tn INTEGER NOT NULL, fp INTEGER NOT NULL, fn INTEGER NOT NULL, tp INTEGER NOT NULL,
    parametreler JSONB NOT NULL,
    aktif        BOOLEAN NOT NULL DEFAULT FALSE
);
-- Ayni anda en fazla bir aktif model olabilir
CREATE UNIQUE INDEX uq_tek_aktif_model ON model_kosulari (aktif) WHERE aktif;

-- Model ciktilarinin geri yazildigi tablo
CREATE TABLE tahminler (
    tahmin_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    musteri_id VARCHAR(20) NOT NULL REFERENCES musteriler ON DELETE CASCADE,
    kosu_id    INTEGER     NOT NULL REFERENCES model_kosulari ON DELETE CASCADE,
    risk_skoru NUMERIC(5,4) NOT NULL CHECK (risk_skoru BETWEEN 0 AND 1),
    tahmin     BOOLEAN     NOT NULL,
    risk_seviyesi VARCHAR(6) NOT NULL CHECK (risk_seviyesi IN ('Düşük','Orta','Yüksek')),
    kume       VARCHAR(6)  NOT NULL CHECK (kume IN ('egitim','test','yeni')),
    tahmin_zamani TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (musteri_id, kosu_id)
);
CREATE INDEX ix_tahmin_kosu_skor ON tahminler (kosu_id, risk_skoru DESC);

-- Modelin okudugu gorunum: normalize tablolari musteri basina tek satira cevirir
CREATE VIEW v_model_verisi AS
SELECT m.musteri_id, m.cinsiyet, m.yasli, m.partner, m.bakmakla_yukumlu,
       a.abonelik_ay, a.kagitsiz_fatura, a.aylik_ucret, a.toplam_ucret,
       s.ad AS sozlesme, o.ad AS odeme,
       COALESCE(h.telefon, FALSE)        AS telefon,
       COALESCE(h.coklu_hat, FALSE)      AS coklu_hat,
       COALESCE(h.dsl, FALSE)            AS dsl,
       COALESCE(h.fiber, FALSE)          AS fiber,
       COALESCE(h.cevrimici_guvenlik, FALSE) AS cevrimici_guvenlik,
       COALESCE(h.cevrimici_yedek, FALSE)    AS cevrimici_yedek,
       COALESCE(h.cihaz_koruma, FALSE)   AS cihaz_koruma,
       COALESCE(h.teknik_destek, FALSE)  AS teknik_destek,
       COALESCE(h.tv, FALSE)             AS tv,
       COALESCE(h.film, FALSE)           AS film,
       a.ayrildi
FROM musteriler m
JOIN abonelikler a      USING (musteri_id)
JOIN sozlesme_turleri s USING (sozlesme_id)
JOIN odeme_yontemleri o USING (odeme_id)
LEFT JOIN (
    SELECT mh.musteri_id,
           bool_or(hz.ad = 'telefon')            AS telefon,
           bool_or(hz.ad = 'coklu_hat')          AS coklu_hat,
           bool_or(hz.ad = 'dsl')                AS dsl,
           bool_or(hz.ad = 'fiber')              AS fiber,
           bool_or(hz.ad = 'cevrimici_guvenlik') AS cevrimici_guvenlik,
           bool_or(hz.ad = 'cevrimici_yedek')    AS cevrimici_yedek,
           bool_or(hz.ad = 'cihaz_koruma')       AS cihaz_koruma,
           bool_or(hz.ad = 'teknik_destek')      AS teknik_destek,
           bool_or(hz.ad = 'tv')                 AS tv,
           bool_or(hz.ad = 'film')               AS film
    FROM musteri_hizmetleri mh JOIN hizmetler hz USING (hizmet_id)
    GROUP BY mh.musteri_id
) h USING (musteri_id);

-- Arayuzun okudugu gorunum: aktif modelin tahminleri
CREATE VIEW v_son_tahminler AS
SELECT t.musteri_id, t.risk_skoru, t.tahmin, t.risk_seviyesi, t.kume, t.tahmin_zamani,
       k.kosu_id, k.algoritma
FROM tahminler t JOIN model_kosulari k USING (kosu_id)
WHERE k.aktif;
