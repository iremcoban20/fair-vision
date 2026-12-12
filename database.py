import sqlite3
import time

DB_ADI = "olaylar.db"


def _baglan():
    baglanti = sqlite3.connect(DB_ADI)
    baglanti.row_factory = sqlite3.Row
    return baglanti


def baslat():
    with _baglan() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS olaylar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tur TEXT NOT NULL,
                baslangic REAL NOT NULL,
                bitis REAL
            )
        """)


def olay_baslat(tur, zaman):
    with _baglan() as db:
        imlec = db.execute(
            "INSERT INTO olaylar (tur, baslangic) VALUES (?, ?)", (tur, zaman)
        )
        return imlec.lastrowid


def olay_bitir(olay_id, zaman):
    with _baglan() as db:
        db.execute("UPDATE olaylar SET bitis = ? WHERE id = ?", (zaman, olay_id))


def olaylari_getir(limit=50):
    with _baglan() as db:
        satirlar = db.execute(
            "SELECT * FROM olaylar ORDER BY baslangic DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(s) for s in satirlar]


def rapor(saat=24):
    simdi = time.time()
    pencere_basi = simdi - saat * 3600
    toplam_kesinti = 0.0
    adet = 0

    with _baglan() as db:
        satirlar = db.execute(
            "SELECT * FROM olaylar WHERE COALESCE(bitis, ?) >= ?", (simdi, pencere_basi)
        ).fetchall()

    for s in satirlar:
        bas = max(s["baslangic"], pencere_basi)
        bit = min(s["bitis"] or simdi, simdi)
        if bit > bas:
            toplam_kesinti += bit - bas
            adet += 1

    uptime = 100 * (1 - toplam_kesinti / (saat * 3600))
    return {
        "saat": saat,
        "kesinti_sayisi": adet,
        "toplam_kesinti_sn": round(toplam_kesinti, 1),
        "uptime_yuzde": round(uptime, 2),
    }
def acik_olaylari_kapat(zaman):
    """Program çökmüşse veya kapatılmışsa açık kalan olayları kapatır."""
    with _baglan() as db:
        imlec = db.execute(
            "UPDATE olaylar SET bitis = ? WHERE bitis IS NULL", (zaman,)
        )
        return imlec.rowcount