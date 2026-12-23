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
                bitis REAL,
                cozum_zamani REAL,
                cozen_kullanici TEXT,
                cozum_aciklamasi TEXT
            )
        """)

        # Eski veritabanını yükselt: eski kayıtlar kapatılmış sayılır
        sutunlar = {s["name"] for s in db.execute("PRAGMA table_info(olaylar)")}
        if "cozum_zamani" not in sutunlar:
            db.execute("ALTER TABLE olaylar ADD COLUMN cozum_zamani REAL")
            db.execute("ALTER TABLE olaylar ADD COLUMN cozen_kullanici TEXT")
            db.execute("ALTER TABLE olaylar ADD COLUMN cozum_aciklamasi TEXT")
            db.execute(
                "UPDATE olaylar SET cozum_zamani = COALESCE(bitis, ?), cozen_kullanici = 'eski kayit'",
                (time.time(),),
            )


def olay_baslat(tur, zaman):
    with _baglan() as db:
        imlec = db.execute(
            "INSERT INTO olaylar (tur, baslangic) VALUES (?, ?)", (tur, zaman)
        )
        return imlec.lastrowid


def olay_bitir(olay_id, zaman):
    with _baglan() as db:
        db.execute("UPDATE olaylar SET bitis = ? WHERE id = ?", (zaman, olay_id))


def acik_olaylari_kapat(zaman):
    """Program çökmüşse veya kapatılmışsa açık kalan olayların bitişini yazar."""
    with _baglan() as db:
        imlec = db.execute("UPDATE olaylar SET bitis = ? WHERE bitis IS NULL", (zaman,))
        return imlec.rowcount


def olaylari_getir(limit=50):
    with _baglan() as db:
        satirlar = db.execute(
            "SELECT id, tur, baslangic, bitis FROM olaylar ORDER BY baslangic DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(s) for s in satirlar]


def aktif_arizalari_getir():
    """Henüz yetkili tarafından kapatılmamış arızalar, en yenisi üstte."""
    with _baglan() as db:
        satirlar = db.execute(
            "SELECT id, tur, baslangic, bitis FROM olaylar "
            "WHERE cozum_zamani IS NULL ORDER BY baslangic DESC"
        ).fetchall()
        return [dict(s) for s in satirlar]


def ariza_coz(olay_id, kullanici_adi, aciklama):
    """'tamam', 'yok', 'zaten' veya 'suruyor' döndürür."""
    with _baglan() as db:
        satir = db.execute(
            "SELECT bitis, cozum_zamani FROM olaylar WHERE id = ?", (olay_id,)
        ).fetchone()
        if satir is None:
            return "yok"
        if satir["cozum_zamani"] is not None:
            return "zaten"
        if satir["bitis"] is None:
            return "suruyor"
        db.execute(
            "UPDATE olaylar SET cozum_zamani = ?, cozen_kullanici = ?, cozum_aciklamasi = ? "
            "WHERE id = ?",
            (time.time(), kullanici_adi, aciklama, olay_id),
        )
        return "tamam"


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