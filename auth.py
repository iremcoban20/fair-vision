import hashlib
import hmac
import secrets
import sqlite3
import threading
import time

KIMLIK_DB = "kimlik.db"
PBKDF2_TUR = 200_000
EN_COK_HATALI = 5     # bu kadar hatalı denemede kilitlenir
KILIT_SURESI = 300    # sn

_kilit = threading.Lock()
_hatali_denemeler = {}   # {anahtar: [zaman, ...]}


def _baglan():
    baglanti = sqlite3.connect(KIMLIK_DB)
    baglanti.row_factory = sqlite3.Row
    return baglanti


def _kod_al(db, anahtar):
    satir = db.execute("SELECT deger FROM ayarlar WHERE anahtar = ?", (anahtar,)).fetchone()
    if satir is not None:
        return satir["deger"]
    kod = secrets.token_hex(5).upper()
    db.execute("INSERT INTO ayarlar (anahtar, deger) VALUES (?, ?)", (anahtar, kod))
    return kod


def baslat():
    """Tabloları oluşturur/yükseltir. (kayit_kodu, yetkili_kodu) döndürür."""
    with _baglan() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS kullanicilar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kullanici_adi TEXT NOT NULL COLLATE NOCASE UNIQUE,
                tuz TEXT NOT NULL,
                parola_ozeti TEXT NOT NULL,
                olusturma REAL NOT NULL,
                rol TEXT NOT NULL DEFAULT 'izleyici'
            )
        """)
        sutunlar = {s["name"] for s in db.execute("PRAGMA table_info(kullanicilar)")}
        if "rol" not in sutunlar:
            db.execute("ALTER TABLE kullanicilar ADD COLUMN rol TEXT NOT NULL DEFAULT 'izleyici'")

        db.execute("""
            CREATE TABLE IF NOT EXISTS oturumlar (
                token_ozeti TEXT PRIMARY KEY,
                kullanici_id INTEGER NOT NULL,
                olusturma REAL NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS ayarlar (
                anahtar TEXT PRIMARY KEY,
                deger TEXT NOT NULL
            )
        """)
        return _kod_al(db, "kayit_kodu"), _kod_al(db, "yetkili_kodu")


# --- Parola ---------------------------------------------------------------------
def _ozet(parola, tuz):
    return hashlib.pbkdf2_hmac("sha256", parola.encode("utf-8"), tuz, PBKDF2_TUR)


def kullanici_olustur(kullanici_adi, parola, rol):
    """Başarılıysa kullanıcı id'sini, ad alınmışsa None döndürür."""
    tuz = secrets.token_bytes(16)
    ozet = _ozet(parola, tuz)
    try:
        with _baglan() as db:
            imlec = db.execute(
                "INSERT INTO kullanicilar (kullanici_adi, tuz, parola_ozeti, olusturma, rol) "
                "VALUES (?, ?, ?, ?, ?)",
                (kullanici_adi, tuz.hex(), ozet.hex(), time.time(), rol),
            )
            return imlec.lastrowid
    except sqlite3.IntegrityError:
        return None


def parola_dogrula(kullanici_adi, parola):
    """Doğruysa {'id', 'kullanici_adi', 'rol'}, değilse None döndürür."""
    with _baglan() as db:
        satir = db.execute(
            "SELECT id, kullanici_adi, tuz, parola_ozeti, rol FROM kullanicilar "
            "WHERE kullanici_adi = ?",
            (kullanici_adi,),
        ).fetchone()

    if satir is None:
        _ozet(parola, b"\x00" * 16)   # var olmayan hesapta da benzer süre harca
        return None

    beklenen = bytes.fromhex(satir["parola_ozeti"])
    gelen = _ozet(parola, bytes.fromhex(satir["tuz"]))
    if hmac.compare_digest(beklenen, gelen):
        return {"id": satir["id"], "kullanici_adi": satir["kullanici_adi"], "rol": satir["rol"]}
    return None


# --- Kodlar ---------------------------------------------------------------------
def kod_rolu(kod):
    """Yetkili kodu ise 'yetkili', kayıt kodu ise 'izleyici', değilse None döndürür."""
    gelen = kod.strip().upper().encode("utf-8")
    with _baglan() as db:
        ayarlar = {
            s["anahtar"]: s["deger"]
            for s in db.execute(
                "SELECT anahtar, deger FROM ayarlar "
                "WHERE anahtar IN ('kayit_kodu', 'yetkili_kodu')"
            )
        }
    yetkili = hmac.compare_digest(ayarlar.get("yetkili_kodu", "").encode("utf-8"), gelen)
    izleyici = hmac.compare_digest(ayarlar.get("kayit_kodu", "").encode("utf-8"), gelen)
    if yetkili:
        return "yetkili"
    if izleyici:
        return "izleyici"
    return None


# --- Oturum (token) -------------------------------------------------------------
def _token_ozeti(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def oturum_ac(kullanici_id):
    token = secrets.token_urlsafe(32)
    with _baglan() as db:
        db.execute(
            "INSERT INTO oturumlar (token_ozeti, kullanici_id, olusturma) VALUES (?, ?, ?)",
            (_token_ozeti(token), kullanici_id, time.time()),
        )
    return token


def token_dogrula(token):
    """Geçerliyse {'id', 'kullanici_adi', 'rol'}, değilse None döndürür."""
    with _baglan() as db:
        satir = db.execute(
            "SELECT k.id, k.kullanici_adi, k.rol FROM oturumlar o "
            "JOIN kullanicilar k ON k.id = o.kullanici_id "
            "WHERE o.token_ozeti = ?",
            (_token_ozeti(token),),
        ).fetchone()
    return dict(satir) if satir else None


def oturum_kapat(token):
    with _baglan() as db:
        db.execute("DELETE FROM oturumlar WHERE token_ozeti = ?", (_token_ozeti(token),))


# --- Hatalı deneme sınırı -------------------------------------------------------
def kilit_kalan_sure(anahtar):
    """Kilitliyse kalan saniyeyi, değilse 0 döndürür."""
    simdi = time.time()
    with _kilit:
        kayitlar = [t for t in _hatali_denemeler.get(anahtar, []) if simdi - t < KILIT_SURESI]
        _hatali_denemeler[anahtar] = kayitlar
        if len(kayitlar) >= EN_COK_HATALI:
            return int(KILIT_SURESI - (simdi - kayitlar[0])) + 1
    return 0


def hatali_deneme_kaydet(anahtar):
    with _kilit:
        _hatali_denemeler.setdefault(anahtar, []).append(time.time())


def hatali_deneme_temizle(anahtar):
    with _kilit:
        _hatali_denemeler.pop(anahtar, None)