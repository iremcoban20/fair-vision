import mss

PROFILLER = {
    "yayin": {
        "donma_sure": 5, "siyah_esik": 10, "tek_renk_std": 3,
        "onay_sure": 3, "toparlanma_sure": 8, "min_canli_hucre": 3,
        "toparlanma_canli": True,   # donmadan çıkış için kesintisiz hareket şart
    },
    "tabela": {
        "donma_sure": 90, "siyah_esik": 10, "tek_renk_std": 3,
        "onay_sure": 5, "toparlanma_sure": 10, "min_canli_hucre": 2,
        "toparlanma_canli": False,
    },
    "kiosk": {
        "donma_sure": 300, "siyah_esik": 10, "tek_renk_std": 3,
        "onay_sure": 5, "toparlanma_sure": 10, "min_canli_hucre": 1,
        "toparlanma_canli": False,
    },
    "operasyon": {
        "donma_sure": 30, "siyah_esik": 10, "tek_renk_std": 3,
        "onay_sure": 5, "toparlanma_sure": 10, "min_canli_hucre": 2,
        "toparlanma_canli": False,
    },
        "deneme": {
        "donma_sure": 5, "siyah_esik": 10, "tek_renk_std": 3,
        "onay_sure": 3, "toparlanma_sure": 8, "min_canli_hucre": 1,
        "toparlanma_canli": True,
    },
}

AKTIF_PROFIL = "deneme"
MONITOR_NO = 1
BOLGE = None        # None = tüm ekran

IZGARA = (3, 3)     # (satır, sütun)
HUCRE_ESIK = 0.2    # bir hücrede değişen piksel yüzdesi bunu aşarsa hücre "canlı"
FARK_ESIK = 25      # iki kare arasındaki piksel farkı bunu aşarsa "değişti" sayılır

# False: tüm ekran izlenir (demo penceresi yakalamadan gizlendiği için sorun olmaz).
# True : sadece sol üst 16:9 alan izlenir; demo penceresi ve terminal bu alanın DIŞINDA durmalı.
SUNUM_MODU = False

if SUNUM_MODU:
    with mss.MSS() as _m:
        _mon = _m.monitors[MONITOR_NO]
    _gen = _mon["width"] // 2
    BOLGE = {"top": _mon["top"], "left": _mon["left"],
             "width": _gen, "height": _gen * 9 // 16}