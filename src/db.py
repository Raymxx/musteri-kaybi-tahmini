"""Veritabani baglantisi. Ayarlar ortam degiskenlerinden okunur."""
import os
from pathlib import Path
import psycopg
from psycopg.rows import dict_row

KOK = Path(__file__).resolve().parent.parent


def baglan(**ek):
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"), port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "churn"), user=os.getenv("DB_USER", "churn"),
        password=os.getenv("DB_PASSWORD", "churn"), **ek)


def sorgu(sql, parametre=None, conn=None):
    """SELECT calistirir, satirlari sozluk listesi olarak dondurur."""
    if conn is None:
        with baglan() as c:
            return sorgu(sql, parametre, c)
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql, parametre).fetchall()
