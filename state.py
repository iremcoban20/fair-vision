import threading

_kilit = threading.Lock()
_durum = {"durum": "BASLATILIYOR", "son_kontrol": None, "son_olay": None}


def guncelle(durum, zaman):
    with _kilit:
        _durum["durum"] = durum
        _durum["son_kontrol"] = zaman


def olay_kaydet(tur, zaman):
    with _kilit:
        _durum["son_olay"] = {"tur": tur, "zaman": zaman}


def oku():
    with _kilit:
        return dict(_durum)